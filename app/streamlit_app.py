"""Streamlit web application for the Support Desk Agent."""

from pathlib import Path
import sys
import streamlit as st
import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from agent.pipeline import SupportDeskPipeline


def load_config() -> dict:
    with open(ROOT_DIR / "config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


st.set_page_config(page_title="Support Desk Agent", page_icon="🎧", layout="centered")


@st.cache_resource
def get_pipeline(retriever_type: str) -> SupportDeskPipeline:
    return SupportDeskPipeline(retriever_type=retriever_type)


def main() -> None:
    cfg = load_config()
    threshold = float(cfg["agent"]["confidence_threshold"])

    st.title("🎧 Support Desk Agent")
    st.caption("AI-powered ticket triage, PII masking, FAQ retrieval, and RAG reply drafting.")

    with st.sidebar:
        st.header("Settings")
        retriever_type = st.radio("Retriever", ["tfidf", "embed"], index=0)
        use_llm = st.checkbox("Use Gemini API for reply", value=True)
        st.info(f"Escalation threshold: {threshold:.0%}")

    ticket_text = st.text_area(
        "Customer Ticket",
        placeholder="e.g., Hi, I am Rahul Sharma. Where is my order #ORD-12345? Email me at rahul@example.com",
        height=130,
    )

    if st.button("Analyse", type="primary"):
        if not ticket_text or not ticket_text.strip():
            st.warning("Please enter a customer ticket before clicking Analyse.")
            return

        with st.spinner("Analysing ticket, masking PII, retrieving FAQs, and drafting reply..."):
            try:
                pipeline = get_pipeline(retriever_type)
                result = pipeline.run(ticket_text, use_llm=use_llm)
            except FileNotFoundError:
                st.error(
                    "Model files not found. Please run `python models/train.py` first to train the classifier."
                )
                return
            except Exception as exc:
                st.error(f"Something went wrong while analysing the ticket: {exc}")
                return

        if result.get("empty"):
            st.warning(result.get("reply", "Could not process empty input."))
            return

        st.subheader("1. Privacy-Masked Ticket")
        st.code(result["masked_text"], language=None)

        st.subheader("2. Intent Classification")
        col1, col2 = st.columns(2)
        col1.metric("Predicted Intent", result["intent"])
        col2.metric("Confidence", f"{result['confidence']:.1%}")

        if result["escalate"]:
            st.error("Escalate to human — confidence is below threshold.")

        st.subheader("3. Top-3 Matching FAQs")
        for i, faq in enumerate(result["faqs"], start=1):
            with st.expander(f"#{i} [{faq['intent']}] {faq['question']} (score: {faq['score']:.4f})"):
                st.write(faq["answer"])

        st.subheader("4. Drafted Reply")
        if result.get("error"):
            st.info(
                f"Gemini API unavailable ({result['error']}). Showing fallback FAQ response instead."
            )
        st.success(result["reply"])


if __name__ == "__main__":
    main()

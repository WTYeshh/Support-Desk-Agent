"""End-to-end Support Desk Agent pipeline:

mask -> clean -> classify -> retrieve -> generate
Runnable from the command line.
"""

import argparse
from pathlib import Path
import sys
import joblib
import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from preprocessing.mask_pii import mask_pii
from preprocessing.clean import clean_text
from models.train import predict_intent
from retrieval.tfidf_retriever import TfidfRetriever
from agent.prompt import build_prompt
from agent.gemini_client import GeminiClient


def load_config() -> dict:
    with open(ROOT_DIR / "config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


class SupportDeskPipeline:
    """Orchestrates PII masking, cleaning, intent classification, FAQ retrieval, and RAG generation."""

    def __init__(self, retriever_type: str = "tfidf"):
        self.cfg = load_config()
        self.confidence_threshold = float(self.cfg["agent"]["confidence_threshold"])
        self.top_k = int(self.cfg["retrieval"]["top_k"])

        self.model = joblib.load(ROOT_DIR / self.cfg["paths"]["model_path"])
        self.vectorizer = joblib.load(ROOT_DIR / self.cfg["paths"]["vectorizer_path"])

        if retriever_type == "embed":
            from retrieval.embed_retriever import EmbedRetriever
            self.retriever = EmbedRetriever()
        else:
            self.retriever = TfidfRetriever()

        self.gemini = GeminiClient()

    def run(self, raw_ticket: str, use_llm: bool = True) -> dict:
        """Process a customer ticket end-to-end."""
        if not raw_ticket or not raw_ticket.strip():
            return {
                "empty": True,
                "raw_text": raw_ticket or "",
                "masked_text": "",
                "cleaned_text": "",
                "intent": None,
                "confidence": 0.0,
                "escalate": True,
                "faqs": [],
                "reply": "Please enter a customer support message to analyse.",
                "error": "Empty ticket input.",
            }

        masked_text = mask_pii(raw_ticket)
        cleaned_text = clean_text(masked_text)

        if not cleaned_text:
            return {
                "empty": True,
                "raw_text": raw_ticket,
                "masked_text": masked_text,
                "cleaned_text": "",
                "intent": "other",
                "confidence": 0.0,
                "escalate": True,
                "faqs": [],
                "reply": "Could not extract meaningful terms. Escalating to a human agent.",
                "error": "No meaningful tokens after cleaning.",
            }

        intent, confidence = predict_intent(cleaned_text, model=self.model, vectorizer=self.vectorizer)
        escalate = confidence < self.confidence_threshold
        faqs = self.retriever.retrieve(masked_text, top_k=self.top_k)

        reply = ""
        error = None
        if escalate:
            reply = (
                "Thank you for reaching out. Your request requires a closer look, "
                "so I am escalating it to a human support agent who will assist you shortly."
            )
        elif use_llm:
            prompt = build_prompt(masked_text, intent, faqs)
            try:
                reply = self.gemini.generate(prompt)
            except Exception as exc:
                error = str(exc)
                best_faq = faqs[0]["answer"] if faqs else "A human agent will follow up with you shortly."
                reply = f"[Fallback FAQ Reply] {best_faq}"
        else:
            best_faq = faqs[0]["answer"] if faqs else "A human agent will follow up with you shortly."
            reply = best_faq

        return {
            "empty": False,
            "raw_text": raw_ticket,
            "masked_text": masked_text,
            "cleaned_text": cleaned_text,
            "intent": intent,
            "confidence": confidence,
            "escalate": escalate,
            "faqs": faqs,
            "reply": reply,
            "error": error,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Support Desk Agent pipeline on a ticket.")
    parser.add_argument("ticket", nargs="?", help="Customer ticket text")
    parser.add_argument("--ticket", dest="ticket_opt", help="Customer ticket text (flag form)")
    parser.add_argument("--retriever", choices=["tfidf", "embed"], default="tfidf", help="Retriever backend")
    parser.add_argument("--no-llm", action="store_true", help="Skip Gemini API call and return top FAQ")
    args = parser.parse_args()

    raw_text = args.ticket_opt or args.ticket
    if not raw_text:
        raw_text = input("Enter customer ticket: ")

    pipeline = SupportDeskPipeline(retriever_type=args.retriever)
    result = pipeline.run(raw_text, use_llm=not args.no_llm)

    print("\n--- Support Desk Agent Result ---")
    print(f"Masked Text : {result['masked_text']}")
    print(f"Cleaned Text: {result['cleaned_text']}")
    print(f"Intent      : {result['intent']} (confidence: {result['confidence']:.2%})")
    print(f"Escalate    : {result['escalate']}")
    print("\nTop-3 FAQs:")
    for i, faq in enumerate(result["faqs"], start=1):
        print(f"  {i}. [{faq['intent']}] (score={faq['score']:.4f}) {faq['question']}")
    print(f"\nDrafted Reply:\n{result['reply']}")
    if result["error"]:
        print(f"\nNote: {result['error']}")


if __name__ == "__main__":
    main()

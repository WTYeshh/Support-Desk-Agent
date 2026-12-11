"""ReelDesk — Multi-page Streamlit application for Support Desk Agent."""

import html
import json
from pathlib import Path
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import gaussian_kde
import streamlit as st
import streamlit.components.v1 as components
import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from agent.pipeline import SupportDeskPipeline
from app.pages_customer import render_orders_tickets_page, render_shop_page
from app.pages_manager import render_manager_dashboard
from app.ui.components import (
    render_brand_header,
    render_connected_stepper,
    render_footer,
    render_hero_banner,
    render_how_to_demo_card,
)
from app.ui.theme import BRAND_NAME, inject_theme
from ticketing.seed import ensure_seeded

MAX_REQUESTS_PER_SESSION = 25

EXAMPLE_TICKETS = [
    ("Delivery", "Hi, I am Rahul Sharma. Where is my order #ORD-48291? It was due 5 days ago."),
    ("Refund", "The headphones I received are damaged, I want a full refund. Email me at priya@example.com"),
    ("Password", "I forgot my password and the reset link is not arriving in my inbox."),
    ("Billing", "Why was I charged twice on my credit card for order #ORD-91022? Call 9876543210."),
    ("Cancel", "Please cancel my monthly subscription immediately before it renews."),
    ("Out-of-scope", "my booking was frozen"),
]


@st.cache_data
def load_config() -> dict:
    with open(ROOT_DIR / "config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


@st.cache_resource
def init_demo_db() -> str:
    return str(ensure_seeded())


@st.cache_resource
def get_pipeline(retriever_type: str) -> SupportDeskPipeline:
    return SupportDeskPipeline(retriever_type=retriever_type)


@st.cache_data
def load_results_json(path_str: str) -> dict | None:
    path = ROOT_DIR / path_str
    if not path.exists():
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None


@st.cache_data
def load_csv(path_str: str) -> pd.DataFrame | None:
    path = ROOT_DIR / path_str
    if not path.exists():
        return None
    try:
        return pd.read_csv(path)
    except Exception:
        return None


def _set_example(text: str) -> None:
    st.session_state["ticket_input"] = text


def _render_copy_button(text: str) -> None:
    escaped = json.dumps(text)
    components.html(
        f"""
        <button id="copy-btn" style="
            background-color: #19202E;
            color: #F1F5F9;
            border: 1px solid rgba(255,255,255,0.12);
            border-radius: 999px;
            padding: 6px 16px;
            font-size: 13px;
            font-family: Inter, sans-serif;
            cursor: pointer;
        ">Copy reply</button>
        <script>
        const btn = document.getElementById("copy-btn");
        btn.addEventListener("click", async () => {{
            try {{
                await navigator.clipboard.writeText({escaped});
                btn.innerText = "Copied!";
                setTimeout(() => {{ btn.innerText = "Copy reply"; }}, 1800);
            }} catch (e) {{
                btn.innerText = "Copy failed";
            }}
        }});
        </script>
        """,
        height=42,
    )


def render_sidebar(cfg: dict) -> tuple[str, bool, float]:
    """Render 'Agent Controls' sidebar with grouped cards."""
    default_threshold_pct = int(round(float(cfg["agent"]["confidence_threshold"]) * 100))
    results = load_results_json(cfg["paths"].get("results_json", "evaluation/results.json"))
    classifier_name = (results or {}).get("best_model_name", "Intent Classifier")

    if "request_count" not in st.session_state:
        st.session_state["request_count"] = 0
    req_count = st.session_state["request_count"]

    with st.sidebar:
        st.markdown("### Agent Controls")

        with st.container(border=True):
            st.markdown('<div class="sda-side-heading">Retriever</div>', unsafe_allow_html=True)
            retriever_type = st.radio(
                "Retriever mode",
                ["tfidf", "embed"],
                horizontal=True,
                label_visibility="collapsed",
                help="Select how FAQ entries are matched: TF-IDF (lexical) or Embeddings (semantic).",
            )
            if retriever_type == "tfidf":
                st.caption("Matches by shared words. Fast, light.")
            else:
                st.caption("Matches by meaning. Slower, handles rephrasing.")

        with st.container(border=True):
            st.markdown('<div class="sda-side-heading">Reply Drafting</div>', unsafe_allow_html=True)
            use_llm = st.toggle(
                "Use Gemini for reply",
                value=True,
                help="Generate a friendly FAQ-grounded reply via Gemini. Disable to preview the top FAQ directly.",
            )

        with st.container(border=True):
            st.markdown('<div class="sda-side-heading">Escalation Threshold</div>', unsafe_allow_html=True)
            threshold_pct = st.slider(
                "Confidence threshold (%)",
                min_value=10,
                max_value=90,
                value=default_threshold_pct,
                step=5,
                help="Tickets with confidence below this percentage are flagged for human escalation.",
            )
            st.markdown(
                f"""
                <div class="sda-zone-legend">
                    <span style="color:#EF4444;">&#9679;</span> &lt; {threshold_pct}%: Escalate to human<br>
                    <span style="color:#F59E0B;">&#9679;</span> {threshold_pct}%&ndash;75%: Reply, check it<br>
                    <span style="color:#14B8A6;">&#9679;</span> &gt; 75%: Confident reply
                </div>
                """,
                unsafe_allow_html=True,
            )

        with st.container(border=True):
            st.markdown('<div class="sda-side-heading">Demo Quota</div>', unsafe_allow_html=True)
            st.progress(min(req_count / MAX_REQUESTS_PER_SESSION, 1.0))
            st.caption(f"{req_count} of {MAX_REQUESTS_PER_SESSION} requests")
            st.markdown(
                f"""
                <div class="sda-status-row">
                    <span>Retriever: <strong>{html.escape(retriever_type)}</strong></span>
                    <span>Model: <strong>{html.escape(classifier_name)}</strong></span>
                </div>
                """,
                unsafe_allow_html=True,
            )

    return retriever_type, use_llm, threshold_pct / 100.0


def render_confidence_curve(
    cfg: dict,
    threshold_pct: float,
    current_confidence_pct: float | None = None,
) -> None:
    """Plot a dark-themed KDE confidence curve (with 10-bin histogram fallback)."""
    conf_path = cfg["paths"].get("confidences_csv", "evaluation/confidences.csv")
    conf_df = load_csv(conf_path)
    if conf_df is None or conf_df.empty:
        st.info(
            "Confidence scores CSV not found. Run `python evaluation/evaluate_classifier.py` to generate `evaluation/confidences.csv`."
        )
        return

    test_pct = (conf_df.loc[conf_df["source"] == "test", "confidence"].dropna() * 100.0).to_numpy()
    if len(test_pct) == 0:
        st.info("No test confidence scores available to plot.")
        return

    hw_pct = np.array([])
    if "source" in conf_df.columns:
        hw_pct = (conf_df.loc[conf_df["source"] == "handwritten", "confidence"].dropna() * 100.0).to_numpy()

    fig, ax = plt.subplots(figsize=(7.2, 3.8), facecolor="#0A0D14")
    ax.set_facecolor("#121722")

    ax.axvspan(0, threshold_pct, color="#EF4444", alpha=0.14, label="Escalate to human")
    if threshold_pct < 75:
        ax.axvspan(threshold_pct, 75, color="#F59E0B", alpha=0.14, label="Reply, check it")
    ax.axvspan(max(threshold_pct, 75), 100, color="#14B8A6", alpha=0.14, label="Confident reply")
    ax.axvline(threshold_pct, color="#EF4444", linestyle="--", linewidth=1.5)

    is_spike = len(test_pct) < 2 or float(np.std(test_pct)) < 1.0 or float(np.mean(test_pct >= 99.5)) > 0.95
    x_grid = np.linspace(0, 100, 300)
    kde_test = None

    if not is_spike:
        try:
            kde_test = gaussian_kde(test_pct)
            y_test = kde_test(x_grid)
            ax.plot(x_grid, y_test, color="#8B5CF6", linewidth=2.2, label="Test tickets (KDE)")
            ax.fill_between(x_grid, y_test, color="#8B5CF6", alpha=0.22)
        except np.linalg.LinAlgError:
            is_spike = True

    if is_spike:
        ax.hist(
            test_pct,
            bins=10,
            range=(0, 100),
            density=True,
            color="#8B5CF6",
            alpha=0.55,
            edgecolor="#C4B5FD",
            label="Test tickets (10-bin)",
        )

    if len(hw_pct) > 0:
        hw_spike = len(hw_pct) < 2 or float(np.std(hw_pct)) < 1.0
        if not is_spike and not hw_spike:
            try:
                kde_hw = gaussian_kde(hw_pct)
                y_hw = kde_hw(x_grid)
                ax.plot(x_grid, y_hw, color="#FF6B6B", linewidth=2.0, label="Handwritten tickets")
            except np.linalg.LinAlgError:
                hw_spike = True
        if is_spike or hw_spike:
            ax.hist(
                hw_pct,
                bins=10,
                range=(0, 100),
                density=True,
                color="#FF6B6B",
                alpha=0.45,
                edgecolor="#FF6B6B",
                label="Handwritten tickets",
            )

    if current_confidence_pct is not None:
        ax.axvline(current_confidence_pct, color="#F1F5F9", linestyle=":", linewidth=1.4)
        y_marker = float(kde_test(current_confidence_pct)[0]) if kde_test is not None else 0.01
        ax.scatter(
            [current_confidence_pct],
            [y_marker],
            color="#FF6B6B",
            edgecolor="#FFFFFF",
            s=85,
            zorder=6,
            label=f"This ticket ({current_confidence_pct:.1f}%)",
        )

    ax.set_xlim(0, 100)
    ax.set_xlabel("Model Confidence (%)", color="#94A3B8", fontsize=10)
    ax.set_ylabel("Density", color="#94A3B8", fontsize=10)
    ax.set_title("Confidence Distribution Across Action Zones", color="#F1F5F9", fontsize=11, pad=10)
    ax.tick_params(colors="#94A3B8")
    for spine in ax.spines.values():
        spine.set_color("#263042")
    ax.legend(facecolor="#0A0D14", edgecolor="#263042", labelcolor="#F1F5F9", fontsize=8, loc="upper left")
    fig.tight_layout()

    st.pyplot(fig, use_container_width=True)
    plt.close(fig)
    st.caption("How to read: curves show where ticket confidence scores fall across the three action zones; further right means higher certainty.")


def render_home_page(cta_target_page=None, secondary_target_page=None) -> None:
    render_hero_banner(
        headline="Book cinema passes. Resolve support in seconds.",
        tagline=(
            "ReelDesk pairs a mock movie-ticketing storefront with an end-to-end AI support agent "
            "that masks PII, classifies intent, retrieves FAQs, and escalates low-confidence cases to a manager."
        ),
    )

    c_cta1, c_cta2, _ = st.columns([1.2, 1.2, 3])
    if cta_target_page is not None:
        if c_cta1.button("Explore Cinema Shop", type="primary", use_container_width=True):
            st.switch_page(cta_target_page)
    if secondary_target_page is not None:
        if c_cta2.button("Open Agent Lab", type="secondary", use_container_width=True):
            st.switch_page(secondary_target_page)

    st.markdown("### System Architecture Flow")
    render_connected_stepper([
        ("🎟️", "Customer Shop", "Pick a movie pass or combo and place a mock order."),
        ("🧾", "My Orders", "Track orders and raise a free-text support ticket."),
        ("🤖", "Support Agent", "Masks PII, cleans text, classifies intent, retrieves FAQs."),
        ("🎯", "Confidence Check", "Compares prediction certainty against the threshold."),
        ("⚡", "Auto or Queue", "High confidence auto-replies; low enters Manager Queue."),
        ("📊", "Dashboard", "Manager reviews escalations, corrects labels, resolves."),
    ])

    render_how_to_demo_card()


def render_live_demo(cfg: dict, retriever_type: str, use_llm: bool, threshold: float) -> None:
    if "ticket_input" not in st.session_state:
        st.session_state["ticket_input"] = ""

    presets = cfg.get("ticketing", {}).get("demo_presets", {})
    if presets:
        st.caption("Confidence presets:")
        p_cols = st.columns(len(presets))
        for col, (level, info) in zip(p_cols, presets.items()):
            col.button(
                info.get("label", level.title()),
                key=f"lab_preset_{level}",
                on_click=_set_example,
                args=(info.get("text", ""),),
                use_container_width=True,
            )

    st.caption("Example tickets by intent:")
    cols = st.columns(len(EXAMPLE_TICKETS))
    for col, (label, sample_text) in zip(cols, EXAMPLE_TICKETS):
        col.button(
            label,
            key=f"ex_{label}",
            on_click=_set_example,
            args=(sample_text,),
            use_container_width=True,
            help=f"Fill the ticket box with a sample {label.lower()} query.",
        )

    ticket_text = st.text_area(
        "Customer Ticket",
        key="ticket_input",
        placeholder="e.g., Hi, I am Rahul Sharma. Where is my order #ORD-12345? Email me at rahul@example.com",
        height=125,
        help="Enter a customer support message to mask PII, classify intent, retrieve FAQs, and draft a reply.",
    )

    if st.button("Analyse", type="primary", help="Run the end-to-end Support Desk Agent pipeline on this ticket."):
        if st.session_state["request_count"] >= MAX_REQUESTS_PER_SESSION:
            st.error(
                f"Session limit reached ({MAX_REQUESTS_PER_SESSION} analyses). Refresh the page to start a new session."
            )
            return

        if not ticket_text or not ticket_text.strip():
            st.warning("Please enter a customer ticket before clicking Analyse.")
            return

        with st.spinner("Analysing ticket, masking PII, retrieving FAQs, and drafting reply..."):
            try:
                pipeline = get_pipeline(retriever_type)
                pipeline.confidence_threshold = threshold
                result = pipeline.run(ticket_text, use_llm=use_llm)
                st.session_state["request_count"] += 1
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

        st.markdown(
            f"""
            <div class="sda-card">
                <div class="sda-card-title">1. Privacy-Masked Ticket</div>
                <div><code>{html.escape(result["masked_text"])}</code></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        confidence = float(result["confidence"])
        confidence_pct = confidence * 100.0
        st.markdown(
            f"""
            <div class="sda-card">
                <div class="sda-card-title">2. Predicted Intent &amp; Confidence</div>
                <span class="sda-intent-pill">{html.escape(str(result["intent"]))}</span>
                <span style="margin-left: 0.75rem; color: #F1F5F9; font-weight: 600;">{confidence:.1%}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.progress(min(max(confidence, 0.0), 1.0))

        st.markdown('<div class="sda-card-title" style="margin-top:0.8rem;">3. Top-3 Matching FAQs</div>', unsafe_allow_html=True)
        for i, faq in enumerate(result["faqs"], start=1):
            st.markdown(
                f"""
                <div class="sda-card">
                    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.35rem;">
                        <strong>#{i} [{html.escape(faq["intent"])}] {html.escape(faq["question"])}</strong>
                        <span style="color:#C4B5FD; font-size:0.85rem;">score: {faq["score"]:.4f}</span>
                    </div>
                    <div style="color:#94A3B8; font-size:0.92rem;">{html.escape(faq["answer"])}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        if result.get("error"):
            st.info(
                f"Gemini API unavailable ({result['error']}). Showing fallback FAQ response instead."
            )
        st.markdown(
            f"""
            <div class="sda-card">
                <div class="sda-card-title">4. Drafted Reply</div>
                <div style="color:#F1F5F9; line-height:1.55;">{html.escape(result["reply"])}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        _render_copy_button(result["reply"])

        if confidence < threshold:
            st.warning(
                f"Escalate to human — confidence ({confidence:.1%}) is below the {threshold:.0%} threshold."
            )

        st.subheader("Ticket Confidence in Context")
        render_confidence_curve(cfg, threshold * 100.0, current_confidence_pct=confidence_pct)


def render_how_it_works() -> None:
    st.subheader("End-to-End Pipeline")
    st.caption("Every ticket flows through five sequential stages before a reply is shown.")

    render_connected_stepper([
        ("🛡️", "1. Mask", "Replaces emails, phones, and names with [EMAIL], [PHONE], [NAME]."),
        ("🧹", "2. Clean", "Lowercases, tokenizes, removes stop words, and lemmatizes text."),
        ("🏷️", "3. Classify", "Predicts one of 8 intents with a confidence score via TF-IDF + ML."),
        ("🔎", "4. Retrieve", "Ranks the Top-3 FAQ entries using cosine similarity."),
        ("💬", "5. Generate", "Drafts a short, FAQ-grounded reply with Gemini (or escalates)."),
    ])


def render_model_results(cfg: dict) -> None:
    st.subheader("Intent Classifier Comparison")
    results = load_results_json(cfg["paths"].get("results_json", "evaluation/results.json"))

    if not results or "model_comparison" not in results:
        st.info(
            "Saved model results not found. Run `python models/train.py` and `python evaluation/evaluate_classifier.py` to generate `evaluation/results.json`."
        )
        return

    best_name = results.get("best_model_name", "")
    best_f1 = results.get("best_macro_f1", 0.0)
    st.success(f"Best Model: **{best_name}** (Macro-F1 = **{best_f1:.4f}**)")

    comp_df = pd.DataFrame(results["model_comparison"])

    def _highlight_best(row):
        if row["Model"] == best_name:
            return ["background-color: rgba(139, 92, 246, 0.22); font-weight: 600;"] * len(row)
        return [""] * len(row)

    st.dataframe(comp_df.style.apply(_highlight_best, axis=1), use_container_width=True, hide_index=True)

    st.subheader("Per-Intent Classification Report")
    report = results.get("classification_report")
    if report:
        rows = []
        for label, metrics in report.items():
            if isinstance(metrics, dict):
                rows.append({
                    "Class / Avg": label,
                    "Precision": round(metrics.get("precision", 0.0), 4),
                    "Recall": round(metrics.get("recall", 0.0), 4),
                    "F1-Score": round(metrics.get("f1-score", 0.0), 4),
                    "Support": int(metrics.get("support", 0)),
                })
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.info("Per-intent report missing. Run `python evaluation/evaluate_classifier.py`.")

    threshold_pct = float(cfg["agent"]["confidence_threshold"]) * 100.0
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Confidence Curve")
        render_confidence_curve(cfg, threshold_pct)

    with col2:
        st.subheader("Class Distribution")
        dist_path = ROOT_DIR / cfg["paths"]["class_distribution_png"]
        if dist_path.exists():
            st.image(str(dist_path), caption="Ticket Class Distribution", use_container_width=True)
        else:
            st.info("Class distribution PNG not found. Run `python evaluation/evaluate_classifier.py`.")


def render_retrieval_results(cfg: dict) -> None:
    st.subheader("FAQ Retrieval Benchmark")
    results = load_results_json(cfg["paths"].get("results_json", "evaluation/results.json"))

    if not results or "retrieval_comparison" not in results:
        st.info(
            "Saved retrieval results not found. Run `python evaluation/evaluate_retrieval.py` to populate `evaluation/results.json`."
        )
        return

    n_test = results.get("retrieval_test_count", 240)
    st.caption(f"Evaluated on {n_test} held-out test tickets (intent match in Top-1 / Top-3 retrieved FAQs).")

    ret_df = pd.DataFrame(results["retrieval_comparison"])
    st.dataframe(ret_df, use_container_width=True, hide_index=True)
    st.bar_chart(ret_df.set_index("Retriever")[["Top-1 Hit Rate", "Top-3 Hit Rate"]])


def render_error_analysis(cfg: dict) -> None:
    st.subheader("Misclassified Tickets")
    mis_df = load_csv(cfg["paths"]["misclassified_csv"])

    if mis_df is None:
        st.info(
            "Misclassified tickets CSV not found. Run `python evaluation/evaluate_classifier.py` first."
        )
    else:
        st.caption(f"Total misclassified test tickets: {len(mis_df)}")
        if len(mis_df) == 0:
            st.success("No misclassified tickets in the test split.")
        else:
            st.dataframe(mis_df, use_container_width=True, hide_index=True)

    st.subheader("Error Analysis Notes")
    st.text_area(
        "Observations & next steps",
        value=(
            "- Most errors occur on mixed-intent tickets that mention two actions "
            "(e.g., requesting a refund while also asking to cancel a subscription).\n"
            "- Confidence thresholding routes ambiguous tickets to a human agent instead of guessing.\n"
            "- Future fix: multi-label intent tagging or fine-tuning a small transformer classifier."
        ),
        height=110,
        key="error_notes",
        help="Editable notes summarizing common misclassification patterns.",
    )

    with st.expander("Technical view"):
        cm_path = ROOT_DIR / cfg["paths"]["confusion_matrix_png"]
        if cm_path.exists():
            st.image(str(cm_path), caption="Confusion Matrix Heatmap", use_container_width=True)
        else:
            st.info("Confusion matrix PNG not found. Run `python evaluation/evaluate_classifier.py`.")


def render_about() -> None:
    st.subheader(f"About {BRAND_NAME}")
    st.markdown(
        """
        **Project Aim:** Automate customer support triage by classifying incoming tickets,
        retrieving the most relevant company FAQs, and drafting polite, grounded replies with Gemini.

        **Dataset Summary:**
        - **1,200** synthetic customer support tickets (~150 per class, including typos, slang,
          polite/angry tones, synthetic PII, and ~15% ambiguous/mixed-intent tickets)
        - **32** curated FAQ entries (4 per intent)
        - **8** intents: `delivery_status`, `refund_request`, `password_reset`, `billing_issue`,
          `cancel_subscription`, `product_info`, `account_update`, `other`

        **Tech Stack:**
        - Python, pandas, scikit-learn, NLTK, joblib, SQLite (`sqlite3`)
        - Sentence-Transformers (`all-MiniLM-L6-v2`)
        - Google Gemini API (`google-genai`)
        - Streamlit, matplotlib, seaborn, pytest
        """
    )


def render_agent_lab(cfg: dict, retriever_type: str, use_llm: bool, threshold: float) -> None:
    st.subheader("Agent Lab (ML Backbone)")
    tab_demo, tab_how, tab_model, tab_retrieval, tab_errors, tab_about = st.tabs([
        "Live demo",
        "How it works",
        "Model results",
        "Retrieval results",
        "Error analysis",
        "About",
    ])
    with tab_demo:
        render_live_demo(cfg, retriever_type, use_llm, threshold)
    with tab_how:
        render_how_it_works()
    with tab_model:
        render_model_results(cfg)
    with tab_retrieval:
        render_retrieval_results(cfg)
    with tab_errors:
        render_error_analysis(cfg)
    with tab_about:
        render_about()


def main() -> None:
    current_role = st.session_state.get("viewing_as", "Reviewer")
    st.set_page_config(
        page_title=f"{BRAND_NAME} — Support Desk Agent",
        page_icon="🎟️",
        layout="wide",
        initial_sidebar_state="collapsed" if current_role == "Customer" else "expanded",
    )
    inject_theme()
    init_demo_db()
    cfg = load_config()

    # Top bar: Brand logo + Viewing as compact segmented control
    col_brand, col_role = st.columns([3, 2])
    with col_brand:
        render_brand_header()
    with col_role:
        role = st.segmented_control(
            "Viewing as",
            ["Reviewer", "Customer", "Manager"],
            default=current_role,
            key="viewing_as",
            label_visibility="collapsed",
            help="Switch perspectives: Reviewer sees all pages; Customer sees Shop & Orders; Manager sees Dashboard.",
        )
        if not role:
            role = "Reviewer"

    retriever_type, use_llm, threshold = render_sidebar(cfg)

    # Define pages
    page_home = None
    page_shop = st.Page(lambda: (render_shop_page(cfg), render_footer()), title="Shop", icon="🎟️", url_path="shop")
    page_orders = st.Page(
        lambda: (render_orders_tickets_page(cfg, retriever_type, use_llm, threshold, MAX_REQUESTS_PER_SESSION), render_footer()),
        title="My orders & tickets",
        icon="🧾",
        url_path="orders",
    )
    page_manager = st.Page(
        lambda: (render_manager_dashboard(cfg, threshold), render_footer()),
        title="Manager dashboard",
        icon="📊",
        url_path="manager",
    )
    page_lab = st.Page(
        lambda: (render_agent_lab(cfg, retriever_type, use_llm, threshold), render_footer()),
        title="Agent Lab",
        icon="🧪",
        url_path="lab",
    )

    cta_primary = page_shop if role in ("Reviewer", "Customer") else page_manager
    cta_secondary = page_lab if role == "Reviewer" else None
    page_home = st.Page(
        lambda: (render_home_page(cta_primary, cta_secondary), render_footer()),
        title="Home",
        icon="🏠",
        url_path="home",
        default=True,
    )

    if role == "Customer":
        pages = [page_home, page_shop, page_orders]
    elif role == "Manager":
        pages = [page_home, page_manager]
    else:
        pages = [page_home, page_shop, page_orders, page_manager, page_lab]

    nav = st.navigation(pages, position="hidden")

    # Top bar nav pills with active page highlighted
    nav_cols = st.columns(len(pages) + 2)
    for idx, p in enumerate(pages):
        is_active = (nav.url_path == p.url_path)
        if nav_cols[idx].button(
            f"{p.icon} {p.title}",
            key=f"top_nav_{p.url_path}",
            type="primary" if is_active else "secondary",
            use_container_width=True,
        ):
            st.switch_page(p)

    st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)
    nav.run()


if __name__ == "__main__":
    main()

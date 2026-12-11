"""Reusable HTML & Streamlit UI components for ReelDesk."""

import html
import streamlit as st
from app.ui.theme import BRAND_NAME, BRAND_TAGLINE, LOGO_SVG


def render_brand_header() -> None:
    st.markdown(
        f"""
        <div class="rd-brand-wrap">
            {LOGO_SVG}
            <div>
                <div class="rd-brand-name">{BRAND_NAME}</div>
                <div class="rd-brand-sub">{BRAND_TAGLINE}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_status_pill(status: str) -> str:
    cls_map = {
        "Auto-replied": "rd-pill rd-pill-teal",
        "Escalated": "rd-pill rd-pill-red",
        "Resolved": "rd-pill rd-pill-green",
        "In review": "rd-pill rd-pill-amber",
    }
    cls = cls_map.get(status, "rd-pill rd-pill-amber")
    return f'<span class="{cls}">{html.escape(status)}</span>'


def render_hero_banner(headline: str, tagline: str, eyebrow: str = "Cinema Support Simulator") -> None:
    st.markdown(
        f"""
        <div class="rd-hero">
            <div class="rd-hero-eyebrow">{html.escape(eyebrow)}</div>
            <h1 class="rd-hero-title">{html.escape(headline)}</h1>
            <p class="rd-hero-sub">{html.escape(tagline)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_connected_stepper(steps: list[tuple[str, str, str]]) -> None:
    """Render a 6-step connected stepper: list of (icon, title, description)."""
    cards_html = []
    for idx, (icon, title, desc) in enumerate(steps, start=1):
        cards_html.append(
            f"""
            <div class="rd-step-card">
                <div class="rd-step-badge">{idx}</div>
                <div class="rd-step-icon">{icon}</div>
                <div class="rd-step-title">{html.escape(title)}</div>
                <div class="rd-step-desc">{html.escape(desc)}</div>
            </div>
            """
        )
    st.markdown(f'<div class="rd-stepper">{"".join(cards_html)}</div>', unsafe_allow_html=True)


def render_how_to_demo_card() -> None:
    st.markdown(
        """
        <div class="rd-glass">
            <div class="rd-card-title">How to Demo ReelDesk</div>
            <ol style="margin:0; padding-left:1.25rem; color:#CBD5E1; line-height:1.7; font-size:0.93rem;">
                <li><strong>Customer Flow (Shop &rarr; My orders &amp; tickets):</strong> Pick a demo customer, book a cinema pass or combo, then raise a support ticket using free text or the <em>Low / Medium / High</em> confidence presets.</li>
                <li><strong>Manager Triage (Manager dashboard):</strong> Inspect open escalations sorted by lowest confidence, edit the AI-drafted reply, correct the intent label, and click <strong>Send &amp; Resolve</strong>.</li>
                <li><strong>Reviewer Controls (Agent Controls &amp; Agent Lab):</strong> Adjust the <strong>Escalation threshold</strong> slider or switch between <code>tfidf</code> and <code>embed</code> retrievers to see live triage behavior and saved evaluation benchmarks.</li>
            </ol>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_footer() -> None:
    st.markdown(
        """
        <div class="rd-footer">
            <span><strong>ReelDesk</strong> &bull; Simulated Cinema Ticketing &amp; AI Support Desk</span>
            <span>Demo only. Do not enter real personal data.</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

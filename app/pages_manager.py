"""Manager Dashboard page for reviewing escalations, correcting labels, and viewing KPIs."""

import html
import json
import os
from pathlib import Path
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import gaussian_kde
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ticketing import db
from ticketing.seed import ensure_seeded, reset_demo_data
from ticketing.workflow import resolve_ticket


@st.cache_data
def _load_faq_lookup(faq_csv_path: str) -> dict[int, dict]:
    path = ROOT_DIR / faq_csv_path
    if not path.exists():
        return {}
    df = pd.read_csv(path)
    return {int(row["faq_id"]): row.to_dict() for _, row in df.iterrows()}


def _check_manager_pin() -> bool:
    required_pin = os.getenv("MANAGER_PIN", "").strip()
    if not required_pin:
        return True
    if st.session_state.get("manager_authed", False):
        return True

    st.subheader("Manager Authentication")
    pin_input = st.text_input("Enter Manager PIN", type="password", key="manager_pin_input")
    if st.button("Unlock Dashboard", type="primary"):
        if pin_input == required_pin:
            st.session_state["manager_authed"] = True
            st.rerun()
        else:
            st.error("Incorrect PIN. Please try again.")
    return False


def _render_db_confidence_curve(tickets: list[dict], threshold_pct: float) -> None:
    if not tickets:
        st.info("No tickets in the database yet.")
        return

    confs = np.array([float(t["confidence"]) * 100.0 for t in tickets], dtype=float)
    fig, ax = plt.subplots(figsize=(7.0, 3.6), facecolor="#0E1117")
    ax.set_facecolor("#161B22")

    ax.axvspan(0, threshold_pct, color="#F85149", alpha=0.14, label="Escalate")
    if threshold_pct < 75:
        ax.axvspan(threshold_pct, 75, color="#D29922", alpha=0.14, label="Review")
    ax.axvspan(max(threshold_pct, 75), 100, color="#3FB950", alpha=0.14, label="Confident")
    ax.axvline(threshold_pct, color="#F85149", linestyle="--", linewidth=1.5)

    is_spike = len(confs) < 3 or float(np.std(confs)) < 1.0
    x_grid = np.linspace(0, 100, 250)
    kde = None
    if not is_spike:
        try:
            kde = gaussian_kde(confs)
            y_vals = kde(x_grid)
            ax.plot(x_grid, y_vals, color="#4F8BF9", linewidth=2.0, label="DB tickets (KDE)")
            ax.fill_between(x_grid, y_vals, color="#4F8BF9", alpha=0.2)
        except np.linalg.LinAlgError:
            is_spike = True

    if is_spike:
        ax.hist(confs, bins=10, range=(0, 100), density=True, color="#4F8BF9", alpha=0.45, edgecolor="#79B8FF", label="DB tickets")

    # Plot every ticket from the DB as a marker
    y_markers = kde(confs) if kde is not None else np.zeros_like(confs) + 0.002
    ax.scatter(confs, y_markers, color="#E6EDF3", edgecolor="#4F8BF9", s=45, zorder=5, label="Tickets")

    ax.set_xlim(0, 100)
    ax.set_xlabel("Confidence (%)", color="#C9D1D9", fontsize=10)
    ax.set_ylabel("Density", color="#C9D1D9", fontsize=10)
    ax.set_title("Live Database Ticket Confidences", color="#E6EDF3", fontsize=11)
    ax.tick_params(colors="#8B949E")
    for spine in ax.spines.values():
        spine.set_color("#30363D")
    ax.legend(facecolor="#0E1117", edgecolor="#30363D", labelcolor="#E6EDF3", fontsize=8, loc="upper left")
    fig.tight_layout()
    st.pyplot(fig, use_container_width=True)
    plt.close(fig)


def render_manager_dashboard(cfg: dict, threshold: float) -> None:
    st.subheader("Manager Dashboard")
    ensure_seeded()

    if not _check_manager_pin():
        return

    col_hdr, col_reset = st.columns([4, 1])
    with col_hdr:
        st.caption("Monitor ticket KPIs, triage escalations, correct intent labels, and send final replies.")
    with col_reset:
        if st.button("Reset demo data", help="Clear and reseed the SQLite demo database."):
            with st.spinner("Resetting and reseeding demo database..."):
                reset_demo_data(use_llm=False)
            st.success("Demo database reset.")
            st.rerun()

    all_tickets = db.list_tickets(order_by="t.confidence ASC")
    if not all_tickets:
        st.info("No tickets in the database yet. Raise a ticket as a Customer or click **Reset demo data**.")
        return

    total = len(all_tickets)
    auto_count = sum(1 for t in all_tickets if t["status"] == "Auto-replied")
    esc_open = sum(1 for t in all_tickets if t["status"] == "Escalated")
    resolved_count = sum(1 for t in all_tickets if t["status"] == "Resolved")
    avg_conf = sum(float(t["confidence"]) for t in all_tickets) / total
    corrections = sum(
        1 for t in all_tickets if t.get("manager_label") and t["manager_label"] != t["intent"]
    )

    # KPI cards
    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("Total Tickets", total)
    k2.metric("Auto-Replied %", f"{(auto_count / total):.1%}")
    k3.metric("Escalated %", f"{(esc_open / total):.1%}")
    k4.metric("Avg Confidence", f"{avg_conf:.1%}")
    k5.metric("Open Escalations", esc_open)
    k6.metric("Label Corrections", corrections)

    st.markdown("---")

    # Filters & Queue
    f1, f2 = st.columns(2)
    status_filter = f1.selectbox("Filter by Status", ["Escalated", "All", "Auto-replied", "Resolved"], index=0)
    intents_list = ["All"] + list(cfg["intents"])
    intent_filter = f2.selectbox("Filter by Intent", intents_list, index=0)

    filtered = [
        t for t in all_tickets
        if (status_filter == "All" or t["status"] == status_filter)
        and (intent_filter == "All" or t["intent"] == intent_filter)
    ]

    st.markdown("#### Escalation & Ticket Queue (sorted by lowest confidence)")
    if not filtered:
        st.info(f"No tickets match status={status_filter} and intent={intent_filter}.")
    else:
        queue_df = pd.DataFrame([
            {
                "ID": t["id"],
                "Customer": t["customer_name"],
                "Order": t.get("order_code") or "—",
                "Status": t["status"],
                "AI Intent": t["intent"],
                "Confidence": round(float(t["confidence"]) * 100, 1),
                "Manager Label": t.get("manager_label") or "—",
                "Masked Text": t["text_masked"][:70] + ("..." if len(t["text_masked"]) > 70 else ""),
            }
            for t in filtered
        ])
        st.dataframe(queue_df, use_container_width=True, hide_index=True)

        # Ticket detail panel
        st.markdown("#### Ticket Detail & Resolution")
        ticket_options = {
            f"#{t['id']} [{t['status']}] ({t['confidence']:.1%}) {t['text_masked'][:50]}": t
            for t in filtered
        }
        chosen_label = st.selectbox("Select Ticket to Review", list(ticket_options.keys()))
        ticket = ticket_options[chosen_label]

        faq_lookup = _load_faq_lookup(cfg["paths"]["faq_csv"])
        try:
            faq_ids = json.loads(ticket["top_faq_ids"]) if ticket.get("top_faq_ids") else []
        except json.JSONDecodeError:
            faq_ids = []

        st.markdown(
            f"""
            <div class="sda-card">
                <div class="sda-card-title">Ticket #{ticket['id']} • {html.escape(ticket['customer_name'])} • {html.escape(ticket['status'])}</div>
                <div style="margin-bottom:0.5rem;"><strong>Masked Text:</strong> <code>{html.escape(ticket['text_masked'])}</code></div>
                <div><strong>AI Intent:</strong> <span class="sda-intent-pill">{html.escape(str(ticket['intent']))}</span>
                <span style="margin-left:0.6rem;">Confidence: <strong>{ticket['confidence']:.1%}</strong></span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.progress(min(max(float(ticket["confidence"]), 0.0), 1.0))

        if faq_ids:
            with st.expander("Top-3 Retrieved FAQs"):
                for fid in faq_ids:
                    faq = faq_lookup.get(int(fid))
                    if faq:
                        st.markdown(f"**#{fid} [{faq['intent']}] {faq['question']}**\n\n{faq['answer']}")

        default_reply = ticket.get("final_reply") or ticket.get("draft_reply") or ""
        if ticket["status"] == "Escalated" and default_reply.startswith("Forwarded to a human agent"):
            default_reply = ticket.get("draft_reply") or ""

        edited_reply = st.text_area(
            "Final Reply to Customer",
            value=default_reply,
            height=120,
            key=f"mgr_reply_{ticket['id']}",
        )

        c_lbl, c_note = st.columns(2)
        all_intents = list(cfg["intents"])
        current_lbl = ticket.get("manager_label") or ticket.get("intent") or "other"
        lbl_idx = all_intents.index(current_lbl) if current_lbl in all_intents else 0
        corrected_label = c_lbl.selectbox("Correct Intent Label", all_intents, index=lbl_idx, key=f"mgr_lbl_{ticket['id']}")
        manager_note = c_note.text_input("Manager Note (optional)", value=ticket.get("manager_note") or "", key=f"mgr_note_{ticket['id']}")

        if st.button("Send & Resolve", type="primary", key=f"resolve_btn_{ticket['id']}"):
            if not edited_reply or not edited_reply.strip():
                st.warning("Final reply cannot be empty.")
            else:
                try:
                    resolve_ticket(
                        ticket_id=ticket["id"],
                        final_reply=edited_reply,
                        manager_label=corrected_label,
                        manager_note=manager_note,
                    )
                    st.success(f"Ticket #{ticket['id']} resolved and reply sent!")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not resolve ticket: {exc}")

        events = db.list_ticket_events(ticket["id"])
        if events:
            with st.expander("Ticket Journey Timeline"):
                for ev in events:
                    st.markdown(f"- **{ev['step']}** (`{ev['at']}`): {ev['detail']}")

    st.markdown("---")
    c_curve, c_chart = st.columns(2)
    with c_curve:
        st.markdown("#### Database Confidence Curve")
        _render_db_confidence_curve(all_tickets, threshold * 100.0)
    with c_chart:
        st.markdown("#### Tickets by Intent")
        intent_counts = pd.Series([t["intent"] or "other" for t in all_tickets]).value_counts()
        st.bar_chart(intent_counts)

"""Customer-facing pages: Shop and My Orders & Tickets."""

import html
from pathlib import Path
import sys
import pandas as pd
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ticketing import db
from ticketing.seed import ensure_seeded
from ticketing.workflow import mark_helpful, mark_not_helpful, raise_ticket

STEP_LABELS = {
    "order_placed": "1. Order Placed",
    "ticket_raised": "2. Ticket Raised",
    "masked": "3. PII Masked",
    "classified": "4. Intent Classified",
    "faqs_retrieved": "5. FAQs Retrieved",
    "reply_drafted": "6. Reply Drafted",
    "auto_replied": "7. Auto-Replied",
    "escalated": "7. Escalated",
    "customer_feedback": "8. Customer Feedback",
    "manager_action": "9. Manager Action",
    "resolved": "10. Resolved",
}


def _select_demo_customer() -> dict | None:
    ensure_seeded()
    customers = db.list_customers()
    if not customers:
        st.info("No demo customers found in the database.")
        return None

    options = {f"{c['name']} ({c['tier']} • {c['email']})": c for c in customers}
    labels = list(options.keys())

    if "active_customer_id" not in st.session_state:
        st.session_state["active_customer_id"] = customers[0]["id"]

    default_idx = 0
    for idx, c in enumerate(customers):
        if c["id"] == st.session_state["active_customer_id"]:
            default_idx = idx
            break

    chosen_label = st.selectbox(
        "Demo Customer",
        labels,
        index=default_idx,
        help="Switch between seeded demo customers to view their orders and tickets.",
    )
    chosen = options[chosen_label]
    st.session_state["active_customer_id"] = chosen["id"]
    return chosen


def _set_customer_ticket_preset(text: str) -> None:
    st.session_state["customer_ticket_text"] = text


def render_shop_page(cfg: dict) -> None:
    st.subheader("Cinema & Ticket Shop")
    st.caption("Browse movie passes, bundles, and combos. Click Buy to create a mock order (no payment).")

    customer = _select_demo_customer()
    if customer is None:
        return

    products = db.list_products()
    if not products:
        st.info("No products available.")
        return

    cols = st.columns(2)
    for idx, prod in enumerate(products):
        col = cols[idx % 2]
        with col:
            with st.container(border=True):
                st.markdown(
                    f"""
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <strong style="font-size:1.05rem; color:#E6EDF3;">{html.escape(prod['name'])}</strong>
                        <span style="color:#79B8FF; font-weight:700;">${prod['price']:.2f}</span>
                    </div>
                    <div style="font-size:0.8rem; color:#8B949E; margin-bottom:0.4rem;">{html.escape(prod['category'])}</div>
                    <div style="font-size:0.9rem; color:#C9D1D9; margin-bottom:0.6rem;">{html.escape(prod['description'])}</div>
                    """,
                    unsafe_allow_html=True,
                )
                c_qty, c_btn = st.columns([1, 1])
                qty = c_qty.number_input(
                    "Qty",
                    min_value=1,
                    max_value=5,
                    value=1,
                    key=f"shop_qty_{prod['id']}",
                    label_visibility="collapsed",
                )
                if c_btn.button("Buy", key=f"buy_{prod['id']}", type="primary", use_container_width=True):
                    try:
                        order = db.create_order(
                            customer_id=customer["id"],
                            product_id=prod["id"],
                            quantity=int(qty),
                            status="Placed",
                        )
                        st.success(
                            f"Order **{order['order_code']}** placed for {qty}x {prod['name']} (${order['total_amount']:.2f}). Go to **My orders & tickets** to track or raise a ticket."
                        )
                    except Exception as exc:
                        st.error(f"Could not place order: {exc}")


def render_orders_tickets_page(
    cfg: dict,
    retriever_type: str,
    use_llm: bool,
    threshold: float,
    max_requests: int = 25,
) -> None:
    st.subheader("My Orders & Support Tickets")
    customer = _select_demo_customer()
    if customer is None:
        return

    orders = db.list_orders_for_customer(customer["id"])

    st.markdown("#### Your Orders")
    if not orders:
        st.info("No orders yet for this customer. Visit the **Shop** tab to place a mock order.")
    else:
        order_rows = [
            {
                "Order Code": o["order_code"],
                "Item": o["product_name"],
                "Qty": o["quantity"],
                "Total": f"${o['total_amount']:.2f}",
                "Status": o["status"],
                "Placed At": o["created_at"],
            }
            for o in orders
        ]
        st.dataframe(pd.DataFrame(order_rows), use_container_width=True, hide_index=True)

    st.markdown("---")
    st.markdown("#### Raise a Support Ticket")

    if "customer_ticket_text" not in st.session_state:
        st.session_state["customer_ticket_text"] = ""
    if "request_count" not in st.session_state:
        st.session_state["request_count"] = 0

    order_choices = {"General / No specific order": None}
    for o in orders:
        order_choices[f"{o['order_code']} — {o['product_name']} ({o['status']})"] = o["id"]

    selected_order_label = st.selectbox(
        "Related Order (optional)",
        list(order_choices.keys()),
        help="Link your support question to a specific order.",
    )
    selected_order_id = order_choices[selected_order_label]

    presets = cfg.get("ticketing", {}).get("demo_presets", {})
    if presets:
        with st.expander("Demo shortcuts (Low / Medium / High confidence presets)"):
            p_cols = st.columns(len(presets))
            for col, (level, info) in zip(p_cols, presets.items()):
                col.button(
                    info.get("label", level.title()),
                    key=f"cust_preset_{level}",
                    on_click=_set_customer_ticket_preset,
                    args=(info.get("text", ""),),
                    use_container_width=True,
                )

    raw_text = st.text_area(
        "Describe your issue",
        key="customer_ticket_text",
        placeholder="e.g., Where is my e-ticket for #ORD-1001? Email me at user@example.com",
        height=115,
        help="Enter any support query. Personal info (email, phone, name) is automatically masked before storage.",
    )

    if st.button("Submit Ticket", type="primary"):
        if st.session_state["request_count"] >= max_requests:
            st.error(
                f"Session limit reached ({max_requests} analyses). Refresh the page to start a new session."
            )
        elif not raw_text or not raw_text.strip():
            st.warning("Please enter your support message before submitting.")
        else:
            with st.spinner("Masking PII, classifying intent, retrieving FAQs, and drafting reply..."):
                try:
                    escalate_other = bool(cfg.get("agent", {}).get("escalate_other", False))
                    res = raise_ticket(
                        customer_id=customer["id"],
                        order_id=selected_order_id,
                        raw_text=raw_text,
                        retriever_type=retriever_type,
                        use_llm=use_llm,
                        threshold=threshold,
                        escalate_other=escalate_other,
                    )
                    st.session_state["request_count"] += 1
                    st.session_state["selected_customer_ticket_id"] = res["ticket"]["id"]
                    st.success(f"Ticket #{res['ticket']['id']} submitted — Status: **{res['ticket']['status']}**")
                except Exception as exc:
                    st.error(f"Could not submit ticket: {exc}")

    st.markdown("---")
    st.markdown("#### Your Tickets & Journey Timeline")
    tickets = db.list_tickets(customer_id=customer["id"])
    if not tickets:
        st.info("No tickets raised yet for this customer.")
        return

    ticket_map = {
        f"#{t['id']} [{t['status']}] {t['text_masked'][:55]}...": t for t in tickets
    }
    ticket_labels = list(ticket_map.keys())

    default_t_idx = 0
    selected_tid = st.session_state.get("selected_customer_ticket_id")
    if selected_tid is not None:
        for idx, t in enumerate(tickets):
            if t["id"] == selected_tid:
                default_t_idx = idx
                break

    chosen_t_label = st.selectbox("Select Ticket to Inspect", ticket_labels, index=default_t_idx)
    ticket = ticket_map[chosen_t_label]

    # Result card
    status_color = {
        "Auto-replied": "#3FB950",
        "Escalated": "#F85149",
        "Resolved": "#4F8BF9",
    }.get(ticket["status"], "#8B949E")

    st.markdown(
        f"""
        <div class="sda-card">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.5rem;">
                <span class="sda-card-title" style="margin-bottom:0;">Ticket #{ticket['id']} {('• ' + ticket['order_code']) if ticket.get('order_code') else ''}</span>
                <span style="color:{status_color}; font-weight:700; font-size:0.9rem;">{html.escape(ticket['status'])}</span>
            </div>
            <div style="margin-bottom:0.5rem;"><strong>Masked Text:</strong> <code>{html.escape(ticket['text_masked'])}</code></div>
            <div style="margin-bottom:0.5rem;">
                <strong>Predicted Intent:</strong> <span class="sda-intent-pill">{html.escape(str(ticket['intent']))}</span>
                <span style="margin-left:0.6rem; color:#C9D1D9;">Confidence: <strong>{ticket['confidence']:.1%}</strong></span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.progress(min(max(float(ticket["confidence"]), 0.0), 1.0))

    reply_text = ticket["final_reply"] or ticket["draft_reply"]
    if ticket["status"] == "Escalated":
        st.warning(reply_text)
    else:
        st.markdown(
            f"""
            <div class="sda-card">
                <div class="sda-card-title">Support Reply</div>
                <div style="color:#E6EDF3; line-height:1.55;">{html.escape(reply_text)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if ticket["status"] == "Auto-replied":
        c_help, c_not = st.columns(2)
        if c_help.button("Helpful", key=f"helpful_{ticket['id']}", use_container_width=True):
            mark_helpful(ticket["id"])
            st.success("Thanks for your feedback!")
        if c_not.button("Not helpful", key=f"not_helpful_{ticket['id']}", use_container_width=True):
            mark_not_helpful(ticket["id"])
            st.session_state["selected_customer_ticket_id"] = ticket["id"]
            st.warning("Escalated to a human manager.")
            st.rerun()

    # Journey timeline
    events = db.list_ticket_events(ticket["id"])
    with st.expander("Journey Timeline", expanded=True):
        if not events:
            st.info("No journey events recorded.")
        else:
            for ev in events:
                label = STEP_LABELS.get(ev["step"], ev["step"].replace("_", " ").title())
                st.markdown(
                    f"- **{label}** (`{ev['at']}`): {ev['detail']}"
                )

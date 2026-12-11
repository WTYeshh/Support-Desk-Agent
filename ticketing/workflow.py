"""Ticket workflow rules, status transitions, and event logging."""

import json
from pathlib import Path
import yaml

from ticketing.agent_service import analyze_ticket
from ticketing import db

ROOT_DIR = Path(__file__).resolve().parent.parent

ESCALATED_CUSTOMER_MESSAGE = (
    "Forwarded to a human agent. A support specialist will review your ticket shortly."
)


def load_workflow_defaults() -> tuple[float, bool]:
    with open(ROOT_DIR / "config.yaml", "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    agent_cfg = cfg.get("agent", {})
    threshold = float(agent_cfg.get("confidence_threshold", 0.45))
    escalate_other = bool(agent_cfg.get("escalate_other", False))
    return threshold, escalate_other


def should_escalate(
    intent: str | None,
    confidence: float,
    threshold: float | None = None,
    escalate_other: bool | None = None,
) -> tuple[bool, str]:
    """Evaluate escalation rule:
    - confidence >= threshold -> Auto-replied
    - confidence < threshold  -> Escalated ('low_confidence')
    - optional escalate_other -> Escalated ('other_intent')
    """
    default_threshold, default_escalate_other = load_workflow_defaults()
    th = default_threshold if threshold is None else float(threshold)
    esc_other = default_escalate_other if escalate_other is None else bool(escalate_other)

    if float(confidence) < th:
        return True, f"low_confidence ({confidence:.1%} < {th:.1%})"
    if esc_other and intent == "other":
        return True, "other_intent"
    return False, "confident"


def raise_ticket(
    customer_id: int,
    raw_text: str,
    order_id: int | None = None,
    retriever_type: str = "tfidf",
    use_llm: bool = True,
    threshold: float | None = None,
    escalate_other: bool | None = None,
    db_path: str | Path | None = None,
) -> dict:
    """Run mask -> clean -> classify -> retrieve -> draft, apply workflow rules, and persist."""
    if not raw_text or not raw_text.strip():
        raise ValueError("Ticket text cannot be empty.")

    default_threshold, _ = load_workflow_defaults()
    effective_threshold = default_threshold if threshold is None else float(threshold)

    analysis = analyze_ticket(
        raw_text=raw_text,
        retriever_type=retriever_type,
        use_llm=use_llm,
        threshold=effective_threshold,
    )

    escalate, reason = should_escalate(
        intent=analysis["intent"],
        confidence=analysis["confidence"],
        threshold=effective_threshold,
        escalate_other=escalate_other,
    )

    status = "Escalated" if escalate else "Auto-replied"
    final_reply = ESCALATED_CUSTOMER_MESSAGE if escalate else analysis["draft_reply"]
    faq_ids = [int(f["faq_id"]) for f in analysis["faqs"] if "faq_id" in f]

    ticket_id = db.create_ticket(
        customer_id=customer_id,
        order_id=order_id,
        text_masked=analysis["masked_text"],
        intent=analysis["intent"],
        confidence=analysis["confidence"],
        retriever=retriever_type,
        top_faq_ids=json.dumps(faq_ids),
        draft_reply=analysis["draft_reply"],
        final_reply=final_reply,
        status=status,
        used_gemini=analysis["used_gemini"],
        db_path=db_path,
    )

    # Journey timeline events
    if order_id is not None:
        order = db.get_order(order_id, db_path=db_path)
        if order:
            db.add_ticket_event(
                ticket_id,
                "order_placed",
                f"Order {order['order_code']} ({order['product_name']}, status: {order['status']})",
                db_path=db_path,
            )

    db.add_ticket_event(ticket_id, "ticket_raised", "Customer submitted support ticket", db_path=db_path)
    db.add_ticket_event(ticket_id, "masked", analysis["masked_text"], db_path=db_path)
    db.add_ticket_event(
        ticket_id,
        "classified",
        f"Intent={analysis['intent']} (confidence={analysis['confidence']:.1%})",
        db_path=db_path,
    )
    faq_summary = ", ".join(
        f"#{f['faq_id']} ({f['score']:.2f})" for f in analysis["faqs"]
    ) or "None"
    db.add_ticket_event(ticket_id, "faqs_retrieved", f"Top-3 FAQs ({retriever_type}): {faq_summary}", db_path=db_path)

    draft_mode = "Gemini RAG" if analysis["used_gemini"] else "FAQ fallback"
    db.add_ticket_event(ticket_id, "reply_drafted", f"Drafted via {draft_mode}", db_path=db_path)

    if escalate:
        db.add_ticket_event(ticket_id, "escalated", f"Escalated to manager ({reason})", db_path=db_path)
    else:
        db.add_ticket_event(ticket_id, "auto_replied", f"Auto-replied ({reason})", db_path=db_path)

    ticket = db.get_ticket(ticket_id, db_path=db_path)
    events = db.list_ticket_events(ticket_id, db_path=db_path)
    return {
        "ticket": ticket,
        "events": events,
        "faqs": analysis["faqs"],
        "analysis": analysis,
    }


def mark_helpful(ticket_id: int, db_path: str | Path | None = None) -> None:
    ticket = db.get_ticket(ticket_id, db_path=db_path)
    if ticket is None:
        raise ValueError(f"Ticket {ticket_id} not found.")
    db.add_ticket_event(ticket_id, "customer_feedback", "Customer marked reply as Helpful", db_path=db_path)


def mark_not_helpful(ticket_id: int, db_path: str | Path | None = None) -> None:
    ticket = db.get_ticket(ticket_id, db_path=db_path)
    if ticket is None:
        raise ValueError(f"Ticket {ticket_id} not found.")
    db.update_ticket(
        ticket_id,
        status="Escalated",
        final_reply=ESCALATED_CUSTOMER_MESSAGE,
        clear_resolved_at=True,
        db_path=db_path,
    )
    db.add_ticket_event(ticket_id, "escalated", "Escalated: customer unhappy (Not helpful)", db_path=db_path)


def resolve_ticket(
    ticket_id: int,
    final_reply: str,
    manager_label: str | None = None,
    manager_note: str | None = None,
    db_path: str | Path | None = None,
) -> dict:
    ticket = db.get_ticket(ticket_id, db_path=db_path)
    if ticket is None:
        raise ValueError(f"Ticket {ticket_id} not found.")
    if not final_reply or not final_reply.strip():
        raise ValueError("Final reply cannot be empty.")

    resolved_ts = db.utc_now()
    db.update_ticket(
        ticket_id,
        status="Resolved",
        final_reply=final_reply.strip(),
        manager_label=manager_label,
        manager_note=manager_note,
        resolved_at=resolved_ts,
        db_path=db_path,
    )

    detail_parts = ["Manager edited/approved reply"]
    if manager_label and manager_label != ticket.get("intent"):
        detail_parts.append(f"corrected label: {ticket.get('intent')} -> {manager_label}")
    if manager_note and manager_note.strip():
        detail_parts.append(f"note: {manager_note.strip()}")

    db.add_ticket_event(ticket_id, "manager_action", "; ".join(detail_parts), db_path=db_path)
    db.add_ticket_event(ticket_id, "resolved", "Ticket resolved and reply sent to customer", db_path=db_path)
    return db.get_ticket(ticket_id, db_path=db_path)

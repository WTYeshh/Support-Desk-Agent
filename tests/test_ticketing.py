"""Pytest suite for the simulated ticketing system (Phase A)."""

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ticketing import db
from ticketing.agent_service import analyze_ticket
from ticketing.seed import ensure_seeded, reset_demo_data
from ticketing.workflow import (
    mark_helpful,
    mark_not_helpful,
    raise_ticket,
    resolve_ticket,
    should_escalate,
)


def test_threshold_boundary():
    # Exactly 45% (0.45) must auto-reply; 44.9% (0.449) must escalate
    esc_45, _ = should_escalate("delivery_status", 0.45, threshold=0.45, escalate_other=False)
    esc_449, _ = should_escalate("delivery_status", 0.449, threshold=0.45, escalate_other=False)
    assert esc_45 is False
    assert esc_449 is True

    # Optional escalate_other flag
    esc_other_off, _ = should_escalate("other", 0.90, threshold=0.45, escalate_other=False)
    esc_other_on, reason = should_escalate("other", 0.90, threshold=0.45, escalate_other=True)
    assert esc_other_off is False
    assert esc_other_on is True
    assert reason == "other_intent"


def test_agent_service_wrapper_returns_required_keys():
    res = analyze_ticket(
        "Where is my order? It was supposed to arrive 5 days ago.",
        retriever_type="tfidf",
        use_llm=False,
    )
    required_keys = {"masked_text", "intent", "confidence", "faqs", "draft_reply", "used_gemini"}
    assert required_keys.issubset(res.keys())
    assert len(res["faqs"]) == 3
    assert all("score" in faq for faq in res["faqs"])
    assert res["used_gemini"] is False


def test_db_init_and_seed_idempotent(tmp_path):
    db_file = tmp_path / "test_ticketing.db"
    db.init_db(db_file)
    db.init_db(db_file)  # Second init must be a no-op

    ensure_seeded(db_file, use_llm=False)
    first_customers = len(db.list_customers(db_file))
    first_products = len(db.list_products(db_file))
    first_tickets = len(db.list_tickets(db_path=db_file))

    ensure_seeded(db_file, use_llm=False)  # Second seed must not duplicate rows
    assert first_customers == 3
    assert first_products == 8
    assert first_tickets == 12
    assert len(db.list_customers(db_file)) == first_customers
    assert len(db.list_products(db_file)) == first_products
    assert len(db.list_tickets(db_path=db_file)) == first_tickets


def test_only_masked_text_is_stored(tmp_path):
    db_file = tmp_path / "mask_check.db"
    db.init_db(db_file)
    with db.get_connection(db_file) as conn:
        cur = conn.execute(
            "INSERT INTO customers (name, email, tier, created_at) VALUES (?, ?, ?, ?);",
            ("Demo User", "demo@example.com", "Standard", db.utc_now()),
        )
        cust_id = int(cur.lastrowid)
        conn.commit()

    raw = "Hi, I am Rahul Sharma. Where is my order? Email rahul@example.com or call 9876543210."
    created = raise_ticket(
        customer_id=cust_id,
        raw_text=raw,
        use_llm=False,
        threshold=0.10,
        db_path=db_file,
    )
    stored_text = created["ticket"]["text_masked"]
    assert "[NAME]" in stored_text
    assert "[EMAIL]" in stored_text
    assert "[PHONE]" in stored_text
    assert "Rahul Sharma" not in stored_text
    assert "rahul@example.com" not in stored_text
    assert "9876543210" not in stored_text


def test_status_transitions_and_journey_events(tmp_path):
    db_file = tmp_path / "workflow.db"
    ensure_seeded(db_file, use_llm=False)
    customers = db.list_customers(db_file)
    orders = db.list_orders_for_customer(customers[0]["id"], db_path=db_file)

    # 1. Auto-replied with low threshold
    res = raise_ticket(
        customer_id=customers[0]["id"],
        order_id=orders[0]["id"],
        raw_text="Where is my order? It was supposed to arrive 5 days ago.",
        use_llm=False,
        threshold=0.20,
        db_path=db_file,
    )
    tid = res["ticket"]["id"]
    assert res["ticket"]["status"] == "Auto-replied"
    steps = [e["step"] for e in res["events"]]
    assert {"order_placed", "ticket_raised", "masked", "classified", "faqs_retrieved", "reply_drafted", "auto_replied"}.issubset(steps)

    # 2. Mark helpful logs feedback
    mark_helpful(tid, db_path=db_file)
    events = db.list_ticket_events(tid, db_path=db_file)
    assert events[-1]["step"] == "customer_feedback"

    # 3. Mark not helpful -> Escalated ("customer unhappy")
    mark_not_helpful(tid, db_path=db_file)
    t_after_unhappy = db.get_ticket(tid, db_path=db_file)
    assert t_after_unhappy["status"] == "Escalated"
    events = db.list_ticket_events(tid, db_path=db_file)
    assert events[-1]["step"] == "escalated"
    assert "customer unhappy" in events[-1]["detail"]

    # 4. Manager resolves with label correction and note -> Resolved
    resolved = resolve_ticket(
        tid,
        final_reply="We checked your shipment and it arrives tomorrow.",
        manager_label="delivery_status",
        manager_note="Confirmed with courier.",
        db_path=db_file,
    )
    assert resolved["status"] == "Resolved"
    assert resolved["manager_label"] == "delivery_status"
    assert resolved["manager_note"] == "Confirmed with courier."
    assert resolved["resolved_at"] is not None

    # 5. Reset demo data works cleanly
    reset_demo_data(db_file, use_llm=False)
    assert len(db.list_tickets(db_path=db_file)) == 12

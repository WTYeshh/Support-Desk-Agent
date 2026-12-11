"""Web service layer bridging FastAPI routes with ticketing/, agent/, and SQLite."""

import json
from pathlib import Path
import time
import yaml

from agent.prompt import DEFAULT_PROMPT_TEMPLATE, build_prompt, get_active_prompt
from ticketing import db
from ticketing.agent_service import analyze_ticket, get_pipeline_instance
from ticketing.workflow import ESCALATED_CUSTOMER_MESSAGE, should_escalate

ROOT_DIR = Path(__file__).resolve().parent.parent


def load_config() -> dict:
    with open(ROOT_DIR / "config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_intent_display_map() -> dict[str, str]:
    cfg = load_config()
    return dict(cfg.get("intent_display_names", {}))


def get_settings(db_path: str | Path | None = None) -> dict:
    with db.get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM settings WHERE id = 1;").fetchone()
    if row:
        return dict(row)
    return {
        "id": 1,
        "retriever": "tfidf",
        "use_gemini": 1,
        "threshold": 0.45,
        "escalate_other": 0,
        "updated_by": "system",
        "updated_at": db.utc_now(),
    }


def update_settings(
    retriever: str,
    use_gemini: bool,
    threshold: float,
    escalate_other: bool,
    updated_by: str,
    db_path: str | Path | None = None,
) -> dict:
    now = db.utc_now()
    ret = "embed" if retriever == "embed" else "tfidf"
    th = max(0.05, min(0.95, float(threshold)))
    with db.get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE settings
            SET retriever = ?, use_gemini = ?, threshold = ?, escalate_other = ?, updated_by = ?, updated_at = ?
            WHERE id = 1;
            """,
            (ret, 1 if use_gemini else 0, th, 1 if escalate_other else 0, updated_by, now),
        )
        conn.commit()
    log_audit(
        updated_by,
        "update_settings",
        f"retriever={ret}, use_gemini={use_gemini}, threshold={th:.2f}, escalate_other={escalate_other}",
        db_path=db_path,
    )
    return get_settings(db_path)


def log_audit(user: str, action: str, detail: str, db_path: str | Path | None = None) -> None:
    now = db.utc_now()
    with db.get_connection(db_path) as conn:
        conn.execute(
            "INSERT INTO audit_log (user, action, detail, at) VALUES (?, ?, ?, ?);",
            (user, action, detail, now),
        )
        conn.commit()


def list_audit_log(limit: int = 100, db_path: str | Path | None = None) -> list[dict]:
    with db.get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?;",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def add_notification(user_id: int, text: str, db_path: str | Path | None = None) -> None:
    now = db.utc_now()
    with db.get_connection(db_path) as conn:
        conn.execute(
            "INSERT INTO notifications (user_id, text, read, at) VALUES (?, ?, 0, ?);",
            (user_id, text, now),
        )
        conn.commit()


def list_notifications(user_id: int, limit: int = 20, db_path: str | Path | None = None) -> list[dict]:
    with db.get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT ?;",
            (user_id, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def unread_notification_count(user_id: int, db_path: str | Path | None = None) -> int:
    with db.get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM notifications WHERE user_id = ? AND read = 0;",
            (user_id,),
        ).fetchone()
    return int(row["cnt"]) if row else 0


def mark_notifications_read(user_id: int, db_path: str | Path | None = None) -> None:
    with db.get_connection(db_path) as conn:
        conn.execute("UPDATE notifications SET read = 1 WHERE user_id = ?;", (user_id,))
        conn.commit()


def _ensure_shadow_customer(user: dict, db_path: str | Path | None = None) -> int:
    """Ensure a customers row exists for FK compatibility on tickets."""
    with db.get_connection(db_path) as conn:
        row = conn.execute("SELECT id FROM customers WHERE email = ?;", (user["email"],)).fetchone()
        if row:
            return int(row["id"])
        cur = conn.execute(
            "INSERT INTO customers (name, email, tier, created_at) VALUES (?, ?, 'Standard', ?);",
            (user["name"], user["email"], db.utc_now()),
        )
        conn.commit()
        return int(cur.lastrowid)


def add_message(ticket_id: int, sender_type: str, body: str, db_path: str | Path | None = None) -> None:
    with db.get_connection(db_path) as conn:
        conn.execute(
            "INSERT INTO messages (ticket_id, sender_type, body, created_at) VALUES (?, ?, ?, ?);",
            (ticket_id, sender_type, body, db.utc_now()),
        )
        conn.commit()


def list_messages(ticket_id: int, db_path: str | Path | None = None) -> list[dict]:
    with db.get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM messages WHERE ticket_id = ? ORDER BY id ASC;",
            (ticket_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def create_client_ticket(
    user: dict,
    raw_text: str,
    booking_id: int | None = None,
    db_path: str | Path | None = None,
) -> dict:
    if not raw_text or not raw_text.strip():
        raise ValueError("Please enter your support message.")
    if len(raw_text) > 2000:
        raise ValueError("Message is too long (max 2,000 characters).")

    settings = get_settings(db_path)
    retriever = settings["retriever"]
    use_llm = bool(settings["use_gemini"])
    threshold = float(settings["threshold"])
    escalate_other = bool(settings["escalate_other"])

    t0 = time.perf_counter()
    analysis = analyze_ticket(
        raw_text=raw_text,
        retriever_type=retriever,
        use_llm=use_llm,
        threshold=threshold,
    )
    latency_ms = round((time.perf_counter() - t0) * 1000, 1)

    escalate, reason = should_escalate(
        intent=analysis["intent"],
        confidence=analysis["confidence"],
        threshold=threshold,
        escalate_other=escalate_other,
    )

    status = "Escalated" if escalate else "Auto-replied"
    customer_reply = ESCALATED_CUSTOMER_MESSAGE if escalate else analysis["draft_reply"]
    faq_ids = [int(f["faq_id"]) for f in analysis["faqs"] if "faq_id" in f]

    cust_id = _ensure_shadow_customer(user, db_path=db_path)
    now = db.utc_now()

    with db.get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO tickets (
                order_id, customer_id, user_id, booking_id, text_masked, intent, confidence,
                retriever, top_faq_ids, draft_reply, final_reply, status,
                used_gemini, created_at
            ) VALUES (NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                cust_id,
                user["id"],
                booking_id,
                analysis["masked_text"],
                analysis["intent"],
                analysis["confidence"],
                retriever,
                json.dumps(faq_ids),
                analysis["draft_reply"],
                customer_reply,
                status,
                1 if analysis["used_gemini"] else 0,
                now,
            ),
        )
        conn.commit()
        ticket_id = int(cur.lastrowid)

    # Conversation thread (only masked text stored!)
    add_message(ticket_id, "client", analysis["masked_text"], db_path=db_path)
    add_message(ticket_id, "ai", customer_reply, db_path=db_path)

    # Journey events
    db.add_ticket_event(ticket_id, "ticket_raised", f"Client submitted ticket (latency {latency_ms}ms)", db_path=db_path)
    db.add_ticket_event(ticket_id, "masked", analysis["masked_text"], db_path=db_path)
    db.add_ticket_event(
        ticket_id,
        "classified",
        f"Intent={analysis['intent']} (confidence={analysis['confidence']:.1%})",
        db_path=db_path,
    )
    if escalate:
        db.add_ticket_event(ticket_id, "escalated", f"Escalated ({reason})", db_path=db_path)
        add_notification(user["id"], f"Ticket #{ticket_id} was forwarded to a human agent.", db_path=db_path)
    else:
        db.add_ticket_event(ticket_id, "auto_replied", f"Auto-replied ({reason})", db_path=db_path)
        add_notification(user["id"], f"Support Agent (AI) replied to Ticket #{ticket_id}.", db_path=db_path)

    return get_web_ticket(ticket_id, db_path=db_path)


def post_client_followup(
    ticket_id: int,
    user: dict,
    raw_text: str,
    db_path: str | Path | None = None,
) -> dict:
    if not raw_text or not raw_text.strip():
        raise ValueError("Follow-up message cannot be empty.")
    if len(raw_text) > 2000:
        raise ValueError("Message is too long (max 2,000 characters).")

    settings = get_settings(db_path)
    analysis = analyze_ticket(
        raw_text=raw_text,
        retriever_type=settings["retriever"],
        use_llm=bool(settings["use_gemini"]),
        threshold=float(settings["threshold"]),
    )
    escalate, reason = should_escalate(
        intent=analysis["intent"],
        confidence=analysis["confidence"],
        threshold=float(settings["threshold"]),
        escalate_other=bool(settings["escalate_other"]),
    )

    add_message(ticket_id, "client", analysis["masked_text"], db_path=db_path)
    new_status = "Escalated" if escalate else "Auto-replied"
    reply = ESCALATED_CUSTOMER_MESSAGE if escalate else analysis["draft_reply"]
    add_message(ticket_id, "ai", reply, db_path=db_path)

    db.update_ticket(
        ticket_id,
        status=new_status,
        final_reply=reply,
        clear_resolved_at=True,
        db_path=db_path,
    )
    db.add_ticket_event(
        ticket_id,
        "escalated" if escalate else "auto_replied",
        f"Follow-up processed ({reason})",
        db_path=db_path,
    )
    return get_web_ticket(ticket_id, db_path=db_path)


def client_feedback(ticket_id: int, user: dict, helpful: bool, db_path: str | Path | None = None) -> dict:
    current = get_web_ticket(ticket_id, db_path=db_path)
    if helpful:
        db.add_ticket_event(ticket_id, "customer_feedback", "Client marked reply as Helpful", db_path=db_path)
    elif current and current["status"] != "Escalated":
        db.update_ticket(
            ticket_id,
            status="Escalated",
            final_reply=ESCALATED_CUSTOMER_MESSAGE,
            clear_resolved_at=True,
            db_path=db_path,
        )
        add_message(ticket_id, "ai", ESCALATED_CUSTOMER_MESSAGE, db_path=db_path)
        db.add_ticket_event(ticket_id, "escalated", "Escalated: customer unhappy (Not helpful)", db_path=db_path)
        add_notification(user["id"], f"Ticket #{ticket_id} escalated to a human specialist.", db_path=db_path)
    return get_web_ticket(ticket_id, db_path=db_path)


def get_web_ticket(ticket_id: int, user_id: int | None = None, db_path: str | Path | None = None) -> dict | None:
    with db.get_connection(db_path) as conn:
        sql = """
            SELECT t.*, u.name AS user_name, u.email AS user_email,
                   b.booking_code AS booking_code, b.movie_title AS movie_title,
                   b.showtime AS showtime, b.seats_json AS seats_json
            FROM tickets t
            LEFT JOIN users u ON t.user_id = u.id
            LEFT JOIN bookings b ON t.booking_id = b.id
            WHERE t.id = ?
        """
        params: list = [ticket_id]
        if user_id is not None:
            sql += " AND t.user_id = ?"
            params.append(user_id)
        row = conn.execute(sql + ";", params).fetchone()
    if not row:
        return None
    item = dict(row)
    if item.get("seats_json"):
        item["seats"] = json.loads(item["seats_json"])
    else:
        item["seats"] = []
    return item


def list_web_tickets(
    user_id: int | None = None,
    status: str | None = None,
    intent: str | None = None,
    sort: str = "confidence_asc",
    db_path: str | Path | None = None,
) -> list[dict]:
    clauses = []
    params: list = []
    if user_id is not None:
        clauses.append("t.user_id = ?")
        params.append(user_id)
    if status and status != "All":
        clauses.append("t.status = ?")
        params.append(status)
    if intent and intent != "All":
        clauses.append("t.intent = ?")
        params.append(intent)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    if sort == "oldest":
        order_sql = "t.id ASC"
    elif sort == "newest":
        order_sql = "t.id DESC"
    else:
        order_sql = "t.confidence ASC, t.id ASC"

    sql = f"""
        SELECT t.*, u.name AS user_name, u.email AS user_email,
               b.booking_code AS booking_code, b.movie_title AS movie_title
        FROM tickets t
        LEFT JOIN users u ON t.user_id = u.id
        LEFT JOIN bookings b ON t.booking_id = b.id
        {where_sql}
        ORDER BY {order_sql};
    """
    with db.get_connection(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def generate_admin_reply(
    ticket_id: int,
    admin_email: str,
    manager_label: str | None = None,
    manager_note: str | None = None,
    db_path: str | Path | None = None,
) -> dict:
    """Use Gemini API to generate a polished human-approved reply preview."""
    ticket = get_web_ticket(ticket_id, db_path=db_path)
    if not ticket:
        raise ValueError("Ticket not found")

    cfg = load_config()
    settings = get_settings(db_path)
    faq_path = ROOT_DIR / cfg["paths"]["faq_csv"]
    faq_map = {}
    if faq_path.exists():
        faq_df = pd.read_csv(faq_path) if "pd" in globals() else __import__("pandas").read_csv(faq_path)
        faq_map = {int(r["faq_id"]): r.to_dict() for _, r in faq_df.iterrows()}

    try:
        faq_ids = json.loads(ticket["top_faq_ids"]) if ticket.get("top_faq_ids") else []
    except json.JSONDecodeError:
        faq_ids = []
    faqs = [faq_map[int(fid)] for fid in faq_ids if int(fid) in faq_map]

    intent_to_use = manager_label or ticket.get("manager_label") or ticket.get("intent") or "other"
    prompt = build_prompt(ticket["text_masked"], intent_to_use, faqs)
    if manager_note and manager_note.strip():
        prompt += f"\n\nHuman agent guidance (incorporate politely): {manager_note.strip()}"

    pipeline = get_pipeline_instance(settings["retriever"])
    used_gemini = False
    error = None
    try:
        active_ver, _ = get_active_prompt()
        reply = pipeline.gemini.generate(prompt, use_cache=False, prompt_version=active_ver)
        used_gemini = True
        with db.get_connection(db_path) as conn:
            conn.execute("UPDATE tickets SET used_gemini = 1, draft_reply = ? WHERE id = ?;", (reply, ticket_id))
            conn.commit()
    except Exception as exc:
        error = str(exc)
        best_faq = faqs[0]["answer"] if faqs else "Thank you for reaching out. Our support team has reviewed your request and resolved it."
        reply = best_faq

    log_audit(admin_email, "generate_admin_reply", f"Ticket #{ticket_id} (used_gemini={used_gemini})", db_path=db_path)
    return {"reply": reply, "used_gemini": used_gemini, "error": error}


def admin_resolve_ticket(
    ticket_id: int,
    admin_email: str,
    final_reply: str,
    manager_label: str | None = None,
    manager_note: str | None = None,
    mark_resolved: bool = True,
    db_path: str | Path | None = None,
) -> dict:
    ticket = get_web_ticket(ticket_id, db_path=db_path)
    if not ticket:
        raise ValueError("Ticket not found")
    if not final_reply or not final_reply.strip():
        raise ValueError("Reply cannot be empty.")

    new_status = "Resolved" if mark_resolved else "Auto-replied"
    resolved_at = db.utc_now() if mark_resolved else None

    db.update_ticket(
        ticket_id,
        status=new_status,
        final_reply=final_reply.strip(),
        manager_label=manager_label,
        manager_note=manager_note,
        resolved_at=resolved_at,
        clear_resolved_at=not mark_resolved,
        db_path=db_path,
    )
    add_message(ticket_id, "admin", final_reply.strip(), db_path=db_path)
    db.add_ticket_event(
        ticket_id,
        "resolved" if mark_resolved else "manager_action",
        f"Human agent ({admin_email}) replied" + (f" [label={manager_label}]" if manager_label else ""),
        db_path=db_path,
    )
    log_audit(admin_email, "resolve_ticket", f"Ticket #{ticket_id} -> {new_status}", db_path=db_path)
    if ticket.get("user_id"):
        add_notification(
            int(ticket["user_id"]),
            f"Human agent replied to Ticket #{ticket_id} ({new_status}).",
            db_path=db_path,
        )
    return get_web_ticket(ticket_id, db_path=db_path)


def validate_prompt_template(template: str) -> tuple[bool, list[str], str | None]:
    """Validate required placeholders {ticket}, {intent}, {faqs} and warn if FAQ-only rule missing."""
    missing = [ph for ph in ("{ticket}", "{intent}", "{faqs}") if ph not in template]
    if missing:
        return False, missing, None
    warning = None
    lower = template.lower()
    if "only" not in lower or "faq" not in lower:
        warning = "Warning: the 'use ONLY the FAQ context' grounding rule appears to be missing or altered."
    return True, [], warning


def list_prompt_versions(db_path: str | Path | None = None) -> list[dict]:
    with db.get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM prompt_versions ORDER BY version DESC;").fetchall()
    return [dict(r) for r in rows]


def publish_prompt_version(
    template: str,
    note: str,
    created_by: str,
    db_path: str | Path | None = None,
) -> dict:
    ok, missing, _ = validate_prompt_template(template)
    if not ok:
        raise ValueError(f"Prompt must contain placeholders: {', '.join(missing)}")

    now = db.utc_now()
    with db.get_connection(db_path) as conn:
        max_v = conn.execute("SELECT COALESCE(MAX(version), 0) FROM prompt_versions;").fetchone()[0]
        next_v = int(max_v) + 1
        conn.execute("UPDATE prompt_versions SET is_active = 0;")
        conn.execute(
            """
            INSERT INTO prompt_versions (version, template, note, created_by, created_at, is_active)
            VALUES (?, ?, ?, ?, ?, 1);
            """,
            (next_v, template, note.strip() or f"Published v{next_v}", created_by, now),
        )
        conn.commit()
    log_audit(created_by, "publish_prompt", f"Published prompt v{next_v}", db_path=db_path)
    return {"version": next_v, "template": template}


def rollback_prompt_version(version: int, actor: str, db_path: str | Path | None = None) -> None:
    with db.get_connection(db_path) as conn:
        row = conn.execute("SELECT id FROM prompt_versions WHERE version = ?;", (version,)).fetchone()
        if not row:
            raise ValueError(f"Prompt version {version} not found.")
        conn.execute("UPDATE prompt_versions SET is_active = 0;")
        conn.execute("UPDATE prompt_versions SET is_active = 1 WHERE version = ?;", (version,))
        conn.commit()
    log_audit(actor, "rollback_prompt", f"Rolled back active prompt to v{version}", db_path=db_path)


def reset_prompt_default(actor: str, db_path: str | Path | None = None) -> dict:
    return publish_prompt_version(
        DEFAULT_PROMPT_TEMPLATE,
        "Reset to default prompt template",
        actor,
        db_path=db_path,
    )


def run_playground_trace(
    raw_text: str,
    template_override: str | None = None,
    retriever_override: str | None = None,
    use_gemini_override: bool | None = None,
    threshold_override: float | None = None,
) -> dict:
    """Run every pipeline step for the Agent Studio Playground."""
    from preprocessing.mask_pii import mask_pii
    from preprocessing.clean import clean_text

    settings = get_settings()
    retriever = retriever_override if retriever_override in ("tfidf", "embed") else settings["retriever"]
    use_llm = bool(settings["use_gemini"]) if use_gemini_override is None else bool(use_gemini_override)
    threshold = float(settings["threshold"]) if threshold_override is None else float(threshold_override)

    masked = mask_pii(raw_text or "")
    cleaned = clean_text(masked)
    t0 = time.perf_counter()
    analysis = analyze_ticket(
        raw_text=raw_text or "",
        retriever_type=retriever,
        use_llm=False,
        threshold=threshold,
    )
    final_prompt = build_prompt(
        masked,
        analysis["intent"] or "other",
        analysis["faqs"],
        template_override=template_override,
    )
    reply = analysis["draft_reply"]
    error = analysis["error"]
    used_gemini = False
    if use_llm and not analysis["empty"] and analysis["confidence"] >= threshold:
        pipeline = get_pipeline_instance(retriever)
        if pipeline.gemini._client is not None:
            try:
                active_ver, _ = get_active_prompt()
                ver_key = "test" if template_override is not None else active_ver
                reply = pipeline.gemini.generate(final_prompt, use_cache=(template_override is None), prompt_version=ver_key)
                used_gemini = True
            except Exception as exc:
                error = str(exc)
                best_faq = analysis["faqs"][0]["answer"] if analysis["faqs"] else "Escalating to human."
                reply = f"[Fallback FAQ Reply] {best_faq}"

    latency_ms = round((time.perf_counter() - t0) * 1000, 1)
    return {
        "masked_text": masked,
        "cleaned_text": cleaned,
        "intent": analysis["intent"],
        "confidence": analysis["confidence"],
        "escalate": analysis["escalate"],
        "retriever": retriever,
        "threshold": threshold,
        "faqs": analysis["faqs"],
        "final_prompt": final_prompt,
        "reply": reply,
        "used_gemini": used_gemini,
        "error": error,
        "latency_ms": latency_ms,
    }


def get_agent_health(db_path: str | Path | None = None) -> dict:
    import os

    settings = get_settings(db_path)
    cfg = load_config()
    daily_limit = int(cfg.get("agent", {}).get("gemini_daily_limit", 250))
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_ready = bool(api_key and api_key != "your_gemini_api_key_here")

    with db.get_connection(db_path) as conn:
        total = int(conn.execute("SELECT COUNT(*) FROM tickets;").fetchone()[0])
        gem_cnt = int(conn.execute("SELECT COUNT(*) FROM tickets WHERE used_gemini = 1;").fetchone()[0])

    remaining = max(0, daily_limit - gem_cnt)
    return {
        "retriever": settings["retriever"],
        "gemini_enabled": bool(settings["use_gemini"]),
        "gemini_configured": gemini_ready,
        "total_tickets": total,
        "gemini_calls": gem_cnt,
        "gemini_limit": daily_limit,
        "gemini_remaining": remaining,
        "fallback_count": total - gem_cnt,
    }

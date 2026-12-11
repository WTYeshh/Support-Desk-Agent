"""JSON REST API router for the React + Vite frontend."""

import json
from pathlib import Path
from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel
import pandas as pd

from agent.prompt import get_active_prompt
from ticketing import db
from web import services
from web.auth import (
    authenticate_user,
    ensure_admin_and_demo_users,
    get_current_user,
    require_admin,
    require_user,
    signup_client,
)
from web.cinema_catalog import ALL_SEATS, MOVIES, SEAT_COLS, SEAT_ROWS, get_movie

ROOT_DIR = Path(__file__).resolve().parent.parent
router = APIRouter(prefix="/api")


class LoginBody(BaseModel):
    username: str
    password: str


class SignupBody(BaseModel):
    name: str
    email: str
    password: str


class BookingBody(BaseModel):
    movie_id: int
    showtime: str
    seats: list[str]


class HelpTicketBody(BaseModel):
    text: str
    booking_id: int | None = None


class FeedbackBody(BaseModel):
    helpful: bool


class FollowupBody(BaseModel):
    text: str


class AdminGenerateBody(BaseModel):
    manager_label: str | None = None
    manager_note: str | None = None


class AdminReplyBody(BaseModel):
    final_reply: str
    manager_label: str | None = None
    manager_note: str | None = None
    mark_resolved: bool = True


class SettingsBody(BaseModel):
    retriever: str = "tfidf"
    use_gemini: bool = True
    threshold_pct: int = 45
    escalate_other: bool = False


class PromptBody(BaseModel):
    template: str = ""
    note: str = ""
    sample_ticket: str = "Where is my order? It was due 5 days ago."
    action: str = "publish"


class RollbackBody(BaseModel):
    version: int


class PlaygroundBody(BaseModel):
    raw_text: str = ""
    retriever: str | None = None
    use_gemini: bool | None = None
    threshold_pct: int | None = None


def _get_taken_seats(movie: dict, showtime: str) -> list[str]:
    taken = set(movie.get("taken_seats", {}).get(showtime, []))
    with db.get_connection() as conn:
        rows = conn.execute(
            "SELECT seats_json FROM bookings WHERE movie_id = ? AND showtime = ? AND status = 'Confirmed';",
            (movie["id"], showtime),
        ).fetchall()
    for r in rows:
        try:
            taken.update(json.loads(r["seats_json"]))
        except Exception:
            pass
    return sorted(taken)


# --- Auth ---
@router.get("/auth/me")
def api_me(request: Request):
    user = get_current_user(request)
    return {"user": user}


@router.post("/auth/login")
def api_user_login(request: Request, body: LoginBody):
    ensure_admin_and_demo_users()
    user = authenticate_user(body.username, body.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    request.session["user_id"] = user["id"]
    request.session["role"] = user["role"]
    return {"user": user}


@router.post("/auth/admin-login")
def api_admin_login(request: Request, body: LoginBody):
    ensure_admin_and_demo_users()
    user = authenticate_user(body.username, body.password)
    if not user or user["role"] != "admin":
        raise HTTPException(status_code=401, detail="Invalid admin credentials.")
    request.session["user_id"] = user["id"]
    request.session["role"] = user["role"]
    return {"user": user}


@router.post("/auth/signup")
def api_signup(request: Request, body: SignupBody):
    try:
        user = signup_client(email=body.email, name=body.name, password=body.password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    request.session["user_id"] = user["id"]
    request.session["role"] = user["role"]
    return {"user": user}


@router.post("/auth/logout")
def api_logout(request: Request):
    request.session.clear()
    return {"status": "ok"}


# --- Client Portal ---
@router.get("/movies")
def api_movies(request: Request):
    require_user(request)
    return {"movies": MOVIES, "seat_rows": SEAT_ROWS, "seat_cols": SEAT_COLS}


@router.get("/movies/{movie_id}/seats")
def api_movie_seats(request: Request, movie_id: int, showtime: str = Query(...)):
    require_user(request)
    movie = get_movie(movie_id)
    if not movie:
        raise HTTPException(status_code=404, detail="Movie not found")
    st_val = showtime if showtime in movie["showtimes"] else movie["showtimes"][0]
    return {"taken_seats": _get_taken_seats(movie, st_val), "showtime": st_val}


@router.get("/bookings")
def api_bookings(request: Request):
    user = require_user(request)
    with db.get_connection() as conn:
        rows = conn.execute("SELECT * FROM bookings WHERE user_id = ? ORDER BY id DESC;", (user["id"],)).fetchall()
    out = []
    for r in rows:
        item = dict(r)
        item["seats"] = json.loads(item["seats_json"])
        out.append(item)
    return {"bookings": out}


@router.post("/bookings")
def api_create_booking(request: Request, body: BookingBody):
    user = require_user(request)
    movie = get_movie(body.movie_id)
    if not movie:
        raise HTTPException(status_code=404, detail="Movie not found")
    if body.showtime not in movie["showtimes"]:
        raise HTTPException(status_code=400, detail="Invalid showtime.")
    selected = list(dict.fromkeys(s.strip().upper() for s in body.seats if s.strip()))
    taken = set(_get_taken_seats(movie, body.showtime))
    if not selected or len(selected) > 8 or any(s not in ALL_SEATS for s in selected) or any(s in taken for s in selected):
        raise HTTPException(status_code=400, detail="Please select 1 to 8 available seats.")

    total = round(float(movie["price"]) * len(selected), 2)
    now = db.utc_now()
    with db.get_connection() as conn:
        max_id = conn.execute("SELECT COALESCE(MAX(id), 0) FROM bookings;").fetchone()[0]
        code = f"RD-{1001 + int(max_id)}"
        cur = conn.execute(
            """
            INSERT INTO bookings (
                booking_code, user_id, movie_id, movie_title, showtime,
                seats_json, seat_count, total_amount, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Confirmed', ?);
            """,
            (code, user["id"], movie["id"], movie["title"], body.showtime, json.dumps(selected), len(selected), total, now),
        )
        conn.commit()
        bid = int(cur.lastrowid)
        row = conn.execute("SELECT * FROM bookings WHERE id = ?;", (bid,)).fetchone()
    booking = dict(row)
    booking["seats"] = selected
    return {"booking": booking}


@router.get("/bookings/{booking_id}")
def api_booking_detail(request: Request, booking_id: int):
    user = require_user(request)
    with db.get_connection() as conn:
        row = conn.execute("SELECT * FROM bookings WHERE id = ? AND user_id = ?;", (booking_id, user["id"])).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Booking not found")
    b = dict(row)
    b["seats"] = json.loads(b["seats_json"])
    return {"booking": b}


@router.get("/help/tickets")
def api_client_tickets(request: Request):
    user = require_user(request)
    return {
        "tickets": services.list_web_tickets(user_id=user["id"], sort="newest"),
        "intent_display": services.get_intent_display_map(),
    }


@router.post("/help/tickets")
def api_create_client_ticket(request: Request, body: HelpTicketBody):
    user = require_user(request)
    if body.booking_id is not None:
        with db.get_connection() as conn:
            owned = conn.execute("SELECT id FROM bookings WHERE id = ? AND user_id = ?;", (body.booking_id, user["id"])).fetchone()
        if not owned:
            raise HTTPException(status_code=404, detail="Booking not found")
    try:
        ticket = services.create_client_ticket(user=user, raw_text=body.text, booking_id=body.booking_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ticket": ticket, "messages": services.list_messages(ticket["id"])}


@router.get("/help/tickets/{ticket_id}")
def api_client_ticket_detail(request: Request, ticket_id: int):
    user = require_user(request)
    ticket = services.get_web_ticket(ticket_id, user_id=user["id"])
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return {
        "ticket": ticket,
        "messages": services.list_messages(ticket_id),
        "intent_display": services.get_intent_display_map(),
    }


@router.post("/help/tickets/{ticket_id}/feedback")
def api_client_feedback(request: Request, ticket_id: int, body: FeedbackBody):
    user = require_user(request)
    ticket = services.get_web_ticket(ticket_id, user_id=user["id"])
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    updated = services.client_feedback(ticket_id, user=user, helpful=body.helpful)
    return {"ticket": updated, "messages": services.list_messages(ticket_id)}


@router.post("/help/tickets/{ticket_id}/followup")
def api_client_followup(request: Request, ticket_id: int, body: FollowupBody):
    user = require_user(request)
    ticket = services.get_web_ticket(ticket_id, user_id=user["id"])
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    try:
        updated = services.post_client_followup(ticket_id, user=user, raw_text=body.text)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ticket": updated, "messages": services.list_messages(ticket_id)}


@router.get("/notifications")
def api_notifications(request: Request):
    user = require_user(request)
    return {
        "unread": services.unread_notification_count(user["id"]),
        "notifications": services.list_notifications(user["id"]),
    }


@router.post("/notifications/read")
def api_notifications_read(request: Request):
    user = require_user(request)
    services.mark_notifications_read(user["id"])
    return {"unread": 0}


# --- Admin Console (Admin Only) ---
@router.get("/admin/dashboard")
def api_admin_dashboard(request: Request):
    require_admin(request)
    cfg = services.load_config()
    tickets = services.list_web_tickets(sort="newest")
    settings = services.get_settings()
    health = services.get_agent_health()
    total = len(tickets)
    auto_cnt = sum(1 for t in tickets if t["status"] == "Auto-replied")
    esc_cnt = sum(1 for t in tickets if t["status"] == "Escalated")
    res_cnt = sum(1 for t in tickets if t["status"] == "Resolved")
    avg_conf = (sum(float(t["confidence"]) for t in tickets) / total * 100) if total else 0.0
    corrections = sum(1 for t in tickets if t.get("manager_label") and t["manager_label"] != t["intent"])
    intent_counts = {}
    for t in tickets:
        k = t.get("intent") or "other"
        intent_counts[k] = intent_counts.get(k, 0) + 1

    results_path = ROOT_DIR / cfg["paths"].get("results_json", "evaluation/results.json")
    eval_results = json.loads(results_path.read_text(encoding="utf-8")) if results_path.exists() else None

    conf_path = ROOT_DIR / cfg["paths"].get("confidences_csv", "evaluation/confidences.csv")
    test_confidences = []
    if conf_path.exists():
        conf_df = pd.read_csv(conf_path)
        test_confidences = [
            round(float(v) * 100, 1)
            for v in conf_df.loc[conf_df["source"] == "test", "confidence"].dropna().tolist()
        ]

    return {
        "kpis": {
            "total": total,
            "auto_count": auto_cnt,
            "esc_count": esc_cnt,
            "resolved_count": res_cnt,
            "auto_pct": round((auto_cnt / total * 100) if total else 0.0, 1),
            "esc_pct": round((esc_cnt / total * 100) if total else 0.0, 1),
            "resolved_pct": round((res_cnt / total * 100) if total else 0.0, 1),
            "avg_conf": round(avg_conf, 1),
            "open_escalations": esc_cnt,
            "corrections": corrections,
        },
        "health": health,
        "threshold": float(settings["threshold"]),
        "db_confidences": [round(float(t["confidence"]) * 100, 1) for t in tickets],
        "test_confidences": test_confidences,
        "intent_counts": intent_counts,
        "eval_results": eval_results,
    }


@router.get("/admin/inbox")
def api_admin_inbox(
    request: Request,
    status: str = Query("Escalated"),
    intent: str = Query("All"),
    sort: str = Query("confidence_asc"),
):
    require_admin(request)
    cfg = services.load_config()
    tickets = services.list_web_tickets(status=status, intent=intent, sort=sort)
    return {
        "tickets": tickets,
        "escalated_count": len(services.list_web_tickets(status="Escalated")),
        "intents": cfg["intents"],
        "intent_display": services.get_intent_display_map(),
    }


@router.get("/admin/tickets/{ticket_id}")
def api_admin_ticket(request: Request, ticket_id: int):
    require_admin(request)
    ticket = services.get_web_ticket(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    cfg = services.load_config()
    settings = services.get_settings()
    faq_path = ROOT_DIR / cfg["paths"]["faq_csv"]
    faq_map = {}
    if faq_path.exists():
        faq_df = pd.read_csv(faq_path)
        faq_map = {int(r["faq_id"]): r.to_dict() for _, r in faq_df.iterrows()}
    try:
        faq_ids = json.loads(ticket["top_faq_ids"]) if ticket.get("top_faq_ids") else []
    except json.JSONDecodeError:
        faq_ids = []
    faqs = [faq_map[int(fid)] for fid in faq_ids if int(fid) in faq_map]
    return {
        "ticket": ticket,
        "messages": services.list_messages(ticket_id),
        "faqs": faqs,
        "intents": cfg["intents"],
        "intent_display": services.get_intent_display_map(),
        "threshold": float(settings["threshold"]),
    }


@router.post("/admin/tickets/{ticket_id}/generate-reply")
def api_admin_generate_reply(request: Request, ticket_id: int, body: AdminGenerateBody):
    admin = require_admin(request)
    try:
        return services.generate_admin_reply(
            ticket_id=ticket_id,
            admin_email=admin["email"],
            manager_label=body.manager_label,
            manager_note=body.manager_note,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/admin/tickets/{ticket_id}/reply")
def api_admin_reply(request: Request, ticket_id: int, body: AdminReplyBody):
    admin = require_admin(request)
    try:
        updated = services.admin_resolve_ticket(
            ticket_id=ticket_id,
            admin_email=admin["email"],
            final_reply=body.final_reply,
            manager_label=body.manager_label,
            manager_note=body.manager_note,
            mark_resolved=body.mark_resolved,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ticket": updated, "messages": services.list_messages(ticket_id)}


@router.get("/admin/studio")
def api_admin_studio(request: Request):
    require_admin(request)
    cfg = services.load_config()
    settings = services.get_settings()
    _, active_tmpl = get_active_prompt()
    results_path = ROOT_DIR / cfg["paths"].get("results_json", "evaluation/results.json")
    eval_results = json.loads(results_path.read_text(encoding="utf-8")) if results_path.exists() else None
    mis_path = ROOT_DIR / cfg["paths"]["misclassified_csv"]
    misclassified = pd.read_csv(mis_path).fillna("").to_dict(orient="records") if mis_path.exists() else []
    return {
        "settings": settings,
        "active_template": active_tmpl,
        "prompt_versions": services.list_prompt_versions(),
        "presets": cfg.get("ticketing", {}).get("demo_presets", {}),
        "eval_results": eval_results,
        "misclassified": misclassified,
    }


@router.post("/admin/studio/settings")
def api_admin_save_settings(request: Request, body: SettingsBody):
    admin = require_admin(request)
    updated = services.update_settings(
        retriever=body.retriever,
        use_gemini=body.use_gemini,
        threshold=float(body.threshold_pct) / 100.0,
        escalate_other=body.escalate_other,
        updated_by=admin["email"],
    )
    return {"settings": updated}


@router.post("/admin/studio/prompt")
def api_admin_prompt(request: Request, body: PromptBody):
    admin = require_admin(request)
    if body.action == "reset":
        res = services.reset_prompt_default(admin["email"])
        return {"status": "reset", "version": res["version"], "prompt_versions": services.list_prompt_versions()}

    ok, missing, warning = services.validate_prompt_template(body.template)
    if not ok:
        raise HTTPException(status_code=400, detail=f"Prompt missing placeholders: {', '.join(missing)}")

    if body.action == "test":
        trace = services.run_playground_trace(body.sample_ticket, template_override=body.template)
        return {"status": "tested", "warning": warning, "test_result": trace}

    pub = services.publish_prompt_version(body.template, note=body.note, created_by=admin["email"])
    return {"status": "published", "version": pub["version"], "warning": warning, "prompt_versions": services.list_prompt_versions()}


@router.post("/admin/studio/prompt/rollback")
def api_admin_prompt_rollback(request: Request, body: RollbackBody):
    admin = require_admin(request)
    try:
        services.rollback_prompt_version(body.version, actor=admin["email"])
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"status": "rolled_back", "prompt_versions": services.list_prompt_versions()}


@router.post("/admin/studio/playground")
def api_admin_playground(request: Request, body: PlaygroundBody):
    require_admin(request)
    th = (body.threshold_pct / 100.0) if body.threshold_pct is not None else None
    return {
        "trace": services.run_playground_trace(
            body.raw_text,
            retriever_override=body.retriever,
            use_gemini_override=body.use_gemini,
            threshold_override=th,
        )
    }


@router.get("/admin/audit")
def api_admin_audit(request: Request):
    require_admin(request)
    return {"logs": services.list_audit_log()}

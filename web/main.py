"""ReelDesk FastAPI application entrypoint."""

from contextlib import asynccontextmanager
import json
from pathlib import Path
import sys
from fastapi import FastAPI, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import pandas as pd
from starlette.middleware.sessions import SessionMiddleware

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from agent.prompt import get_active_prompt
from ticketing import db
from ticketing.migrations import run_migrations
from ticketing.seed import ensure_seeded
from web import api_routes, services
from web.auth import (
    DEMO_CLIENT_EMAIL,
    authenticate_user,
    ensure_admin_and_demo_users,
    get_current_user,
    get_user_by_email,
    require_admin,
    require_user,
    signup_client,
)
from web.cinema_catalog import ALL_SEATS, MOVIES, SEAT_COLS, SEAT_ROWS, get_movie
from web.security import (
    get_or_create_csrf_token,
    get_secret_key,
    is_demo_mode,
    is_production,
    validate_startup_security,
    verify_csrf,
)


def init_app_state() -> None:
    validate_startup_security()
    run_migrations()
    ensure_seeded(use_llm=False)
    ensure_admin_and_demo_users()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_app_state()
    yield


app = FastAPI(title="ReelDesk — Cinema Ticketing & AI Support", lifespan=lifespan)
app.include_router(api_routes.router)

app.add_middleware(
    SessionMiddleware,
    secret_key=get_secret_key(),
    session_cookie="reeldesk_session",
    same_site="lax",
    https_only=is_production(),
)

WEB_DIR = Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=str(WEB_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(WEB_DIR / "templates"))


def _base_ctx(request: Request, **extra) -> dict:
    user = get_current_user(request)
    csrf_token = get_or_create_csrf_token(request)
    escalated_count = 0
    if user and user.get("role") == "admin":
        escalated_count = len(services.list_web_tickets(status="Escalated"))
    return {
        "request": request,
        "user": user,
        "csrf_token": csrf_token,
        "demo_mode": is_demo_mode(),
        "escalated_count": escalated_count,
        "intent_display": services.get_intent_display_map(),
        **extra,
    }


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def landing_page(request: Request):
    return templates.TemplateResponse(request, "landing.html", _base_ctx(request, page="home"))


# ---------------------------------------------------------------------------
# Auth Routes
# ---------------------------------------------------------------------------
@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    user = get_current_user(request)
    if user:
        return RedirectResponse("/admin" if user["role"] == "admin" else "/movies", status_code=303)
    return templates.TemplateResponse(request, "login.html", _base_ctx(request, page="login", error=None))


@app.post("/login", response_class=HTMLResponse)
def login_submit(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    csrf_token: str = Form(...),
):
    verify_csrf(request, csrf_token)
    try:
        user = authenticate_user(email, password)
    except HTTPException as exc:
        return templates.TemplateResponse(
            request,
            "login.html",
            _base_ctx(request, page="login", error=exc.detail),
            status_code=exc.status_code,
        )

    if not user:
        return templates.TemplateResponse(
            request,
            "login.html",
            _base_ctx(request, page="login", error="Invalid email or password."),
            status_code=401,
        )

    request.session["user_id"] = user["id"]
    request.session["role"] = user["role"]
    target = "/admin" if user["role"] == "admin" else "/bookings"
    return RedirectResponse(target, status_code=303)


@app.post("/demo-login")
def demo_login(request: Request, csrf_token: str = Form(...)):
    verify_csrf(request, csrf_token)
    if not is_demo_mode():
        raise HTTPException(status_code=403, detail="Demo mode is disabled.")
    ensure_admin_and_demo_users()
    demo_user = get_user_by_email(DEMO_CLIENT_EMAIL)
    if not demo_user:
        raise HTTPException(status_code=500, detail="Demo account unavailable.")
    request.session["user_id"] = demo_user["id"]
    request.session["role"] = demo_user["role"]
    return RedirectResponse("/bookings", status_code=303)


@app.get("/signup", response_class=HTMLResponse)
def signup_page(request: Request):
    user = get_current_user(request)
    if user:
        return RedirectResponse("/bookings", status_code=303)
    return templates.TemplateResponse(request, "signup.html", _base_ctx(request, page="signup", error=None))


@app.post("/signup", response_class=HTMLResponse)
def signup_submit(
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    csrf_token: str = Form(...),
):
    verify_csrf(request, csrf_token)
    try:
        user = signup_client(email=email, name=name, password=password)
    except ValueError as exc:
        return templates.TemplateResponse(
            request,
            "signup.html",
            _base_ctx(request, page="signup", error=str(exc)),
            status_code=400,
        )
    request.session["user_id"] = user["id"]
    request.session["role"] = user["role"]
    return RedirectResponse("/bookings", status_code=303)


@app.post("/logout")
def logout(request: Request, csrf_token: str = Form(...)):
    verify_csrf(request, csrf_token)
    request.session.clear()
    return RedirectResponse("/", status_code=303)


# ---------------------------------------------------------------------------
# Client Booking Routes
# ---------------------------------------------------------------------------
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


@app.get("/movies", response_class=HTMLResponse)
def movies_page(request: Request):
    require_user(request)
    return templates.TemplateResponse(request, "movies.html", _base_ctx(request, page="movies", movies=MOVIES))


@app.get("/movies/{movie_id}/book", response_class=HTMLResponse)
def book_movie_page(request: Request, movie_id: int, showtime: str | None = Query(None)):
    require_user(request)
    movie = get_movie(movie_id)
    if not movie:
        raise HTTPException(status_code=404, detail="Movie not found")
    active_showtime = showtime if showtime in movie["showtimes"] else movie["showtimes"][0]
    taken = _get_taken_seats(movie, active_showtime)
    return templates.TemplateResponse(
        request,
        "book.html",
        _base_ctx(
            request,
            page="movies",
            movie=movie,
            showtime=active_showtime,
            taken_seats=taken,
            seat_rows=SEAT_ROWS,
            seat_cols=SEAT_COLS,
            error=None,
        ),
    )


@app.post("/movies/{movie_id}/book")
def book_movie_submit(
    request: Request,
    movie_id: int,
    showtime: str = Form(...),
    seats: str = Form(""),
    csrf_token: str = Form(...),
):
    verify_csrf(request, csrf_token)
    user = require_user(request)
    movie = get_movie(movie_id)
    if not movie:
        raise HTTPException(status_code=404, detail="Movie not found")
    if showtime not in movie["showtimes"]:
        raise HTTPException(status_code=400, detail="Invalid showtime.")

    selected = list(dict.fromkeys(s.strip().upper() for s in seats.split(",") if s.strip()))
    taken = set(_get_taken_seats(movie, showtime))

    if not selected or len(selected) > 8 or any(s not in ALL_SEATS for s in selected) or any(s in taken for s in selected):
        return templates.TemplateResponse(
            request,
            "book.html",
            _base_ctx(
                request,
                page="movies",
                movie=movie,
                showtime=showtime,
                taken_seats=sorted(taken),
                seat_rows=SEAT_ROWS,
                seat_cols=SEAT_COLS,
                error="Please select 1 to 8 available seats.",
            ),
            status_code=400,
        )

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
            (code, user["id"], movie["id"], movie["title"], showtime, json.dumps(selected), len(selected), total, now),
        )
        conn.commit()
        booking_id = int(cur.lastrowid)

    return RedirectResponse(f"/bookings/{booking_id}", status_code=303)


@app.get("/bookings", response_class=HTMLResponse)
def bookings_page(request: Request):
    user = require_user(request)
    with db.get_connection() as conn:
        rows = conn.execute("SELECT * FROM bookings WHERE user_id = ? ORDER BY id DESC;", (user["id"],)).fetchall()
    bookings = []
    for r in rows:
        item = dict(r)
        item["seats"] = json.loads(item["seats_json"])
        bookings.append(item)
    return templates.TemplateResponse(request, "bookings.html", _base_ctx(request, page="bookings", bookings=bookings))


@app.get("/bookings/{booking_id}", response_class=HTMLResponse)
def booking_stub_page(request: Request, booking_id: int):
    user = require_user(request)
    with db.get_connection() as conn:
        row = conn.execute("SELECT * FROM bookings WHERE id = ? AND user_id = ?;", (booking_id, user["id"])).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Booking not found")
    booking = dict(row)
    seats = json.loads(booking["seats_json"])
    return templates.TemplateResponse(request, "booking_stub.html", _base_ctx(request, page="bookings", booking=booking, seats=seats))


# ---------------------------------------------------------------------------
# Notifications & Help Centre (Client)
# ---------------------------------------------------------------------------
@app.get("/notifications/badge", response_class=PlainTextResponse)
def notifications_badge(request: Request):
    user = get_current_user(request)
    if not user:
        return "0"
    return str(services.unread_notification_count(user["id"]))


@app.get("/notifications/list", response_class=HTMLResponse)
def notifications_list(request: Request):
    user = require_user(request)
    notifs = services.list_notifications(user["id"])
    return templates.TemplateResponse(
        request,
        "partials/notifications.html",
        _base_ctx(request, notifications=notifs),
    )


@app.post("/notifications/read", response_class=PlainTextResponse)
def notifications_mark_read(request: Request, csrf_token: str = Form(...)):
    verify_csrf(request, csrf_token)
    user = require_user(request)
    services.mark_notifications_read(user["id"])
    return "0"


@app.get("/help", response_class=HTMLResponse)
def help_page(request: Request, booking_id: int | None = Query(None)):
    user = require_user(request)
    with db.get_connection() as conn:
        b_rows = conn.execute("SELECT * FROM bookings WHERE user_id = ? ORDER BY id DESC;", (user["id"],)).fetchall()
    bookings = [dict(r) for r in b_rows]
    tickets = services.list_web_tickets(user_id=user["id"], sort="newest")
    return templates.TemplateResponse(
        request,
        "help.html",
        _base_ctx(
            request,
            page="help",
            bookings=bookings,
            tickets=tickets,
            selected_booking_id=booking_id,
            error=None,
        ),
    )


@app.post("/help")
def help_submit(
    request: Request,
    text: str = Form(""),
    booking_id: str = Form(""),
    csrf_token: str = Form(...),
):
    verify_csrf(request, csrf_token)
    user = require_user(request)

    bid = int(booking_id) if booking_id.strip().isdigit() else None
    if bid is not None:
        with db.get_connection() as conn:
            owned = conn.execute("SELECT id FROM bookings WHERE id = ? AND user_id = ?;", (bid, user["id"])).fetchone()
        if not owned:
            raise HTTPException(status_code=404, detail="Booking not found")

    try:
        ticket = services.create_client_ticket(user=user, raw_text=text, booking_id=bid)
    except ValueError as exc:
        with db.get_connection() as conn:
            b_rows = conn.execute("SELECT * FROM bookings WHERE user_id = ? ORDER BY id DESC;", (user["id"],)).fetchall()
        return templates.TemplateResponse(
            request,
            "help.html",
            _base_ctx(
                request,
                page="help",
                bookings=[dict(r) for r in b_rows],
                tickets=services.list_web_tickets(user_id=user["id"], sort="newest"),
                selected_booking_id=bid,
                error=str(exc),
            ),
            status_code=400,
        )

    return RedirectResponse(f"/help/{ticket['id']}", status_code=303)


@app.get("/help/{ticket_id}", response_class=HTMLResponse)
def help_ticket_detail(request: Request, ticket_id: int):
    user = require_user(request)
    ticket = services.get_web_ticket(ticket_id, user_id=user["id"])
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    messages = services.list_messages(ticket_id)
    return templates.TemplateResponse(
        request,
        "help_thread.html",
        _base_ctx(request, page="help", ticket=ticket, messages=messages),
    )


@app.get("/help/{ticket_id}/thread", response_class=HTMLResponse)
def help_ticket_thread_partial(request: Request, ticket_id: int):
    user = require_user(request)
    ticket = services.get_web_ticket(ticket_id, user_id=user["id"])
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    messages = services.list_messages(ticket_id)
    return templates.TemplateResponse(
        request,
        "partials/ticket_thread.html",
        _base_ctx(request, ticket=ticket, messages=messages),
    )


@app.post("/help/{ticket_id}/feedback")
def help_ticket_feedback(
    request: Request,
    ticket_id: int,
    helpful: str = Form(...),
    csrf_token: str = Form(...),
):
    verify_csrf(request, csrf_token)
    user = require_user(request)
    ticket = services.get_web_ticket(ticket_id, user_id=user["id"])
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    services.client_feedback(ticket_id, user=user, helpful=(helpful == "true"))
    return RedirectResponse(f"/help/{ticket_id}", status_code=303)


@app.post("/help/{ticket_id}/followup")
def help_ticket_followup(
    request: Request,
    ticket_id: int,
    text: str = Form(""),
    csrf_token: str = Form(...),
):
    verify_csrf(request, csrf_token)
    user = require_user(request)
    ticket = services.get_web_ticket(ticket_id, user_id=user["id"])
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    services.post_client_followup(ticket_id, user=user, raw_text=text)
    return RedirectResponse(f"/help/{ticket_id}", status_code=303)


# ---------------------------------------------------------------------------
# Admin Console Routes
# ---------------------------------------------------------------------------
@app.get("/admin", response_class=HTMLResponse)
def admin_dashboard(request: Request):
    require_admin(request)
    tickets = services.list_web_tickets(sort="newest")
    settings = services.get_settings()
    health = services.get_agent_health()

    total = len(tickets)
    auto_cnt = sum(1 for t in tickets if t["status"] == "Auto-replied")
    esc_cnt = sum(1 for t in tickets if t["status"] == "Escalated")
    avg_conf = (sum(float(t["confidence"]) for t in tickets) / total * 100) if total else 0.0
    corrections = sum(1 for t in tickets if t.get("manager_label") and t["manager_label"] != t["intent"])

    kpis = {
        "total": total,
        "auto_pct": (auto_cnt / total * 100) if total else 0.0,
        "esc_pct": (esc_cnt / total * 100) if total else 0.0,
        "avg_conf": avg_conf,
        "open_escalations": esc_cnt,
        "corrections": corrections,
    }
    db_confidences = [round(float(t["confidence"]) * 100, 2) for t in tickets]
    intent_counts = {}
    for t in tickets:
        k = t.get("intent") or "other"
        intent_counts[k] = intent_counts.get(k, 0) + 1

    return templates.TemplateResponse(
        request,
        "admin_dashboard.html",
        _base_ctx(
            request,
            page="admin_dash",
            kpis=kpis,
            health=health,
            threshold=float(settings["threshold"]),
            db_confidences=db_confidences,
            intent_counts=intent_counts,
        ),
    )


@app.get("/admin/inbox/badge", response_class=PlainTextResponse)
def admin_inbox_badge(request: Request):
    require_admin(request)
    return str(len(services.list_web_tickets(status="Escalated")))


@app.get("/admin/inbox", response_class=HTMLResponse)
def admin_inbox(
    request: Request,
    status: str = Query("Escalated"),
    intent: str = Query("All"),
    sort: str = Query("confidence_asc"),
):
    require_admin(request)
    cfg = services.load_config()
    tickets = services.list_web_tickets(status=status, intent=intent, sort=sort)
    return templates.TemplateResponse(
        request,
        "admin_inbox.html",
        _base_ctx(
            request,
            page="admin_inbox",
            tickets=tickets,
            intents=cfg["intents"],
            status_filter=status,
            intent_filter=intent,
            sort=sort,
        ),
    )


@app.get("/admin/tickets/{ticket_id}", response_class=HTMLResponse)
def admin_ticket_view(request: Request, ticket_id: int, notice: str | None = Query(None)):
    require_admin(request)
    ticket = services.get_web_ticket(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    cfg = services.load_config()
    settings = services.get_settings()
    messages = services.list_messages(ticket_id)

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

    draft_for_editor = ticket.get("draft_reply") or ""
    return templates.TemplateResponse(
        request,
        "admin_ticket.html",
        _base_ctx(
            request,
            page="admin_inbox",
            ticket=ticket,
            messages=messages,
            faqs=faqs,
            draft_for_editor=draft_for_editor,
            intents=cfg["intents"],
            threshold=float(settings["threshold"]),
            notice=notice,
        ),
    )


@app.post("/admin/tickets/{ticket_id}/reply")
def admin_ticket_reply(
    request: Request,
    ticket_id: int,
    final_reply: str = Form(""),
    manager_label: str = Form(""),
    manager_note: str = Form(""),
    mark_resolved: str = Form("true"),
    csrf_token: str = Form(...),
):
    verify_csrf(request, csrf_token)
    admin = require_admin(request)
    services.admin_resolve_ticket(
        ticket_id=ticket_id,
        admin_email=admin["email"],
        final_reply=final_reply,
        manager_label=manager_label or None,
        manager_note=manager_note or None,
        mark_resolved=(mark_resolved == "true"),
    )
    return RedirectResponse(f"/admin/tickets/{ticket_id}?notice=Reply+saved", status_code=303)


def _studio_context(request: Request, active_tab: str = "controls", **extra) -> dict:
    cfg = services.load_config()
    settings = services.get_settings()
    _, active_tmpl = get_active_prompt()
    prompt_versions = services.list_prompt_versions()

    results_path = ROOT_DIR / cfg["paths"].get("results_json", "evaluation/results.json")
    eval_results = None
    if results_path.exists():
        with open(results_path, "r", encoding="utf-8") as f:
            eval_results = json.load(f)

    mis_path = ROOT_DIR / cfg["paths"]["misclassified_csv"]
    misclassified = []
    if mis_path.exists():
        misclassified = pd.read_csv(mis_path).fillna("").to_dict(orient="records")

    return _base_ctx(
        request,
        page="admin_studio",
        active_tab=active_tab,
        settings=settings,
        draft_template=extra.pop("draft_template", active_tmpl),
        prompt_versions=prompt_versions,
        presets=cfg.get("ticketing", {}).get("demo_presets", {}),
        eval_results=eval_results,
        misclassified=misclassified,
        **extra,
    )


@app.get("/admin/studio", response_class=HTMLResponse)
def admin_studio_page(request: Request, tab: str = Query("controls"), notice: str | None = Query(None)):
    require_admin(request)
    return templates.TemplateResponse(
        request,
        "admin_studio.html",
        _studio_context(request, active_tab=tab, notice=notice, error=None),
    )


@app.post("/admin/studio/settings")
def admin_studio_save_settings(
    request: Request,
    retriever: str = Form("tfidf"),
    use_gemini: str | None = Form(None),
    threshold_pct: int = Form(45),
    escalate_other: str | None = Form(None),
    csrf_token: str = Form(...),
):
    verify_csrf(request, csrf_token)
    admin = require_admin(request)
    services.update_settings(
        retriever=retriever,
        use_gemini=(use_gemini == "true"),
        threshold=float(threshold_pct) / 100.0,
        escalate_other=(escalate_other == "true"),
        updated_by=admin["email"],
    )
    return RedirectResponse("/admin/studio?tab=controls&notice=Global+settings+saved", status_code=303)


@app.post("/admin/studio/prompt", response_class=HTMLResponse)
def admin_studio_prompt(
    request: Request,
    template: str = Form(""),
    note: str = Form(""),
    sample_ticket: str = Form("Where is my order? It was due 5 days ago."),
    action: str = Form("publish"),
    csrf_token: str = Form(...),
):
    verify_csrf(request, csrf_token)
    admin = require_admin(request)

    if action == "reset":
        services.reset_prompt_default(admin["email"])
        return RedirectResponse("/admin/studio?tab=prompts&notice=Reset+to+default+prompt", status_code=303)

    ok, missing, warning = services.validate_prompt_template(template)
    if not ok:
        return templates.TemplateResponse(
            request,
            "admin_studio.html",
            _studio_context(
                request,
                active_tab="prompts",
                draft_template=template,
                sample_ticket=sample_ticket,
                error=f"Prompt is missing required placeholders: {', '.join(missing)}",
            ),
            status_code=400,
        )

    if action == "test":
        test_res = services.run_playground_trace(sample_ticket, template_override=template)
        return templates.TemplateResponse(
            request,
            "admin_studio.html",
            _studio_context(
                request,
                active_tab="prompts",
                draft_template=template,
                sample_ticket=sample_ticket,
                prompt_warning=warning,
                prompt_test_result=test_res,
                notice="Tested draft prompt (not published yet).",
            ),
        )

    services.publish_prompt_version(template, note=note, created_by=admin["email"])
    return RedirectResponse("/admin/studio?tab=prompts&notice=Published+new+prompt+version", status_code=303)


@app.post("/admin/studio/prompt/rollback")
def admin_studio_prompt_rollback(
    request: Request,
    version: int = Form(...),
    csrf_token: str = Form(...),
):
    verify_csrf(request, csrf_token)
    admin = require_admin(request)
    services.rollback_prompt_version(version, actor=admin["email"])
    return RedirectResponse(f"/admin/studio?tab=prompts&notice=Rolled+back+to+v{version}", status_code=303)


@app.post("/admin/studio/playground", response_class=HTMLResponse)
def admin_studio_playground(
    request: Request,
    raw_text: str = Form(""),
    csrf_token: str = Form(...),
):
    verify_csrf(request, csrf_token)
    require_admin(request)
    trace = services.run_playground_trace(raw_text)
    return templates.TemplateResponse(
        request,
        "admin_studio.html",
        _studio_context(
            request,
            active_tab="playground",
            playground_input=raw_text,
            playground_trace=trace,
        ),
    )


@app.get("/admin/audit", response_class=HTMLResponse)
def admin_audit_page(request: Request):
    require_admin(request)
    logs = services.list_audit_log()
    return templates.TemplateResponse(
        request,
        "admin_audit.html",
        _base_ctx(request, page="admin_audit", logs=logs),
    )

"""ReelDesk FastAPI application entrypoint (Phase 1: Foundation, Auth, Security, Layouts)."""

from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
import sys
from fastapi import FastAPI, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ticketing import db
from ticketing.migrations import run_migrations
from ticketing.seed import ensure_seeded
from web.cinema_catalog import ALL_SEATS, MOVIES, SEAT_COLS, SEAT_ROWS, get_movie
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
    return {
        "request": request,
        "user": user,
        "csrf_token": csrf_token,
        "demo_mode": is_demo_mode(),
        **extra,
    }


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def landing_page(request: Request):
    return templates.TemplateResponse(request, "landing.html", _base_ctx(request, page="home"))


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
    return templates.TemplateResponse(
        request,
        "movies.html",
        _base_ctx(request, page="movies", movies=MOVIES),
    )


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

    selected = [s.strip().upper() for s in seats.split(",") if s.strip()]
    selected = list(dict.fromkeys(selected))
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
        rows = conn.execute(
            "SELECT * FROM bookings WHERE user_id = ? ORDER BY id DESC;",
            (user["id"],),
        ).fetchall()
    bookings = []
    for r in rows:
        item = dict(r)
        item["seats"] = json.loads(item["seats_json"])
        bookings.append(item)
    return templates.TemplateResponse(
        request,
        "bookings.html",
        _base_ctx(request, page="bookings", bookings=bookings),
    )


@app.get("/bookings/{booking_id}", response_class=HTMLResponse)
def booking_stub_page(request: Request, booking_id: int):
    user = require_user(request)
    with db.get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM bookings WHERE id = ? AND user_id = ?;",
            (booking_id, user["id"]),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Booking not found")
    booking = dict(row)
    seats = json.loads(booking["seats_json"])
    return templates.TemplateResponse(
        request,
        "booking_stub.html",
        _base_ctx(request, page="bookings", booking=booking, seats=seats),
    )


@app.get("/help", response_class=HTMLResponse)
def help_placeholder(request: Request):
    require_user(request)
    return templates.TemplateResponse(
        request,
        "placeholder.html",
        _base_ctx(request, page="help", title="Help Centre", note="Coming in Phase 3."),
    )


@app.get("/admin", response_class=HTMLResponse)
def admin_placeholder(request: Request):
    require_admin(request)
    return templates.TemplateResponse(
        request,
        "placeholder.html",
        _base_ctx(request, page="admin", title="Admin Console", note="Coming in Phase 4-6."),
    )

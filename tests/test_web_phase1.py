"""Pytest suite for Phase 1: migrations, auth, role guards, CSRF, lockout, security."""

from pathlib import Path
import re
import sys
import pytest
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ticketing import db
from ticketing.migrations import run_migrations
from web.auth import ensure_admin_and_demo_users
from web.main import app
from web.security import validate_startup_security


def _extract_csrf(html_text: str) -> str:
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html_text)
    assert match, "CSRF token not found in HTML form"
    return match.group(1)


def test_migrations_idempotent_and_wal(tmp_path):
    db_file = tmp_path / "phase1_mig.db"
    run_migrations(db_file)
    run_migrations(db_file)  # Second run must be a no-op

    with db.get_connection(db_file) as conn:
        mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        assert str(mode).lower() == "wal"

        t_cols = {r["name"] for r in conn.execute("PRAGMA table_info(tickets);").fetchall()}
        assert "user_id" in t_cols

        settings_count = conn.execute("SELECT COUNT(*) FROM settings;").fetchone()[0]
        prompt_count = conn.execute("SELECT COUNT(*) FROM prompt_versions;").fetchone()[0]
        assert settings_count == 1
        assert prompt_count == 1


def test_production_refuses_default_or_empty_admin_password(monkeypatch):
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("SECRET_KEY", "a-very-long-strong-random-secret-key-1234")
    monkeypatch.setenv("ADMIN_PASSWORD", "admin123")
    with pytest.raises(RuntimeError):
        validate_startup_security()

    monkeypatch.setenv("ADMIN_PASSWORD", "")
    with pytest.raises(RuntimeError):
        validate_startup_security()


def test_signup_login_csrf_lockout_and_role_guards(tmp_path, monkeypatch):
    db_file = tmp_path / "web_auth.db"
    monkeypatch.setenv("DB_PATH", str(db_file))
    monkeypatch.setenv("ENV", "development")
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setenv("ADMIN_EMAIL", "boss@reeldesk.local")
    monkeypatch.setenv("ADMIN_PASSWORD", "SuperSecureAdmin!99")

    run_migrations(db_file)
    ensure_admin_and_demo_users(db_file)

    client = TestClient(app)

    # Health check
    assert client.get("/healthz").json() == {"status": "ok"}

    # CSRF rejection on POST /signup
    bad_signup = client.post(
        "/signup",
        data={"name": "Alice", "email": "alice@example.com", "password": "Password123!", "csrf_token": "wrong"},
    )
    assert bad_signup.status_code == 403

    # Valid signup (min password length enforced)
    signup_page = client.get("/signup")
    csrf = _extract_csrf(signup_page.text)
    short_pw = client.post(
        "/signup",
        data={"name": "Alice", "email": "alice@example.com", "password": "short", "csrf_token": csrf},
    )
    assert short_pw.status_code == 400

    ok_signup = client.post(
        "/signup",
        data={"name": "Alice", "email": "alice@example.com", "password": "Password123!", "csrf_token": csrf},
        follow_redirects=False,
    )
    assert ok_signup.status_code == 303

    # Client cannot access /admin -> 403
    assert client.get("/admin").status_code == 403
    assert client.get("/bookings").status_code == 200

    # Logout with valid CSRF
    home_html = client.get("/").text
    csrf_out = _extract_csrf(home_html)
    client.post("/logout", data={"csrf_token": csrf_out}, follow_redirects=False)

    # Unauthenticated /admin -> 401
    assert client.get("/admin").status_code == 401

    # Login throttling: 5 failed attempts -> 429 lockout
    login_html = client.get("/login").text
    csrf_in = _extract_csrf(login_html)
    for _ in range(5):
        r = client.post(
            "/login",
            data={"email": "alice@example.com", "password": "WrongPassword!", "csrf_token": csrf_in},
        )
        assert r.status_code == 401

    locked = client.post(
        "/login",
        data={"email": "alice@example.com", "password": "Password123!", "csrf_token": csrf_in},
    )
    assert locked.status_code == 429

    # Admin login succeeds and can access /admin
    admin_ok = client.post(
        "/login",
        data={"email": "boss@reeldesk.local", "password": "SuperSecureAdmin!99", "csrf_token": csrf_in},
        follow_redirects=False,
    )
    assert admin_ok.status_code == 303
    assert client.get("/admin").status_code == 200

"""Pytest suite for Phase 2: movies, seat picker, mock checkout, and booking ownership."""

from pathlib import Path
import re
import sys
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ticketing.migrations import run_migrations
from web.auth import ensure_admin_and_demo_users
from web.main import app


def _extract_csrf(html_text: str) -> str:
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html_text)
    assert match
    return match.group(1)


def _signup_and_login(client: TestClient, name: str, email: str):
    page = client.get("/signup")
    csrf = _extract_csrf(page.text)
    res = client.post(
        "/signup",
        data={"name": name, "email": email, "password": "Password123!", "csrf_token": csrf},
        follow_redirects=False,
    )
    assert res.status_code == 303


def test_booking_flow_and_ownership(tmp_path, monkeypatch):
    db_file = tmp_path / "phase2_booking.db"
    monkeypatch.setenv("DB_PATH", str(db_file))
    monkeypatch.setenv("ENV", "development")
    run_migrations(db_file)
    ensure_admin_and_demo_users(db_file)

    alice = TestClient(app)
    _signup_and_login(alice, "Alice", "alice2@example.com")

    # Browse movies
    movies_res = alice.get("/movies")
    assert movies_res.status_code == 200
    assert "Nebula Drift" in movies_res.text

    # Open seat picker
    book_page = alice.get("/movies/1/book?showtime=17:30")
    assert book_page.status_code == 200
    csrf = _extract_csrf(book_page.text)

    # Empty seats rejected
    bad_book = alice.post(
        "/movies/1/book",
        data={"showtime": "17:30", "seats": "", "csrf_token": csrf},
    )
    assert bad_book.status_code == 400

    # Valid booking for A2, A3
    ok_book = alice.post(
        "/movies/1/book",
        data={"showtime": "17:30", "seats": "A2,A3", "csrf_token": csrf},
        follow_redirects=False,
    )
    assert ok_book.status_code == 303
    stub_url = ok_book.headers["location"]
    assert stub_url.startswith("/bookings/")

    stub_res = alice.get(stub_url)
    assert stub_res.status_code == 200
    assert "Nebula Drift" in stub_res.text
    assert "A2, A3" in stub_res.text

    # Appears in My Bookings
    list_res = alice.get("/bookings")
    assert list_res.status_code == 200
    assert "Nebula Drift" in list_res.text

    # Bob cannot view Alice's booking -> 404
    bob = TestClient(app)
    _signup_and_login(bob, "Bob", "bob2@example.com")
    forbidden_stub = bob.get(stub_url)
    assert forbidden_stub.status_code == 404

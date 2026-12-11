"""Comprehensive pytest suite for Help Centre, Admin Inbox, Agent Studio, Prompt Versioning & Cache Key."""

from pathlib import Path
import re
import sys
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from agent.gemini_client import GeminiClient
from ticketing.migrations import run_migrations
from web.auth import ensure_admin_and_demo_users
from web.main import app


def _extract_csrf(html_text: str) -> str:
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html_text)
    assert match
    return match.group(1)


def _signup_client(client: TestClient, name: str, email: str):
    page = client.get("/signup")
    csrf = _extract_csrf(page.text)
    res = client.post(
        "/signup",
        data={"name": name, "email": email, "password": "Password123!", "csrf_token": csrf},
        follow_redirects=False,
    )
    assert res.status_code == 303


def _login(client: TestClient, email: str, password: str):
    page = client.get("/login")
    csrf = _extract_csrf(page.text)
    res = client.post(
        "/login",
        data={"email": email, "password": password, "csrf_token": csrf},
        follow_redirects=False,
    )
    assert res.status_code == 303


def test_cache_key_changes_with_prompt_version():
    k1 = GeminiClient._hash_prompt("Hello {ticket}", prompt_version=1)
    k2 = GeminiClient._hash_prompt("Hello {ticket}", prompt_version=2)
    assert k1 != k2


def test_help_centre_escalation_admin_inbox_reply_and_ownership(tmp_path, monkeypatch):
    db_file = tmp_path / "full_flow.db"
    monkeypatch.setenv("DB_PATH", str(db_file))
    monkeypatch.setenv("ENV", "development")
    monkeypatch.setenv("ADMIN_EMAIL", "admin@reeldesk.local")
    monkeypatch.setenv("ADMIN_PASSWORD", "StrongAdminPass!2026")
    # Disable Gemini API calls during deterministic test
    monkeypatch.setenv("GEMINI_API_KEY", "")

    run_migrations(db_file)
    ensure_admin_and_demo_users(db_file)

    alice = TestClient(app)
    _signup_client(alice, "Alice", "alice_help@example.com")

    # Raise a low-confidence / out-of-scope ticket that escalates ("my booking was frozen")
    help_page = alice.get("/help")
    assert help_page.status_code == 200
    csrf = _extract_csrf(help_page.text)

    res = alice.post(
        "/help",
        data={
            "text": "my booking was frozen email me at alice@example.com",
            "booking_id": "",
            "csrf_token": csrf,
        },
        follow_redirects=False,
    )
    assert res.status_code == 303
    ticket_url = res.headers["location"]
    assert ticket_url.startswith("/help/")
    ticket_id = int(ticket_url.split("/")[-1])

    # Alice sees masked text and Support Agent (AI) reply
    detail = alice.get(ticket_url)
    assert detail.status_code == 200
    assert "[EMAIL]" in detail.text
    assert "alice@example.com" not in detail.text
    assert "Support Agent (AI)" in detail.text

    # Alice clicks "Not helpful" -> ticket escalates to "Forwarded to a human agent"
    detail_csrf = _extract_csrf(detail.text)
    fb_res = alice.post(
        f"{ticket_url}/feedback",
        data={"helpful": "false", "csrf_token": detail_csrf},
        follow_redirects=False,
    )
    assert fb_res.status_code == 303
    assert "Forwarded to a human agent" in alice.get(ticket_url).text

    # Bob cannot view Alice's ticket -> 404
    bob = TestClient(app)
    _signup_client(bob, "Bob", "bob_help@example.com")
    assert bob.get(ticket_url).status_code == 404
    assert bob.get(f"{ticket_url}/thread").status_code == 404

    # Admin sees escalated ticket in inbox and replies
    admin = TestClient(app)
    _login(admin, "admin@reeldesk.local", "StrongAdminPass!2026")

    inbox = admin.get("/admin/inbox?status=Escalated")
    assert inbox.status_code == 200
    assert f"#{ticket_id}" in inbox.text

    t_view = admin.get(f"/admin/tickets/{ticket_id}")
    assert t_view.status_code == 200
    admin_csrf = _extract_csrf(t_view.text)

    reply_res = admin.post(
        f"/admin/tickets/{ticket_id}/reply",
        data={
            "final_reply": "We have unfrozen your booking and re-sent your tickets.",
            "manager_label": "delivery_status",
            "manager_note": "Verified in system.",
            "mark_resolved": "true",
            "csrf_token": admin_csrf,
        },
        follow_redirects=False,
    )
    assert reply_res.status_code == 303

    # Admin reply appears in Alice's thread as "Human agent"
    thread_html = alice.get(f"{ticket_url}/thread").text
    assert "Human agent" in thread_html
    assert "We have unfrozen your booking and re-sent your tickets." in thread_html


def test_agent_studio_prompt_validation_and_settings(tmp_path, monkeypatch):
    db_file = tmp_path / "studio_test.db"
    monkeypatch.setenv("DB_PATH", str(db_file))
    monkeypatch.setenv("ENV", "development")
    monkeypatch.setenv("ADMIN_EMAIL", "admin@reeldesk.local")
    monkeypatch.setenv("ADMIN_PASSWORD", "StrongAdminPass!2026")
    monkeypatch.setenv("GEMINI_API_KEY", "")

    run_migrations(db_file)
    ensure_admin_and_demo_users(db_file)

    admin = TestClient(app)
    _login(admin, "admin@reeldesk.local", "StrongAdminPass!2026")

    studio = admin.get("/admin/studio")
    assert studio.status_code == 200
    csrf = _extract_csrf(studio.text)

    # Missing placeholders rejected with 400
    bad_prompt = admin.post(
        "/admin/studio/prompt",
        data={"template": "Just answer {ticket}", "note": "bad", "action": "publish", "csrf_token": csrf},
    )
    assert bad_prompt.status_code == 400
    assert "missing required placeholders" in bad_prompt.text.lower()

    # Valid prompt publishes v2
    good_prompt = admin.post(
        "/admin/studio/prompt",
        data={
            "template": "Use ONLY FAQ context.\nTicket: {ticket}\nIntent: {intent}\nFAQs: {faqs}",
            "note": "v2 test",
            "action": "publish",
            "csrf_token": csrf,
        },
        follow_redirects=False,
    )
    assert good_prompt.status_code == 303

    # Update global settings and verify audit log
    upd = admin.post(
        "/admin/studio/settings",
        data={"retriever": "tfidf", "use_gemini": "true", "threshold_pct": "55", "csrf_token": csrf},
        follow_redirects=False,
    )
    assert upd.status_code == 303

    audit = admin.get("/admin/audit")
    assert audit.status_code == 200
    assert "publish_prompt" in audit.text
    assert "update_settings" in audit.text

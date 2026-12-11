"""Security helpers: scrypt password hashing, CSRF tokens, login throttling, production checks."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import os
import secrets
from pathlib import Path
from fastapi import HTTPException, Request

from ticketing import db

INSECURE_DEFAULTS = {"", "admin", "admin123", "password", "changeme", "secret", "dev-secret-change-me"}
MAX_LOGIN_FAILURES = 5
LOCKOUT_MINUTES = 5


def is_production() -> bool:
    env = (os.getenv("ENV") or os.getenv("APP_ENV") or "development").strip().lower()
    return env in {"prod", "production"}


def is_demo_mode() -> bool:
    val = os.getenv("DEMO_MODE", "true").strip().lower()
    return val in {"1", "true", "yes", "on"}


def get_secret_key() -> str:
    key = os.getenv("SECRET_KEY", "").strip()
    if is_production() and (not key or key in INSECURE_DEFAULTS or len(key) < 16):
        raise RuntimeError("SECRET_KEY must be set to a strong random value (>=16 chars) in production.")
    return key or "dev-reeldesk-local-secret-key-change-me"


def validate_startup_security() -> None:
    """Refuse to start in production if admin password or secret key is missing/default."""
    get_secret_key()
    if is_production():
        admin_pw = os.getenv("ADMIN_PASSWORD", "").strip()
        if not admin_pw or admin_pw.lower() in INSECURE_DEFAULTS or len(admin_pw) < 8:
            raise RuntimeError(
                "ADMIN_PASSWORD must be set (>=8 chars, non-default) in production mode."
            )


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, salt_hex, hash_hex = stored_hash.split("$", 2)
        if algo != "scrypt":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
        dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
        return hmac.compare_digest(dk, expected)
    except Exception:
        return False


def get_or_create_csrf_token(request: Request) -> str:
    token = request.session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        request.session["csrf_token"] = token
    return token


def verify_csrf(request: Request, form_token: str | None = None) -> None:
    expected = request.session.get("csrf_token")
    provided = form_token or request.headers.get("X-CSRF-Token")
    if not expected or not provided or not hmac.compare_digest(str(expected), str(provided)):
        raise HTTPException(status_code=403, detail="Invalid or missing CSRF token.")


def _parse_utc(ts_str: str) -> datetime:
    return datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S UTC").replace(tzinfo=timezone.utc)


def check_login_throttle(email: str, db_path: str | Path | None = None) -> None:
    norm = email.strip().lower()
    with db.get_connection(db_path) as conn:
        row = conn.execute("SELECT fail_count, locked_until FROM login_attempts WHERE email = ?;", (norm,)).fetchone()
    if row and row["locked_until"]:
        locked_until = _parse_utc(row["locked_until"])
        if datetime.now(timezone.utc) < locked_until:
            raise HTTPException(
                status_code=429,
                detail="Too many failed login attempts. Please wait 5 minutes before trying again.",
            )


def record_login_failure(email: str, db_path: str | Path | None = None) -> None:
    norm = email.strip().lower()
    with db.get_connection(db_path) as conn:
        row = conn.execute("SELECT fail_count FROM login_attempts WHERE email = ?;", (norm,)).fetchone()
        count = (int(row["fail_count"]) + 1) if row else 1
        locked_until = None
        if count >= MAX_LOGIN_FAILURES:
            locked_dt = datetime.now(timezone.utc) + timedelta(minutes=LOCKOUT_MINUTES)
            locked_until = locked_dt.strftime("%Y-%m-%d %H:%M:%S UTC")
        conn.execute(
            """
            INSERT INTO login_attempts (email, fail_count, locked_until)
            VALUES (?, ?, ?)
            ON CONFLICT(email) DO UPDATE SET fail_count = excluded.fail_count, locked_until = excluded.locked_until;
            """,
            (norm, count, locked_until),
        )
        conn.commit()


def reset_login_attempts(email: str, db_path: str | Path | None = None) -> None:
    norm = email.strip().lower()
    with db.get_connection(db_path) as conn:
        conn.execute("DELETE FROM login_attempts WHERE email = ?;", (norm,))
        conn.commit()

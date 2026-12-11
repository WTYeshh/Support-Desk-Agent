"""Authentication, user management, and role guards."""

import os
from pathlib import Path
from fastapi import HTTPException, Request

from ticketing import db
from web.security import (
    check_login_throttle,
    hash_password,
    is_demo_mode,
    record_login_failure,
    reset_login_attempts,
    verify_password,
)

DEMO_CLIENT_EMAIL = "client"


def get_user_by_id(user_id: int, db_path: str | Path | None = None) -> dict | None:
    with db.get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT id, email, name, role, created_at FROM users WHERE id = ?;",
            (user_id,),
        ).fetchone()
    return dict(row) if row else None


def get_user_by_email(email: str, db_path: str | Path | None = None) -> dict | None:
    norm = email.strip().lower()
    with db.get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE LOWER(email) = ? OR LOWER(name) = ?;",
            (norm, norm),
        ).fetchone()
    return dict(row) if row else None


def signup_client(email: str, name: str, password: str, db_path: str | Path | None = None) -> dict:
    norm_email = email.strip().lower()
    clean_name = name.strip()

    if not norm_email or "@" not in norm_email or len(norm_email) > 120:
        raise ValueError("Please enter a valid email address (max 120 chars).")
    if not clean_name or len(clean_name) > 80:
        raise ValueError("Name must be between 1 and 80 characters.")
    if not password or len(password) < 8 or len(password) > 128:
        raise ValueError("Password must be between 8 and 128 characters.")

    if get_user_by_email(norm_email, db_path=db_path):
        raise ValueError("An account with this email already exists.")

    pw_hash = hash_password(password)
    now = db.utc_now()
    with db.get_connection(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO users (email, name, password_hash, role, created_at) VALUES (?, ?, ?, 'client', ?);",
            (norm_email, clean_name, pw_hash, now),
        )
        conn.commit()
        uid = int(cur.lastrowid)
    return get_user_by_id(uid, db_path=db_path)


def authenticate_user(email: str, password: str, db_path: str | Path | None = None) -> dict | None:
    from web.security import is_production

    norm_email = email.strip().lower()

    # Hardcoded local dev logins (admin / 1234 and user|client / 1234)
    if not is_production() and password == "1234" and norm_email in {"admin", "client", "user"}:
        ensure_admin_and_demo_users(db_path=db_path)
        reset_login_attempts(norm_email, db_path=db_path)
        user = get_user_by_email(norm_email, db_path=db_path)
        if user:
            return {
                "id": user["id"],
                "email": user["email"],
                "name": user["name"],
                "role": user["role"],
                "created_at": user["created_at"],
            }

    check_login_throttle(norm_email, db_path=db_path)

    user = get_user_by_email(norm_email, db_path=db_path)
    if not user or not verify_password(password, user["password_hash"]):
        record_login_failure(norm_email, db_path=db_path)
        return None

    reset_login_attempts(norm_email, db_path=db_path)
    return {
        "id": user["id"],
        "email": user["email"],
        "name": user["name"],
        "role": user["role"],
        "created_at": user["created_at"],
    }


def ensure_admin_and_demo_users(db_path: str | Path | None = None) -> None:
    """Create/sync admin from env vars (or dev default admin/1234) and demo client (client/1234)."""
    from web.security import is_production

    admin_email = os.getenv("ADMIN_EMAIL", "admin").strip().lower()
    admin_pw = os.getenv("ADMIN_PASSWORD", "").strip()
    if not admin_pw and not is_production():
        admin_pw = "1234"
    now = db.utc_now()

    if admin_email and admin_pw:
        pw_hash = hash_password(admin_pw)
        with db.get_connection(db_path) as conn:
            existing = conn.execute("SELECT id FROM users WHERE LOWER(email) = ?;", (admin_email,)).fetchone()
            if existing:
                conn.execute(
                    "UPDATE users SET name = 'admin', password_hash = ?, role = 'admin' WHERE id = ?;",
                    (pw_hash, existing["id"]),
                )
            else:
                conn.execute(
                    "INSERT INTO users (email, name, password_hash, role, created_at) VALUES (?, 'admin', ?, 'admin', ?);",
                    (admin_email, pw_hash, now),
                )
            conn.commit()

    if is_demo_mode():
        with db.get_connection(db_path) as conn:
            for uname in ("client", "user"):
                demo = conn.execute("SELECT id FROM users WHERE LOWER(email) = ?;", (uname,)).fetchone()
                demo_hash = hash_password("1234")
                if demo:
                    conn.execute(
                        "UPDATE users SET name = ?, password_hash = ?, role = 'client' WHERE id = ?;",
                        (uname, demo_hash, demo["id"]),
                    )
                else:
                    conn.execute(
                        "INSERT INTO users (email, name, password_hash, role, created_at) VALUES (?, ?, ?, 'client', ?);",
                        (uname, uname, demo_hash, now),
                    )
            conn.commit()


def get_current_user(request: Request, db_path: str | Path | None = None) -> dict | None:
    uid = request.session.get("user_id")
    if not uid:
        return None
    return get_user_by_id(int(uid), db_path=db_path)


def require_user(request: Request, db_path: str | Path | None = None) -> dict:
    user = get_current_user(request, db_path=db_path)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return user


def require_admin(request: Request, db_path: str | Path | None = None) -> dict:
    user = require_user(request, db_path=db_path)
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin access required.")
    return user

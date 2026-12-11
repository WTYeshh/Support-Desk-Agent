"""SQLite database schema and query helpers for the simulated ticket system."""

from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3
import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def get_db_path(db_path: str | Path | None = None) -> Path:
    if db_path is not None:
        p = Path(db_path)
    else:
        env_path = os.getenv("DB_PATH", "").strip()
        if env_path:
            p = Path(env_path)
        else:
            with open(ROOT_DIR / "config.yaml", "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f)
            p = Path(cfg.get("ticketing", {}).get("default_db_path", "data/ticketing.db"))
    if not p.is_absolute():
        p = ROOT_DIR / p
    return p


def get_connection(db_path: str | Path | None = None) -> sqlite3.Connection:
    path = get_db_path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    tier TEXT NOT NULL DEFAULT 'Standard',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    price REAL NOT NULL,
    description TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_code TEXT UNIQUE NOT NULL,
    customer_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 1,
    total_amount REAL NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(id),
    FOREIGN KEY (product_id) REFERENCES products(id)
);

CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER,
    customer_id INTEGER NOT NULL,
    text_masked TEXT NOT NULL,
    intent TEXT,
    confidence REAL NOT NULL,
    retriever TEXT NOT NULL,
    top_faq_ids TEXT NOT NULL,
    draft_reply TEXT NOT NULL,
    final_reply TEXT,
    status TEXT NOT NULL,
    manager_label TEXT,
    manager_note TEXT,
    used_gemini INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    resolved_at TEXT,
    FOREIGN KEY (order_id) REFERENCES orders(id),
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE IF NOT EXISTS ticket_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id INTEGER NOT NULL,
    step TEXT NOT NULL,
    detail TEXT NOT NULL,
    at TEXT NOT NULL,
    FOREIGN KEY (ticket_id) REFERENCES tickets(id)
);
"""


def init_db(db_path: str | Path | None = None) -> Path:
    """Create tables if they do not exist (idempotent)."""
    path = get_db_path(db_path)
    with get_connection(path) as conn:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    return path


def clear_all_tables(db_path: str | Path | None = None) -> None:
    """Delete all rows from ticketing tables while keeping schema intact."""
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM ticket_events;")
        conn.execute("DELETE FROM tickets;")
        conn.execute("DELETE FROM orders;")
        conn.execute("DELETE FROM products;")
        conn.execute("DELETE FROM customers;")
        conn.execute("DELETE FROM sqlite_sequence;")
        conn.commit()


def list_customers(db_path: str | Path | None = None) -> list[dict]:
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM customers ORDER BY id ASC;").fetchall()
    return [dict(r) for r in rows]


def get_customer(customer_id: int, db_path: str | Path | None = None) -> dict | None:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM customers WHERE id = ?;", (customer_id,)).fetchone()
    return dict(row) if row else None


def list_products(db_path: str | Path | None = None) -> list[dict]:
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM products ORDER BY id ASC;").fetchall()
    return [dict(r) for r in rows]


def get_product(product_id: int, db_path: str | Path | None = None) -> dict | None:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM products WHERE id = ?;", (product_id,)).fetchone()
    return dict(row) if row else None


def create_order(
    customer_id: int,
    product_id: int,
    quantity: int = 1,
    status: str = "Placed",
    order_code: str | None = None,
    db_path: str | Path | None = None,
) -> dict:
    product = get_product(product_id, db_path=db_path)
    if product is None:
        raise ValueError(f"Product {product_id} not found.")

    total_amount = round(float(product["price"]) * int(quantity), 2)
    created_at = utc_now()
    with get_connection(db_path) as conn:
        if order_code is None:
            max_id = conn.execute("SELECT COALESCE(MAX(id), 0) FROM orders;").fetchone()[0]
            order_code = f"ORD-{1001 + int(max_id)}"
        cur = conn.execute(
            """
            INSERT INTO orders (order_code, customer_id, product_id, quantity, total_amount, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            (order_code, customer_id, product_id, quantity, total_amount, status, created_at),
        )
        conn.commit()
        order_id = cur.lastrowid
    return get_order(order_id, db_path=db_path)


def get_order(order_id: int, db_path: str | Path | None = None) -> dict | None:
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT o.*, p.name AS product_name, p.category AS product_category, c.name AS customer_name
            FROM orders o
            JOIN products p ON o.product_id = p.id
            JOIN customers c ON o.customer_id = c.id
            WHERE o.id = ?;
            """,
            (order_id,),
        ).fetchone()
    return dict(row) if row else None


def list_orders_for_customer(customer_id: int, db_path: str | Path | None = None) -> list[dict]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT o.*, p.name AS product_name, p.category AS product_category
            FROM orders o
            JOIN products p ON o.product_id = p.id
            WHERE o.customer_id = ?
            ORDER BY o.id DESC;
            """,
            (customer_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def create_ticket(
    customer_id: int,
    order_id: int | None,
    text_masked: str,
    intent: str | None,
    confidence: float,
    retriever: str,
    top_faq_ids: str,
    draft_reply: str,
    final_reply: str | None,
    status: str,
    used_gemini: bool,
    db_path: str | Path | None = None,
) -> int:
    created_at = utc_now()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO tickets (
                order_id, customer_id, text_masked, intent, confidence,
                retriever, top_faq_ids, draft_reply, final_reply, status,
                used_gemini, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                order_id,
                customer_id,
                text_masked,
                intent,
                float(confidence),
                retriever,
                top_faq_ids,
                draft_reply,
                final_reply,
                status,
                1 if used_gemini else 0,
                created_at,
            ),
        )
        conn.commit()
        return int(cur.lastrowid)


def get_ticket(ticket_id: int, db_path: str | Path | None = None) -> dict | None:
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT t.*, c.name AS customer_name, c.email AS customer_email,
                   o.order_code AS order_code, o.status AS order_status
            FROM tickets t
            JOIN customers c ON t.customer_id = c.id
            LEFT JOIN orders o ON t.order_id = o.id
            WHERE t.id = ?;
            """,
            (ticket_id,),
        ).fetchone()
    return dict(row) if row else None


def list_tickets(
    customer_id: int | None = None,
    status: str | None = None,
    intent: str | None = None,
    order_by: str = "t.id DESC",
    db_path: str | Path | None = None,
) -> list[dict]:
    clauses = []
    params: list = []
    if customer_id is not None:
        clauses.append("t.customer_id = ?")
        params.append(customer_id)
    if status is not None:
        clauses.append("t.status = ?")
        params.append(status)
    if intent is not None:
        clauses.append("t.intent = ?")
        params.append(intent)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"""
        SELECT t.*, c.name AS customer_name, c.email AS customer_email,
               o.order_code AS order_code, o.status AS order_status
        FROM tickets t
        JOIN customers c ON t.customer_id = c.id
        LEFT JOIN orders o ON t.order_id = o.id
        {where_sql}
        ORDER BY {order_by};
    """
    with get_connection(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def update_ticket(
    ticket_id: int,
    status: str | None = None,
    final_reply: str | None = None,
    manager_label: str | None = None,
    manager_note: str | None = None,
    resolved_at: str | None = None,
    clear_resolved_at: bool = False,
    db_path: str | Path | None = None,
) -> None:
    fields = []
    params: list = []
    if status is not None:
        fields.append("status = ?")
        params.append(status)
    if final_reply is not None:
        fields.append("final_reply = ?")
        params.append(final_reply)
    if manager_label is not None:
        fields.append("manager_label = ?")
        params.append(manager_label)
    if manager_note is not None:
        fields.append("manager_note = ?")
        params.append(manager_note)
    if clear_resolved_at:
        fields.append("resolved_at = NULL")
    elif resolved_at is not None:
        fields.append("resolved_at = ?")
        params.append(resolved_at)

    if not fields:
        return

    params.append(ticket_id)
    with get_connection(db_path) as conn:
        conn.execute(f"UPDATE tickets SET {', '.join(fields)} WHERE id = ?;", params)
        conn.commit()


def add_ticket_event(
    ticket_id: int,
    step: str,
    detail: str,
    db_path: str | Path | None = None,
) -> int:
    at = utc_now()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO ticket_events (ticket_id, step, detail, at) VALUES (?, ?, ?, ?);",
            (ticket_id, step, detail, at),
        )
        conn.commit()
        return int(cur.lastrowid)


def list_ticket_events(ticket_id: int, db_path: str | Path | None = None) -> list[dict]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM ticket_events WHERE ticket_id = ? ORDER BY id ASC;",
            (ticket_id,),
        ).fetchall()
    return [dict(r) for r in rows]

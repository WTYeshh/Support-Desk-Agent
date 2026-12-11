"""Demo database seeder using the real SupportDeskPipeline."""

import os
from pathlib import Path
from dotenv import load_dotenv

from ticketing import db
from ticketing.workflow import raise_ticket

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

DEMO_CUSTOMERS = [
    ("Aarav Mehta", "aarav.mehta@example.com", "Plus"),
    ("Maya Lin", "maya.lin@example.com", "Standard"),
    ("Jordan Blake", "jordan.blake@example.com", "Pro"),
]

DEMO_PRODUCTS = [
    ("IMAX 2D Movie Ticket", "Tickets", 18.99, "Standard IMAX auditorium admission for any evening showtime."),
    ("VIP Recliner Seat Pass", "Tickets", 27.50, "Reserved luxury leather recliner with priority entry."),
    ("3D Premiere Screening", "Tickets", 22.00, "Opening-week 3D screening ticket including collectible glasses."),
    ("Popcorn & Soda Combo", "Concessions", 14.50, "Large buttered popcorn with two fountain drinks."),
    ("Monthly Cinema Pass", "Subscriptions", 29.99, "Unlimited standard 2D movie tickets every month."),
    ("Family 4-Pack Bundle", "Bundles", 64.00, "Four standard movie tickets plus two medium popcorns."),
    ("Digital Cinema Gift Card", "Gift Cards", 50.00, "Redeemable online or at the box office for tickets and snacks."),
    ("TicketFlex Cancellation Cover", "Protection", 3.99, "Instant full refund if you cancel up to 30 minutes before showtime."),
]

DEMO_TICKET_TEXTS = [
    (0, 0, "Where is my order? My e-ticket confirmation has not arrived yet."),
    (1, 1, "My show was cancelled and I want a full refund. Email me at maya@example.com"),
    (2, 2, "I forgot my password and cannot log into my cinema account."),
    (0, 0, "Why was I charged twice for the same movie ticket order on my card?"),
    (2, 3, "Please cancel my monthly cinema pass subscription immediately before it renews."),
    (1, 4, "What is included in the Family 4-Pack Bundle and are seats together?"),
    (0, 5, "How do I update my saved email address and phone number? Call 9876543210."),
    (2, None, "my booking was frozen"),
    (1, 1, "Hi, I am Maya Lin. My order says delivered but I never received the ticket link."),
    (0, 0, "My payment failed at checkout but money was deducted from my bank account."),
    (2, 3, "Where can I report a bug on your seat selection page?"),
    (1, 4, "I returned my unused gift card last week and still no refund in my bank."),
]


def _has_valid_gemini_key() -> bool:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    return bool(key and key != "your_gemini_api_key_here")


def seed_demo_data(db_path: str | Path | None = None, use_llm: bool | None = None) -> None:
    """Populate customers, products, mock orders, and 12 real-pipeline tickets."""
    now = db.utc_now()
    with db.get_connection(db_path) as conn:
        customer_ids = []
        for name, email, tier in DEMO_CUSTOMERS:
            cur = conn.execute(
                "INSERT INTO customers (name, email, tier, created_at) VALUES (?, ?, ?, ?);",
                (name, email, tier, now),
            )
            customer_ids.append(int(cur.lastrowid))

        product_ids = []
        for name, cat, price, desc in DEMO_PRODUCTS:
            cur = conn.execute(
                "INSERT INTO products (name, category, price, description) VALUES (?, ?, ?, ?);",
                (name, cat, price, desc),
            )
            product_ids.append(int(cur.lastrowid))
        conn.commit()

    # Create 6 mock orders across Placed / Shipped / Delivered
    order_specs = [
        (customer_ids[0], product_ids[0], 1, "Shipped"),
        (customer_ids[1], product_ids[1], 1, "Delivered"),
        (customer_ids[2], product_ids[2], 2, "Placed"),
        (customer_ids[2], product_ids[7], 1, "Delivered"),
        (customer_ids[1], product_ids[4], 1, "Delivered"),
        (customer_ids[0], product_ids[5], 1, "Placed"),
    ]
    orders = [
        db.create_order(cid, pid, qty, status=status, db_path=db_path)
        for cid, pid, qty, status in order_specs
    ]

    llm_enabled = _has_valid_gemini_key() if use_llm is None else bool(use_llm)
    for cust_idx, order_idx, text in DEMO_TICKET_TEXTS:
        cid = customer_ids[cust_idx]
        oid = orders[order_idx]["id"] if order_idx is not None else None
        raise_ticket(
            customer_id=cid,
            order_id=oid,
            raw_text=text,
            retriever_type="tfidf",
            use_llm=llm_enabled,
            db_path=db_path,
        )


def ensure_seeded(db_path: str | Path | None = None, use_llm: bool | None = None) -> Path:
    """Initialize DB and seed demo data automatically if empty."""
    path = db.init_db(db_path)
    if not db.list_customers(path):
        seed_demo_data(path, use_llm=use_llm)
    return path


def reset_demo_data(db_path: str | Path | None = None, use_llm: bool | None = None) -> Path:
    """Wipe and reseed the demo database."""
    path = db.init_db(db_path)
    db.clear_all_tables(path)
    seed_demo_data(path, use_llm=use_llm)
    return path

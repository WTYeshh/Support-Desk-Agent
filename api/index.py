"""FastAPI backend for Support Desk Agent & Simulated Ticketing (Vercel-ready)."""

import json
import os
from pathlib import Path
import sys
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
import pandas as pd
import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# On Vercel serverless, filesystem is read-only except /tmp
if os.getenv("VERCEL") and not os.getenv("DB_PATH"):
    os.environ["DB_PATH"] = "/tmp/ticketing.db"

from ticketing import db
from ticketing.agent_service import analyze_ticket
from ticketing.seed import ensure_seeded, reset_demo_data
from ticketing.workflow import (
    mark_helpful,
    mark_not_helpful,
    raise_ticket,
    resolve_ticket,
)

app = FastAPI(title="Support Desk Agent API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _load_cfg() -> dict:
    with open(ROOT_DIR / "config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _load_faq_map() -> dict[int, dict]:
    cfg = _load_cfg()
    path = ROOT_DIR / cfg["paths"]["faq_csv"]
    if not path.exists():
        return {}
    df = pd.read_csv(path)
    return {int(r["faq_id"]): r.to_dict() for _, r in df.iterrows()}


def _ensure_ready() -> None:
    ensure_seeded(use_llm=False)


class OrderCreate(BaseModel):
    customer_id: int
    product_id: int
    quantity: int = 1


class TicketCreate(BaseModel):
    customer_id: int
    order_id: int | None = None
    text: str
    retriever: str = "tfidf"
    use_llm: bool = True
    threshold: float | None = None


class TicketResolve(BaseModel):
    final_reply: str
    manager_label: str | None = None
    manager_note: str | None = None


class PinVerify(BaseModel):
    pin: str


class AgentAnalyze(BaseModel):
    text: str
    retriever: str = "tfidf"
    use_llm: bool = True
    threshold: float | None = None


@app.get("/api/health")
def health():
    _ensure_ready()
    return {"status": "ok"}


@app.get("/api/config")
def get_config():
    cfg = _load_cfg()
    return {
        "intents": cfg["intents"],
        "confidence_threshold": float(cfg["agent"]["confidence_threshold"]),
        "escalate_other": bool(cfg["agent"].get("escalate_other", False)),
        "demo_presets": cfg.get("ticketing", {}).get("demo_presets", {}),
        "manager_pin_required": bool(os.getenv("MANAGER_PIN", "").strip()),
        "vercel": bool(os.getenv("VERCEL")),
    }


@app.get("/api/customers")
def list_customers():
    _ensure_ready()
    return db.list_customers()


@app.get("/api/products")
def list_products():
    _ensure_ready()
    return db.list_products()


@app.get("/api/orders")
def list_orders(customer_id: int = Query(...)):
    _ensure_ready()
    return db.list_orders_for_customer(customer_id)


@app.post("/api/orders")
def create_order(payload: OrderCreate):
    _ensure_ready()
    try:
        return db.create_order(
            customer_id=payload.customer_id,
            product_id=payload.product_id,
            quantity=max(1, min(payload.quantity, 10)),
            status="Placed",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/tickets")
def list_tickets(
    customer_id: int | None = None,
    status: str | None = None,
    intent: str | None = None,
    sort: str = "id_desc",
):
    _ensure_ready()
    order_by = "t.confidence ASC" if sort == "confidence_asc" else "t.id DESC"
    return db.list_tickets(
        customer_id=customer_id,
        status=None if status in (None, "", "All") else status,
        intent=None if intent in (None, "", "All") else intent,
        order_by=order_by,
    )


@app.get("/api/tickets/{ticket_id}")
def get_ticket_detail(ticket_id: int):
    _ensure_ready()
    ticket = db.get_ticket(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    events = db.list_ticket_events(ticket_id)
    faq_map = _load_faq_map()
    try:
        faq_ids = json.loads(ticket["top_faq_ids"]) if ticket.get("top_faq_ids") else []
    except json.JSONDecodeError:
        faq_ids = []
    faqs = [faq_map[int(fid)] for fid in faq_ids if int(fid) in faq_map]
    return {"ticket": ticket, "events": events, "faqs": faqs}


@app.post("/api/tickets")
def create_ticket(payload: TicketCreate):
    _ensure_ready()
    if not payload.text or not payload.text.strip():
        raise HTTPException(status_code=400, detail="Ticket text cannot be empty.")
    cfg = _load_cfg()
    escalate_other = bool(cfg.get("agent", {}).get("escalate_other", False))
    try:
        return raise_ticket(
            customer_id=payload.customer_id,
            order_id=payload.order_id,
            raw_text=payload.text,
            retriever_type=payload.retriever,
            use_llm=payload.use_llm,
            threshold=payload.threshold,
            escalate_other=escalate_other,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/tickets/{ticket_id}/helpful")
def ticket_helpful(ticket_id: int):
    _ensure_ready()
    try:
        mark_helpful(ticket_id)
        return {"status": "ok", "events": db.list_ticket_events(ticket_id)}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/tickets/{ticket_id}/not-helpful")
def ticket_not_helpful(ticket_id: int):
    _ensure_ready()
    try:
        mark_not_helpful(ticket_id)
        return {
            "status": "ok",
            "ticket": db.get_ticket(ticket_id),
            "events": db.list_ticket_events(ticket_id),
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/tickets/{ticket_id}/resolve")
def ticket_resolve(ticket_id: int, payload: TicketResolve):
    _ensure_ready()
    try:
        updated = resolve_ticket(
            ticket_id=ticket_id,
            final_reply=payload.final_reply,
            manager_label=payload.manager_label,
            manager_note=payload.manager_note,
        )
        return {"ticket": updated, "events": db.list_ticket_events(ticket_id)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/manager/verify-pin")
def verify_pin(payload: PinVerify):
    required = os.getenv("MANAGER_PIN", "").strip()
    if not required:
        return {"valid": True}
    return {"valid": payload.pin == required}


@app.post("/api/manager/reset")
def manager_reset():
    reset_demo_data(use_llm=False)
    return {"status": "reset"}


@app.post("/api/agent/analyze")
def agent_analyze(payload: AgentAnalyze):
    try:
        return analyze_ticket(
            raw_text=payload.text,
            retriever_type=payload.retriever,
            use_llm=payload.use_llm,
            threshold=payload.threshold,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/results")
def get_evaluation_results():
    cfg = _load_cfg()
    results_path = ROOT_DIR / cfg["paths"].get("results_json", "evaluation/results.json")
    conf_path = ROOT_DIR / cfg["paths"].get("confidences_csv", "evaluation/confidences.csv")
    mis_path = ROOT_DIR / cfg["paths"]["misclassified_csv"]
    tickets_path = ROOT_DIR / cfg["paths"]["tickets_csv"]

    results = None
    if results_path.exists():
        with open(results_path, "r", encoding="utf-8") as f:
            results = json.load(f)

    confidences = []
    if conf_path.exists():
        conf_df = pd.read_csv(conf_path)
        confidences = conf_df.fillna("").to_dict(orient="records")

    misclassified = []
    if mis_path.exists():
        mis_df = pd.read_csv(mis_path)
        misclassified = mis_df.fillna("").to_dict(orient="records")

    class_distribution = []
    if tickets_path.exists():
        t_df = pd.read_csv(tickets_path)
        vc = t_df["intent"].value_counts()
        class_distribution = [{"intent": str(k), "count": int(v)} for k, v in vc.items()]

    return {
        "results": results,
        "confidences": confidences,
        "misclassified": misclassified,
        "class_distribution": class_distribution,
    }


@app.get("/api/assets/{asset_name}")
def get_asset(asset_name: str):
    allowed = {
        "confusion_matrix.png": ROOT_DIR / "evaluation" / "confusion_matrix.png",
        "class_distribution.png": ROOT_DIR / "evaluation" / "class_distribution.png",
    }
    path = allowed.get(asset_name)
    if not path or not path.exists():
        raise HTTPException(status_code=404, detail="Asset not found")
    return FileResponse(str(path))

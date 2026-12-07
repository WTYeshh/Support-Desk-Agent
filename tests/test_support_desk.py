"""Pytest suite for Support Desk Agent."""

from pathlib import Path
import sys
import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from preprocessing.mask_pii import mask_pii
from preprocessing.clean import clean_text
from models.train import predict_intent
from retrieval.tfidf_retriever import TfidfRetriever
from agent.pipeline import SupportDeskPipeline


def load_config() -> dict:
    with open(ROOT_DIR / "config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def test_pii_masking_email_phone_name():
    raw = "Hi, I am Rahul Sharma. Call me at 9876543210 or email rahul.s@example.com about #ORD-12345."
    masked = mask_pii(raw)
    assert "[NAME]" in masked
    assert "[PHONE]" in masked
    assert "[EMAIL]" in masked
    assert "rahul.s@example.com" not in masked
    assert "9876543210" not in masked
    assert "Rahul Sharma" not in masked
    assert "#ORD-12345" in masked


def test_clean_text_normalizes_and_lemmatizes():
    raw = "My packages were NOT delivered! [EMAIL]"
    cleaned = clean_text(raw)
    assert cleaned == cleaned.lower()
    assert "not" in cleaned.split()
    assert "package" in cleaned.split()
    assert "delivered" in cleaned.split() or "deliver" in cleaned.split()
    assert "pii_email" in cleaned.split()


def test_classifier_outputs_valid_intent():
    cfg = load_config()
    valid_intents = set(cfg["intents"])
    cleaned = clean_text(mask_pii("Where is my order? It was supposed to arrive 5 days ago."))
    intent, confidence = predict_intent(cleaned)
    assert intent in valid_intents
    assert 0.0 <= confidence <= 1.0


def test_retriever_returns_k_results():
    retriever = TfidfRetriever()
    results = retriever.retrieve("How do I get a refund for a damaged item?", top_k=3)
    assert len(results) == 3
    scores = [r["score"] for r in results]
    assert scores == sorted(scores, reverse=True)
    for r in results:
        assert {"faq_id", "intent", "question", "answer", "score"}.issubset(r.keys())


def test_pipeline_handles_empty_input():
    pipeline = SupportDeskPipeline(retriever_type="tfidf")
    for empty_val in ["", "   ", "\n\t"]:
        res = pipeline.run(empty_val, use_llm=False)
        assert res["empty"] is True
        assert res["escalate"] is True
        assert res["faqs"] == []
        assert isinstance(res["reply"], str) and len(res["reply"]) > 0

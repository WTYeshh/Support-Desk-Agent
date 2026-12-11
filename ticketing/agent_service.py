"""Wrapper around the existing SupportDeskPipeline without modifying its internals."""

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from agent.pipeline import SupportDeskPipeline

_PIPELINES: dict[str, SupportDeskPipeline] = {}


def get_pipeline_instance(retriever_type: str = "tfidf") -> SupportDeskPipeline:
    if retriever_type not in _PIPELINES:
        _PIPELINES[retriever_type] = SupportDeskPipeline(retriever_type=retriever_type)
    return _PIPELINES[retriever_type]


def analyze_ticket(
    raw_text: str,
    retriever_type: str = "tfidf",
    use_llm: bool = True,
    threshold: float | None = None,
) -> dict:
    """Run the existing SupportDeskPipeline and return a normalized dict for ticketing."""
    pipeline = get_pipeline_instance(retriever_type)
    original_threshold = pipeline.confidence_threshold
    if threshold is not None:
        pipeline.confidence_threshold = float(threshold)

    try:
        res = pipeline.run(raw_text, use_llm=use_llm)
    finally:
        pipeline.confidence_threshold = original_threshold

    used_gemini = bool(
        use_llm
        and not res.get("empty", False)
        and not res.get("escalate", False)
        and res.get("error") is None
        and pipeline.gemini._client is not None
    )

    return {
        "empty": bool(res.get("empty", False)),
        "masked_text": str(res.get("masked_text", "")),
        "cleaned_text": str(res.get("cleaned_text", "")),
        "intent": res.get("intent"),
        "confidence": float(res.get("confidence", 0.0)),
        "faqs": list(res.get("faqs", [])),
        "draft_reply": str(res.get("reply", "")),
        "used_gemini": used_gemini,
        "retriever": retriever_type,
        "error": res.get("error"),
    }

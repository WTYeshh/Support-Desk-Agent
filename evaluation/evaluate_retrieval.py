"""Evaluate TF-IDF and Embedding retrievers on Top-1 and Top-3 hit rates."""

from pathlib import Path
import sys
import pandas as pd
import yaml
from sklearn.model_selection import train_test_split

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from preprocessing.mask_pii import mask_pii
from retrieval.tfidf_retriever import TfidfRetriever
from retrieval.embed_retriever import EmbedRetriever
from evaluation.results_io import update_results_json


def load_config() -> dict:
    with open(ROOT_DIR / "config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def compute_hit_rates(retriever, texts: list[str], true_intents: list[str], k: int = 3) -> tuple[float, float]:
    top1_hits = 0
    topk_hits = 0
    total = len(texts)

    for text, true_intent in zip(texts, true_intents):
        masked = mask_pii(text)
        results = retriever.retrieve(masked, top_k=k)
        retrieved_intents = [r["intent"] for r in results]
        if retrieved_intents and retrieved_intents[0] == true_intent:
            top1_hits += 1
        if true_intent in retrieved_intents:
            topk_hits += 1

    return top1_hits / total, topk_hits / total


def evaluate_retrievers() -> pd.DataFrame:
    cfg = load_config()
    df = pd.read_csv(ROOT_DIR / cfg["paths"]["tickets_csv"])
    _, test_df = train_test_split(
        df,
        test_size=cfg["training"]["test_size"],
        random_state=cfg["training"]["random_state"],
        stratify=df["intent"],
    )

    texts = test_df["text"].tolist()
    intents = test_df["intent"].tolist()

    tfidf = TfidfRetriever()
    tfidf_top1, tfidf_top3 = compute_hit_rates(tfidf, texts, intents, k=3)

    embed = EmbedRetriever()
    embed_top1, embed_top3 = compute_hit_rates(embed, texts, intents, k=3)

    comparison = pd.DataFrame([
        {
            "Retriever": "TF-IDF Cosine",
            "Top-1 Hit Rate": round(tfidf_top1, 4),
            "Top-3 Hit Rate": round(tfidf_top3, 4),
        },
        {
            "Retriever": "Embeddings (all-MiniLM-L6-v2)",
            "Top-1 Hit Rate": round(embed_top1, 4),
            "Top-3 Hit Rate": round(embed_top3, 4),
        },
    ])

    print("\n" + "=" * 60)
    print(f"RETRIEVAL EVALUATION (n={len(test_df)} test tickets)")
    print("=" * 60)
    print(comparison.to_string(index=False))

    results_path = update_results_json({
        "retrieval_comparison": comparison.to_dict(orient="records"),
        "retrieval_test_count": len(test_df),
    })
    print(f"Saved retrieval comparison -> {results_path}")
    return comparison


if __name__ == "__main__":
    evaluate_retrievers()

"""Sentence-Transformers embedding FAQ retriever."""

from pathlib import Path
import sys
import numpy as np
import pandas as pd
import yaml
from sentence_transformers import SentenceTransformer

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def load_config() -> dict:
    with open(ROOT_DIR / "config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


class EmbedRetriever:
    """Retrieves top-k FAQ entries using dense sentence embeddings and cosine similarity."""

    def __init__(self, faq_path: str | Path | None = None, model_name: str | None = None):
        cfg = load_config()
        path = Path(faq_path) if faq_path else (ROOT_DIR / cfg["paths"]["faq_csv"])
        self.faq_df = pd.read_csv(path)
        self.default_top_k = cfg["retrieval"]["top_k"]

        name = model_name or cfg["retrieval"]["embedding_model"]
        self.model = SentenceTransformer(name)

        corpus = (
            self.faq_df["question"].fillna("") + " " + self.faq_df["answer"].fillna("")
        ).tolist()
        self.faq_embeddings = self.model.encode(corpus, normalize_embeddings=True)

    def retrieve(self, query: str, top_k: int | None = None) -> list[dict]:
        """Return top-k FAQ dicts with cosine similarity scores."""
        if not query or not query.strip():
            return []

        k = top_k if top_k is not None else self.default_top_k
        k = max(1, min(k, len(self.faq_df)))

        query_emb = self.model.encode([query], normalize_embeddings=True)[0]
        scores = np.dot(self.faq_embeddings, query_emb)
        top_indices = np.argsort(scores)[::-1][:k]

        results = []
        for idx in top_indices:
            row = self.faq_df.iloc[idx]
            results.append({
                "faq_id": int(row["faq_id"]),
                "intent": str(row["intent"]),
                "question": str(row["question"]),
                "answer": str(row["answer"]),
                "score": round(float(scores[idx]), 4),
            })
        return results


if __name__ == "__main__":
    retriever = EmbedRetriever()
    sample = "I want my money back for this broken item."
    for item in retriever.retrieve(sample, top_k=3):
        print(item)

"""TF-IDF + cosine similarity FAQ retriever."""

from pathlib import Path
import sys
import numpy as np
import pandas as pd
import yaml
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from preprocessing.clean import clean_text
from preprocessing.mask_pii import mask_pii


def load_config() -> dict:
    with open(ROOT_DIR / "config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


class TfidfRetriever:
    """Retrieves top-k FAQ entries using TF-IDF cosine similarity."""

    def __init__(self, faq_path: str | Path | None = None):
        cfg = load_config()
        path = Path(faq_path) if faq_path else (ROOT_DIR / cfg["paths"]["faq_csv"])
        self.faq_df = pd.read_csv(path)
        self.default_top_k = cfg["retrieval"]["top_k"]

        corpus = (
            self.faq_df["question"].fillna("") + " " + self.faq_df["answer"].fillna("")
        ).map(lambda t: clean_text(mask_pii(t)))

        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2))
        self.faq_matrix = self.vectorizer.fit_transform(corpus)

    def retrieve(self, query: str, top_k: int | None = None) -> list[dict]:
        """Return top-k FAQ dicts with similarity scores."""
        if not query or not query.strip():
            return []

        k = top_k if top_k is not None else self.default_top_k
        k = max(1, min(k, len(self.faq_df)))

        cleaned_query = clean_text(mask_pii(query))
        if not cleaned_query:
            cleaned_query = query.lower().strip()

        query_vec = self.vectorizer.transform([cleaned_query])
        scores = cosine_similarity(query_vec, self.faq_matrix).flatten()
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
    retriever = TfidfRetriever()
    sample = "Where is my package? It was supposed to arrive 5 days ago."
    for item in retriever.retrieve(sample, top_k=3):
        print(item)

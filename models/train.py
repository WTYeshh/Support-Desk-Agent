"""Train and compare intent classifiers (Logistic Regression, Linear SVM, Naive Bayes).

Saves the best model (by macro-F1) and TF-IDF vectorizer with joblib.
"""

from pathlib import Path
import sys
import joblib
import numpy as np
import pandas as pd
import yaml
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from preprocessing.mask_pii import mask_pii
from preprocessing.clean import clean_text
from evaluation.results_io import update_results_json


def load_config() -> dict:
    with open(ROOT_DIR / "config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def preprocess_series(texts: pd.Series) -> pd.Series:
    return texts.fillna("").map(lambda t: clean_text(mask_pii(t)))


def train_and_evaluate() -> dict:
    cfg = load_config()
    df = pd.read_csv(ROOT_DIR / cfg["paths"]["tickets_csv"])

    df["cleaned_text"] = preprocess_series(df["text"])
    X_train_text, X_test_text, y_train, y_test = train_test_split(
        df["cleaned_text"],
        df["intent"],
        test_size=cfg["training"]["test_size"],
        random_state=cfg["training"]["random_state"],
        stratify=df["intent"],
    )

    vectorizer = TfidfVectorizer(
        max_features=cfg["training"]["tfidf_max_features"],
        ngram_range=tuple(cfg["training"]["tfidf_ngram_range"]),
    )
    X_train = vectorizer.fit_transform(X_train_text)
    X_test = vectorizer.transform(X_test_text)

    candidates = {
        "Logistic Regression": LogisticRegression(
            class_weight="balanced", max_iter=1000, random_state=cfg["training"]["random_state"]
        ),
        "Linear SVM": CalibratedClassifierCV(
            LinearSVC(class_weight="balanced", random_state=cfg["training"]["random_state"]),
            cv=3,
        ),
        "Naive Bayes": MultinomialNB(),
    }

    results = []
    best_name = None
    best_model = None
    best_macro_f1 = -1.0

    for name, model in candidates.items():
        model.fit(X_train, y_train)
        y_pred = model.predict(X_test)
        acc = accuracy_score(y_test, y_pred)
        macro_f1 = f1_score(y_test, y_pred, average="macro")
        weighted_f1 = f1_score(y_test, y_pred, average="weighted")

        print(f"\n{'=' * 60}")
        print(f"Model: {name}")
        print(f"{'=' * 60}")
        print(classification_report(y_test, y_pred, digits=4))

        results.append({
            "Model": name,
            "Accuracy": round(acc, 4),
            "Macro-F1": round(macro_f1, 4),
            "Weighted-F1": round(weighted_f1, 4),
        })

        if macro_f1 > best_macro_f1:
            best_macro_f1 = macro_f1
            best_name = name
            best_model = model

    comparison_df = pd.DataFrame(results).sort_values(by="Macro-F1", ascending=False)
    print("\n" + "=" * 60)
    print("MODEL COMPARISON TABLE")
    print("=" * 60)
    print(comparison_df.to_string(index=False))
    print(f"\nBest model: {best_name} (Macro-F1 = {best_macro_f1:.4f})")

    model_path = ROOT_DIR / cfg["paths"]["model_path"]
    vectorizer_path = ROOT_DIR / cfg["paths"]["vectorizer_path"]
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(best_model, model_path)
    joblib.dump(vectorizer, vectorizer_path)
    print(f"Saved model -> {model_path}")
    print(f"Saved vectorizer -> {vectorizer_path}")

    results_path = update_results_json({
        "model_comparison": comparison_df.to_dict(orient="records"),
        "best_model_name": best_name,
        "best_macro_f1": round(float(best_macro_f1), 4),
    })
    print(f"Saved model comparison -> {results_path}")

    return {
        "best_model_name": best_name,
        "best_macro_f1": best_macro_f1,
        "comparison": comparison_df,
    }


def predict_intent(cleaned_text: str, model=None, vectorizer=None) -> tuple[str, float]:
    """Predict intent and confidence score (0.0 to 1.0) for preprocessed text."""
    cfg = load_config()
    if model is None:
        model = joblib.load(ROOT_DIR / cfg["paths"]["model_path"])
    if vectorizer is None:
        vectorizer = joblib.load(ROOT_DIR / cfg["paths"]["vectorizer_path"])

    vec = vectorizer.transform([cleaned_text])
    intent = str(model.predict(vec)[0])

    if hasattr(model, "predict_proba"):
        probs = model.predict_proba(vec)[0]
        confidence = float(np.max(probs))
    elif hasattr(model, "decision_function"):
        scores = model.decision_function(vec)[0]
        exp_scores = np.exp(scores - np.max(scores))
        probs = exp_scores / np.sum(exp_scores)
        confidence = float(np.max(probs))
    else:
        confidence = 1.0

    return intent, round(confidence, 4)


if __name__ == "__main__":
    train_and_evaluate()

"""Classifier evaluation and error analysis.

Outputs:
- Printed classification_report
- Confusion matrix heatmap PNG (evaluation/confusion_matrix.png)
- Class distribution chart PNG (evaluation/class_distribution.png)
- CSV of misclassified tickets with predicted vs true label (evaluation/misclassified_tickets.csv)
"""

from pathlib import Path
import sys
import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
import yaml
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import train_test_split

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from preprocessing.clean import clean_text
from preprocessing.mask_pii import mask_pii
from evaluation.results_io import update_results_json


def load_config() -> dict:
    with open(ROOT_DIR / "config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def evaluate_classifier() -> dict:
    cfg = load_config()
    df = pd.read_csv(ROOT_DIR / cfg["paths"]["tickets_csv"])
    df["masked_text"] = df["text"].fillna("").map(mask_pii)
    df["cleaned_text"] = df["masked_text"].map(clean_text)

    _, test_df = train_test_split(
        df,
        test_size=cfg["training"]["test_size"],
        random_state=cfg["training"]["random_state"],
        stratify=df["intent"],
    )

    model = joblib.load(ROOT_DIR / cfg["paths"]["model_path"])
    vectorizer = joblib.load(ROOT_DIR / cfg["paths"]["vectorizer_path"])

    X_test = vectorizer.transform(test_df["cleaned_text"])
    y_true = test_df["intent"].tolist()
    y_pred = model.predict(X_test).tolist()

    if hasattr(model, "predict_proba"):
        confidences = model.predict_proba(X_test).max(axis=1).tolist()
    else:
        confidences = [1.0] * len(y_pred)

    labels = sorted(df["intent"].unique().tolist())

    print("\n" + "=" * 60)
    print("CLASSIFIER EVALUATION REPORT")
    print("=" * 60)
    report_str = classification_report(y_true, y_pred, labels=labels, digits=4)
    report_dict = classification_report(y_true, y_pred, labels=labels, output_dict=True)
    print(report_str)

    eval_dir = ROOT_DIR / cfg["paths"]["evaluation_dir"]
    eval_dir.mkdir(parents=True, exist_ok=True)

    # 1. Confusion Matrix Heatmap
    cm = confusion_matrix(y_true, y_pred, labels=labels)
    plt.figure(figsize=(10, 8))
    sns.heatmap(cm, annot=True, fmt="d", cmap="Blues", xticklabels=labels, yticklabels=labels)
    plt.title("Intent Classifier Confusion Matrix")
    plt.xlabel("Predicted Label")
    plt.ylabel("True Label")
    plt.xticks(rotation=35, ha="right")
    plt.yticks(rotation=0)
    plt.tight_layout()
    cm_path = ROOT_DIR / cfg["paths"]["confusion_matrix_png"]
    plt.savefig(cm_path, dpi=150)
    plt.close()
    print(f"Saved confusion matrix -> {cm_path}")

    # 2. Class Distribution Chart
    counts = df["intent"].value_counts().reindex(labels, fill_value=0)
    plt.figure(figsize=(10, 5))
    ax = sns.barplot(x=counts.index, y=counts.values, hue=counts.index, palette="viridis", legend=False)
    plt.title("Support Ticket Class Distribution")
    plt.xlabel("Intent")
    plt.ylabel("Number of Tickets")
    plt.xticks(rotation=35, ha="right")
    for p in ax.patches:
        ax.annotate(
            f"{int(p.get_height())}",
            (p.get_x() + p.get_width() / 2.0, p.get_height()),
            ha="center",
            va="bottom",
            fontsize=9,
        )
    plt.tight_layout()
    dist_path = ROOT_DIR / cfg["paths"]["class_distribution_png"]
    plt.savefig(dist_path, dpi=150)
    plt.close()
    print(f"Saved class distribution chart -> {dist_path}")

    # 3. Misclassified Tickets CSV
    analysis_df = test_df[["ticket_id", "text", "masked_text", "intent"]].copy()
    analysis_df = analysis_df.rename(columns={"intent": "true_label"})
    analysis_df["predicted_label"] = y_pred
    analysis_df["confidence"] = [round(c, 4) for c in confidences]

    misclassified_df = analysis_df[analysis_df["true_label"] != analysis_df["predicted_label"]]
    mis_path = ROOT_DIR / cfg["paths"]["misclassified_csv"]
    misclassified_df.to_csv(mis_path, index=False)
    print(f"Saved {len(misclassified_df)} misclassified tickets -> {mis_path}")

    # 4. Confidences CSV (test tickets + optional handwritten_tickets.csv)
    conf_rows = pd.DataFrame({
        "ticket_id": test_df["ticket_id"].tolist(),
        "source": "test",
        "true_label": y_true,
        "predicted_label": y_pred,
        "confidence": [round(float(c), 4) for c in confidences],
    })
    handwritten_path = ROOT_DIR / cfg["paths"].get("handwritten_csv", "evaluation/handwritten_tickets.csv")
    if handwritten_path.exists():
        hw_df = pd.read_csv(handwritten_path)
        if "text" in hw_df.columns and len(hw_df) > 0:
            hw_cleaned = hw_df["text"].fillna("").map(lambda t: clean_text(mask_pii(t)))
            X_hw = vectorizer.transform(hw_cleaned)
            hw_pred = model.predict(X_hw).tolist()
            if hasattr(model, "predict_proba"):
                hw_conf = model.predict_proba(X_hw).max(axis=1).tolist()
            else:
                hw_conf = [1.0] * len(hw_pred)
            hw_rows = pd.DataFrame({
                "ticket_id": hw_df["ticket_id"].tolist() if "ticket_id" in hw_df.columns else list(range(1, len(hw_df) + 1)),
                "source": "handwritten",
                "true_label": hw_df["intent"].tolist() if "intent" in hw_df.columns else [""] * len(hw_df),
                "predicted_label": hw_pred,
                "confidence": [round(float(c), 4) for c in hw_conf],
            })
            conf_rows = pd.concat([conf_rows, hw_rows], ignore_index=True)

    conf_path = ROOT_DIR / cfg["paths"].get("confidences_csv", "evaluation/confidences.csv")
    conf_rows.to_csv(conf_path, index=False)
    print(f"Saved {len(conf_rows)} confidence scores -> {conf_path}")

    results_path = update_results_json({
        "classification_report": report_dict,
        "total_test": len(test_df),
        "misclassified_count": len(misclassified_df),
    })
    print(f"Saved classification report -> {results_path}")

    return {
        "total_test": len(test_df),
        "misclassified_count": len(misclassified_df),
        "confusion_matrix_png": str(cm_path),
        "class_distribution_png": str(dist_path),
        "misclassified_csv": str(mis_path),
    }


if __name__ == "__main__":
    evaluate_classifier()

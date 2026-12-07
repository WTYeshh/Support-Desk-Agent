# Support Desk Agent — Architecture & Concepts Explained

This document explains how each component of the **Support Desk Agent** works, why each design choice was made, and how data flows from a raw customer ticket to a grounded draft reply.

---

## 1. End-to-End Pipeline

```text
Raw Customer Ticket
   │
   ▼
[1] PII Masking (preprocessing/mask_pii.py)
   │  Replaces emails, phone numbers, and self-introduced names
   │  with [EMAIL], [PHONE], and [NAME].
   ▼
[2] Text Cleaning (preprocessing/clean.py)
   │  Lowercasing, tokenization, stop-word removal (preserving negations),
   │  and WordNet lemmatization.
   ▼
[3] Intent Classification (models/train.py -> intent_model.pkl)
   │  TF-IDF features -> trained classifier predicts one of 8 intents
   │  plus a probability confidence score.
   │  If confidence < threshold (0.45) -> Flag "Escalate to human".
   ▼
[4] FAQ Retrieval (retrieval/tfidf_retriever.py | embed_retriever.py)
   │  Computes cosine similarity between the ticket and 32 FAQ entries
   │  to return the Top-3 most relevant FAQs.
   ▼
[5] RAG Reply Generation (agent/prompt.py + agent/gemini_client.py)
      Formats the masked ticket, detected intent, and Top-3 FAQs into a
      strictly grounded prompt and calls the Gemini API (with caching & retry).
```

---

## 2. Dataset Design (`data/generate_data.py`)

- **`data/tickets.csv`**: ~1,200 synthetic customer support tickets evenly balanced (~150 per class) across 8 intents:
  - `delivery_status`
  - `refund_request`
  - `password_reset`
  - `billing_issue`
  - `cancel_subscription`
  - `product_info`
  - `account_update`
  - `other`
- **Realistic variation**: Tickets include polite and angry tones, short and multi-sentence queries, common typos (`ordr`, `pasword`, `deliverd`), internet slang (`pls`, `rn`, `thx`), synthetic PII, and ~30 mixed-intent tickets that combine two intents (useful for error analysis).
- **`data/faq.csv`**: 32 curated FAQ entries (4 per intent) with `faq_id`, `intent`, `question`, and `answer`.

---

## 3. Privacy & Text Preprocessing (`preprocessing/`)

- **PII Masking (`mask_pii.py`)**: Before any text is stored, vectorized, or sent to an external LLM, regex patterns replace:
  - Email addresses → `[EMAIL]`
  - Phone numbers (10+ digits, avoiding short order IDs like `#ORD-12345`) → `[PHONE]`
  - Self-introduced names (`"I am Rahul Sharma"`, `"My name is ..."`) → `[NAME]`
- **Text Cleaning (`clean.py`)**:
  - Preserves `[EMAIL]`, `[PHONE]`, `[NAME]` as safe tokens (`pii_email`, `pii_phone`, `pii_name`).
  - Lowercases and strips punctuation.
  - Removes English stop words **except** negations (`not`, `no`, `never`, `nor`, `neither`, `cannot`) because negations carry critical intent in support tickets (e.g., *"not delivered"* vs *"delivered"*).
  - Applies NLTK `WordNetLemmatizer` to normalize inflections (`packages` → `package`).

---

## 4. Intent Classification (`models/train.py`)

We convert cleaned text into numerical vectors using **TF-IDF** (`TfidfVectorizer` with unigrams and bigrams, max 5,000 features) and compare three classic text classifiers on an 80/20 stratified split:

1. **Logistic Regression** (`class_weight='balanced'`)
2. **Linear SVM** (`LinearSVC(class_weight='balanced')` wrapped in `CalibratedClassifierCV` to output calibrated probabilities)
3. **Multinomial Naive Bayes**

The best model by **Macro-F1** is saved to `models/intent_model.pkl` alongside `models/vectorizer.pkl` using `joblib`. Predictions also return a **confidence score** (maximum predicted class probability).

---

## 5. FAQ Retrieval (`retrieval/`)

Two retrieval strategies are implemented and benchmarked:

- **TF-IDF Retriever (`tfidf_retriever.py`)**: Fast lexical matching using TF-IDF + cosine similarity over `question + answer`. Great when exact keywords match.
- **Embedding Retriever (`embed_retriever.py`)**: Uses `sentence-transformers` (`all-MiniLM-L6-v2`) to encode tickets and FAQs into 384-dimensional dense vectors, capturing semantic similarity even when wording differs (e.g., *"money back"* ↔ *"refund"*).

Both are evaluated in `evaluation/evaluate_retrieval.py` using **Top-1** and **Top-3 Hit Rate** (whether the true ticket intent appears in the top-k retrieved FAQs).

---

## 6. Grounded RAG & Safeguards (`agent/`)

- **Prompt Grounding (`prompt.py`)**: Instructs Gemini to answer **only** using the retrieved FAQ context, keep the reply friendly and under 100 words, and escalate to a human agent if the answer is missing.
- **Reliability (`gemini_client.py`)**: Implements SHA-256 prompt caching (`agent/.gemini_cache.json`) to conserve API quota, plus exponential backoff retries.
- **Human-in-the-Loop Escalation (`pipeline.py`)**: If classifier confidence falls below `confidence_threshold` (`0.45` in `config.yaml`), the pipeline skips auto-drafting and flags **"Escalate to human"**.

---

## 7. Evaluation & UI (`evaluation/`, `app/`)

- `evaluation/evaluate_classifier.py` generates a full `classification_report`, `evaluation/confusion_matrix.png`, `evaluation/class_distribution.png`, and `evaluation/misclassified_tickets.csv` for error analysis.
- `app/streamlit_app.py` provides a single-page interactive interface showing the masked ticket, predicted intent + confidence, escalation alert, top-3 FAQs with similarity scores, and the drafted reply.

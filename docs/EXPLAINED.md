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
- **Realistic variation**: Each intent draws from 16 varied templates (very short 2–4 word queries, standard questions, and multi-sentence descriptions) with polite, angry, and rambling tones, filler words (`um`, `basically`, `literally`), common & character-level typos, missing punctuation, mixed casing, internet slang (`pls`, `rn`, `thx`), and synthetic PII.
- **Ambiguous / mixed-intent tickets**: ~15% of the dataset (184 tickets, ~23 per intent) mixes two intents or uses vague phrasing, labeled with its primary intent to stress-test the classifier and retriever.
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

- `evaluation/evaluate_classifier.py` generates a full `classification_report`, `evaluation/confusion_matrix.png`, `evaluation/class_distribution.png`, `evaluation/misclassified_tickets.csv`, and `evaluation/confidences.csv` (including optional `handwritten_tickets.csv` scores) for error analysis and confidence visualization.
- `models/train.py`, `evaluation/evaluate_classifier.py`, and `evaluation/evaluate_retrieval.py` also persist their metrics into `evaluation/results.json` so the UI loads pre-computed benchmarks instantly without retraining.

---

## 8. Streamlit UI & Reviewer Dashboard (`app/streamlit_app.py`)

`app/streamlit_app.py` uses a dark theme (`.streamlit/config.toml`), a card-based **Agent Controls** sidebar (horizontal retriever selector with dynamic captions, Gemini toggle, escalation threshold slider with zone legend, demo quota progress bar, and active model status row), and a six-tab layout (`st.tabs`):

- **Live demo**: Includes 6 one-click example tickets (covering core intents plus an out-of-scope query), card-style output for the masked ticket, predicted intent with confidence progress bar, Top-3 FAQs with scores, drafted reply with a copy button, an `"Escalate to human"` warning banner when confidence is below the threshold, and a live marker on the **Confidence Curve**.
- **How it works**: Visualizes the 5-stage `mask -> clean -> classify -> retrieve -> generate` pipeline.
- **Model results**: Displays the saved model comparison table (highlighting the best model), per-intent classification report, a KDE **Confidence Curve** shaded into three action zones (with 10-bin histogram fallback if spiked at 100%), and the class distribution chart.
- **Retrieval results**: Compares Top-1 and Top-3 hit rates for TF-IDF vs `all-MiniLM-L6-v2` embeddings.
- **Error analysis**: Loads `evaluation/misclassified_tickets.csv` alongside reviewer notes and places `confusion_matrix.png` inside a **"Technical view"** expander.
- **About**: Summarizes the project aim, dataset (1,200 tickets, 32 FAQs, 8 intents), tech stack, limitations, and privacy notice.

---

## 9. Simulated Ticketing System (`ticketing/`, `app/pages_*.py`)

Built on top of the existing `SupportDeskPipeline` without modifying any ML or preprocessing internals:

- **`ticketing/db.py`**: Stdlib `sqlite3` persistence (path from `DB_PATH` env var, default `data/ticketing.db`) for `customers`, `products`, `orders`, `tickets` (storing only `text_masked`), and `ticket_events`.
- **`ticketing/agent_service.py`**: Wraps `SupportDeskPipeline` and returns `masked_text`, `intent`, `confidence`, top-3 `faqs` with scores, `draft_reply`, and `used_gemini`.
- **`ticketing/workflow.py`**: Enforces escalation rules (`confidence >= threshold` -> `Auto-replied`; `< threshold` or optional `escalate_other` -> `Escalated`), `Not helpful` re-escalation (`"customer unhappy"`), manager resolution with label correction + notes (`Resolved`), and step-by-step `ticket_events` journey logging.
- **`ticketing/seed.py`**: Auto-seeds 3 demo customers, 8 cinema/ticket products, 6 mock orders, and 12 real-pipeline tickets on first start.
- **Multi-page navigation (`st.navigation`)**: Role switcher (`Reviewer`, `Customer`, `Manager`) across **Home**, **Shop**, **My orders & tickets**, **Manager dashboard** (optional `MANAGER_PIN`), and **Agent Lab**.

# Support Desk Agent

An end-to-end AI customer support assistant that masks sensitive PII, classifies ticket intent, retrieves relevant FAQ entries, and drafts grounded replies using Google's Gemini API.

---

## Features

- **Synthetic Dataset Generator** (`data/generate_data.py`): Generates 1,200 balanced support tickets across 8 intents (`delivery_status`, `refund_request`, `password_reset`, `billing_issue`, `cancel_subscription`, `product_info`, `account_update`, `other`) with realistic typos, slang, polite/angry tones, PII, and 30 mixed-intent tickets, plus 32 curated FAQ entries (`data/faq.csv`).
- **PII Masking & Cleaning** (`preprocessing/`): Regex masking for emails (`[EMAIL]`), phone numbers (`[PHONE]`), and self-introduced names (`[NAME]`), followed by lowercasing, stop-word removal (preserving negations), and NLTK WordNet lemmatization.
- **Intent Classification** (`models/train.py`): Compares TF-IDF + Logistic Regression (`class_weight='balanced'`), Linear SVM, and Multinomial Naive Bayes, saving the best model and vectorizer with `joblib` and returning confidence scores.
- **Dual FAQ Retrieval** (`retrieval/`): Supports both TF-IDF cosine similarity (`tfidf_retriever.py`) and dense sentence embeddings via `all-MiniLM-L6-v2` (`embed_retriever.py`).
- **Grounded RAG with Gemini** (`agent/`): Uses a strict FAQ-only prompt (`prompt.py`), response caching + retry backoff (`gemini_client.py`), and confidence-based human escalation (`pipeline.py`).
- **Evaluation & Error Analysis** (`evaluation/`): Generates classification reports, confusion matrix heatmap, class distribution chart, misclassified tickets CSV, and Top-1/Top-3 retrieval hit rates.
- **Streamlit Demo** (`app/streamlit_app.py`): Interactive single-page UI displaying masked text, intent + confidence, escalation warning, top-3 FAQs with scores, and drafted reply.

---

## Project Structure

```text
Support-Desk-Agent/
├── agent/
│   ├── gemini_client.py        # Gemini API wrapper with caching & retries
│   ├── pipeline.py             # End-to-end CLI & programmatic pipeline
│   └── prompt.py               # Grounded RAG prompt template
├── app/
│   └── streamlit_app.py        # Single-page Streamlit web app
├── data/
│   ├── generate_data.py        # Synthetic tickets & FAQ generator
│   ├── tickets.csv             # 1,200 generated support tickets
│   └── faq.csv                 # 32 FAQ entries (4 per intent)
├── docs/
│   └── EXPLAINED.md            # Detailed architecture & concept guide
├── evaluation/
│   ├── evaluate_classifier.py  # Metrics, plots, and misclassified CSV
│   ├── evaluate_retrieval.py   # Top-1 / Top-3 retrieval benchmark
│   ├── confusion_matrix.png
│   ├── class_distribution.png
│   └── misclassified_tickets.csv
├── models/
│   ├── train.py                # Model training & comparison script
│   ├── intent_model.pkl
│   └── vectorizer.pkl
├── preprocessing/
│   ├── mask_pii.py             # Regex PII masking ([EMAIL], [PHONE], [NAME])
│   └── clean.py                # Lowercase, tokenize, stopwords, lemmatize
├── retrieval/
│   ├── tfidf_retriever.py      # TF-IDF + cosine similarity retriever
│   └── embed_retriever.py      # Sentence-Transformers (all-MiniLM-L6-v2)
├── tests/
│   └── test_support_desk.py    # Pytest unit & integration tests
├── config.yaml                 # Paths, intents, top_k, model & threshold config
├── requirements.txt
└── .env.example
```

---

## Setup

1. **Clone the repository**
   ```bash
   git clone https://github.com/WTYeshh/Support-Desk-Agent.git
   cd Support-Desk-Agent
   ```

2. **Create and activate a virtual environment**
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   # macOS/Linux:
   source .venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure Gemini API key**
   ```bash
   cp .env.example .env
   # Edit .env and set GEMINI_API_KEY=your_actual_key
   ```

---

## How to Run

1. **Generate synthetic dataset & FAQs**
   ```bash
   python data/generate_data.py
   ```

2. **Train intent classifiers**
   ```bash
   python models/train.py
   ```

3. **Evaluate classifier & retrieval**
   ```bash
   python evaluation/evaluate_classifier.py
   python evaluation/evaluate_retrieval.py
   ```

4. **Run the end-to-end CLI pipeline**
   ```bash
   python agent/pipeline.py "Where is my order? It was due 5 days ago."
   # Or without calling Gemini API:
   python agent/pipeline.py "Where is my order?" --no-llm --retriever embed
   ```

5. **Launch the Streamlit app**
   ```bash
   streamlit run app/streamlit_app.py
   # Or on Windows with .venv:
   npm run dev
   ```

6. **Run tests**
   ```bash
   pytest -v
   ```

7. **Docker & Cloud Deployment**
   See [DEPLOY.md](DEPLOY.md) for `Dockerfile` usage and environment variables (`GEMINI_API_KEY`, `DB_PATH`, `MANAGER_PIN`).

---

## Observed Results (80/20 Stratified Split, n=240 test tickets)

### Intent Classification Comparison

| Model | Accuracy | Macro-F1 | Weighted-F1 |
| :--- | :---: | :---: | :---: |
| **Naive Bayes** | **0.9917** | **0.9917** | **0.9917** |
| Logistic Regression | 0.9875 | 0.9875 | 0.9875 |
| Linear SVM | 0.9792 | 0.9792 | 0.9792 |

### FAQ Retrieval Comparison

| Retriever | Top-1 Hit Rate | Top-3 Hit Rate |
| :--- | :---: | :---: |
| TF-IDF Cosine | 0.7750 | 0.9458 |
| **Embeddings (`all-MiniLM-L6-v2`)** | **0.9125** | **0.9667** |

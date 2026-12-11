# ReelDesk — Support Desk Agent

An end-to-end **AI Customer Support & Cinema Ticketing Platform** built with **React + Vite**, **FastAPI**, **SQLite (WAL)**, **Scikit-Learn**, **Sentence-Transformers**, and **Google Gemini RAG**.

Customers can browse screenings, pick seats, book mock tickets, and raise support queries that run through a 5-stage AI pipeline (`PII Masking → Text Cleaning → Intent Classification → Top-3 FAQ Retrieval → Gemini RAG Reply`) with **confidence-gated human escalation** and a full **Admin Operations Console**.

> **Demo only. Do not enter real personal data.**

---

## Architecture & Workflow

![ReelDesk Workflow Architecture](docs/images/architecture-flow.png)

1. **Client Portal:** Browse fictional screenings, reserve seats on an interactive seat map, receive digital ticket stubs, and raise support queries linked to bookings.
2. **AI Support Pipeline:** Every query is automatically PII-masked (`[EMAIL]`, `[PHONE]`, `[NAME]`), cleaned, classified into 8 intents with a calibrated confidence score, and matched against Top-3 FAQs.
3. **Confidence Gate (`45%` default threshold):**
   - **Confidence ≥ 45%:** AI sends an instant FAQ-grounded Gemini reply (with automatic FAQ fallback if the API key is missing or quota is reached).
   - **Confidence < 45%** (or customer clicks **Not helpful**): Ticket escalates to the **Admin Escalation Inbox**.
4. **Human-in-the-Loop Review:** Admins inspect masked text, confidence gauge, and Top-3 FAQs, optionally correct the intent label, click **Generate Better Reply (Gemini)** to draft a tailored response, preview it, and **Approve, Send Response & Mark Resolved**.

---

## Screenshots

### Client Portal (Movies, Seat Picker & Help Centre)
![ReelDesk Client Portal](docs/images/client-home.jpg)

### Admin Operations Console (Monitor, Confidence Bell Curve & Guardrails)
![ReelDesk Admin Operations Console](docs/images/admin-dashboard.jpg)

---

## Key Features

- **PII Masking & Preprocessing (`preprocessing/`):** Regex masks emails, phone numbers, and names before any model inference or database storage; lowercases, tokenizes, removes stop words (preserving negations), and lemmatizes with NLTK WordNet.
- **Intent Classification (`models/train.py`):** Compares 3 TF-IDF classifiers (`Linear SVM`, `Logistic Regression`, `Multinomial Naive Bayes`) on an 80/20 stratified split (`1,200` tickets across `8` intents) with calibrated probability confidence scores.
- **Dual FAQ Retrieval (`retrieval/`):** Supports fast lexical **TF-IDF Cosine** (`tfidf_retriever.py`) and semantic **Sentence-Transformers `all-MiniLM-L6-v2`** (`embed_retriever.py`) over `32` FAQ entries.
- **Grounded RAG + Prompt Versioning (`agent/`, `web/`):** Uses `gemini-2.5-flash` constrained to the retrieved FAQ context, with retry backoff, prompt-versioned response caching, live prompt editing/rollback in **Agent Studio**, and an interactive **Pipeline Playground**.
- **Security & Role Separation (`web/auth.py`, `web/security.py`):** Separate Client (`user / 1234`) and Admin (`admin / 1234`) logins, scrypt password hashing, signed `SessionMiddleware` cookies, CSRF protection, login throttling, and strict ownership checks.

---

## Evaluation Results

Evaluated on `240` stratified test tickets (`20%` of `1,200` tickets, `30` per intent) and `240` retrieval queries (`evaluation/results.json`):

### Intent Classifier Comparison
| Model | Accuracy | Macro-F1 | Weighted-F1 |
| :--- | :---: | :---: | :---: |
| **Linear SVM (Calibrated, Selected)** | **100.00%** | **100.00%** | **100.00%** |
| Logistic Regression (`balanced`) | 99.17% | 99.17% | 99.17% |
| Multinomial Naive Bayes | 96.25% | 96.26% | 96.26% |

### FAQ Retrieval Comparison
| Retriever | Top-1 Hit Rate | Top-3 Hit Rate |
| :--- | :---: | :---: |
| **Embeddings (`all-MiniLM-L6-v2`)** | **88.75%** | **97.92%** |
| TF-IDF Cosine (`ngram_range=(1, 2)`) | 72.08% | 91.25% |

---

## Project Structure

```text
Support-Desk-Agent/
├── agent/                  # Grounded RAG prompt, Gemini client (cache/retry), CLI pipeline
├── api/                    # Vercel serverless entrypoint (api/index.py -> web.main:app)
├── data/                   # Synthetic dataset generator, tickets.csv (1,200), faq.csv (32)
├── docs/                   # EXPLAINED.md & UI screenshots
├── evaluation/             # Classifier & retrieval evaluation scripts, plots, results.json
├── frontend/               # React + Vite SPA (Client Portal + Admin Console + Agent Studio)
├── models/                 # Training script (train.py), saved intent_model.pkl & vectorizer.pkl
├── preprocessing/          # mask_pii.py & clean.py
├── retrieval/              # tfidf_retriever.py & embed_retriever.py
├── scripts/                # dev.mjs (runs FastAPI + Vite concurrently)
├── tests/                  # Pytest suite (17 unit, workflow, security, and API tests)
├── ticketing/              # SQLite WAL schema, migrations, seeding, workflow rules
├── web/                    # FastAPI backend, auth, security, API routes, services
├── config.yaml             # Paths, intents, thresholds, Gemini & demo presets config
├── DEPLOY.md               # Production, Docker, and Vercel deployment guide
├── Dockerfile              # Container build running uvicorn web.main:app
├── package.json            # Root dev script (`npm run dev`)
├── requirements.txt        # Lightweight production Python dependencies
└── vercel.json             # Vercel build & rewrite rules
```

---

## Quick Start (Local Development)

### 1. Clone & Install
```powershell
git clone https://github.com/WTYeshh/Support-Desk-Agent.git
cd Support-Desk-Agent

# Python virtual environment
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

# Frontend dependencies
npm --prefix frontend install
```

### 2. Configure Environment
Copy `.env.example` to `.env` and add your Gemini API key (optional — without it, the app uses the Top-1 FAQ fallback):
```env
GEMINI_API_KEY=your_google_ai_studio_key
DEMO_MODE=true
```

### 3. Run the Full-Stack App
```powershell
npm run dev
```
- **Frontend (React + Vite):** `http://localhost:5173`
- **Backend (FastAPI):** `http://127.0.0.1:8000`
- **Local Demo Logins:**
  - **Client:** `user` / `1234` (or `client` / `1234`)
  - **Admin:** `admin` / `1234`

---

## Backend & ML Terminal Commands

Verify the ML pipeline, evaluation metrics, and test suite directly from the terminal:

```powershell
# 1. Regenerate synthetic dataset (1,200 tickets + 32 FAQs)
.venv\Scripts\python.exe data/generate_data.py

# 2. Train & compare classifiers (prints per-class report & comparison table)
.venv\Scripts\python.exe models/train.py

# 3. Evaluate saved classifier (confusion matrix, confidence CSV, misclassified CSV)
.venv\Scripts\python.exe evaluation/evaluate_classifier.py

# 4. Benchmark TF-IDF vs. Sentence-Transformer retrieval (Top-1 & Top-3 hit rates)
.venv\Scripts\python.exe evaluation/evaluate_retrieval.py

# 5. Run the 5-stage RAG pipeline from CLI
.venv\Scripts\python.exe agent/pipeline.py --ticket "Hi I am John (john@example.com), where is my ticket?"

# 6. Run the full 17-test pytest suite
.venv\Scripts\python.exe -m pytest -v
```

---

## Deployment

See [DEPLOY.md](DEPLOY.md) for Docker, environment variables, and Vercel deployment instructions.

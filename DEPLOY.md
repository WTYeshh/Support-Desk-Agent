# Deployment Guide (Vercel)

This project uses a **React + Vite** frontend (`frontend/`) and a **FastAPI** Python serverless backend (`api/index.py`), configured via `vercel.json`.

## Environment Variables

Set these in the **Vercel Project Settings → Environment Variables** (or `.env` locally):

| Variable | Required | Default | Description |
| :--- | :---: | :--- | :--- |
| `GEMINI_API_KEY` | Optional | — | Google AI Studio API key for live Gemini replies. Without it, the app uses the top FAQ fallback reply. |
| `DB_PATH` | Optional | `data/ticketing.db` locally, `/tmp/ticketing.db` on Vercel | SQLite database path. |
| `MANAGER_PIN` | Optional | — | Optional PIN protecting the **Manager dashboard**. If unset, no PIN is required. |

## Deploy to Vercel

1. Push the repository to GitHub.
2. Import the repository in [Vercel](https://vercel.com/new).
3. Vercel automatically reads `vercel.json`:
   - Builds `frontend/dist` (`npm --prefix frontend install && npm --prefix frontend run build`).
   - Deploys `api/index.py` as a Python Serverless Function for `/api/*`.
4. Add `GEMINI_API_KEY` (and optionally `MANAGER_PIN`) in Environment Variables and click **Deploy**.

> **Note on ephemeral storage & retriever:**
> - On Vercel, SQLite writes to `/tmp/ticketing.db`, which resets on cold starts/redeploys. The app automatically initializes and reseeds demo data on first request (`ensure_seeded()`).
> - `requirements.txt` omits `torch` and `sentence-transformers` to stay within Vercel's 250 MB serverless bundle limit; the default `tfidf` retriever works out of the box on Vercel.

## Run Locally

```bash
npm --prefix frontend install
npm run dev
```

- **Frontend:** `http://localhost:5173`
- **Backend API:** `http://127.0.0.1:8000`

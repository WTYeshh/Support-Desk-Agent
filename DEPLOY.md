# Deployment Guide

This project runs a **FastAPI + Jinja2 + HTMX + Alpine.js + Tailwind + Chart.js + SQLite (WAL)** web application (`web/main.py`) backed by the Support Desk Agent ML pipeline (`models/`, `retrieval/`, `preprocessing/`, `agent/`, `ticketing/`).

## Environment Variables

Set these in your environment or `.env` (never commit secrets to Git):

| Variable | Required | Default | Description |
| :--- | :---: | :--- | :--- |
| `SECRET_KEY` | Yes (Prod) | Dev fallback | Signing key for `SessionMiddleware` cookies (`>= 16` chars in production). |
| `ADMIN_EMAIL` | Yes (Prod) | `admin@reeldesk.local` | Admin login email created/synced on startup. |
| `ADMIN_PASSWORD` | Yes (Prod) | — | Admin login password (`>= 8` chars, non-default). Refuses to start in `ENV=production` if missing/default. |
| `GEMINI_API_KEY` | Optional | — | Google AI Studio key for Gemini RAG replies. Without it, the app uses the top FAQ fallback reply. |
| `DEMO_MODE` | Optional | `true` | Shows `"Continue as demo client"` on `/login` for a fake client account. |
| `DB_PATH` | Optional | `data/ticketing.db` | Path to the SQLite database file (mount a persistent volume here in Docker). |
| `ENV` | Optional | `development` | Set to `production` to enforce secure cookies and strict startup checks. |

## Run Locally

```bash
# 1. Activate virtual environment
.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements-dev.txt

# 3. Start the web server (auto-migrates & auto-seeds on first start)
uvicorn web.main:app --reload
```

Open `http://127.0.0.1:8000` (health check: `GET /healthz`).

## Run with Docker

```bash
docker build -t reeldesk-support-agent .
docker run -p 8000:8000 \
  -v reeldesk_data:/app/data \
  -e ENV=production \
  -e SECRET_KEY=replace-with-strong-random-secret \
  -e ADMIN_EMAIL=admin@yourdomain.com \
  -e ADMIN_PASSWORD=StrongUniquePassword!99 \
  -e GEMINI_API_KEY=your_key_here \
  -e DB_PATH=data/ticketing.db \
  reeldesk-support-agent
```

## Deploy to Vercel & Connect to `itsyesh.in/diskagent`

1. **Deploy this repo as a Vercel project** (e.g., `diskagent-agent.vercel.app`):
   - `vercel.json` builds `frontend/dist` and routes `/api/*` to `api/index.py` (which exports `web.main:app` and uses `/tmp/ticketing.db`).
   - Add Environment Variables in Vercel Project Settings:
     - `ENV=production`
     - `SECRET_KEY=<random-32-char-secret>`
     - `ADMIN_EMAIL=admin@reeldesk.local`
     - `ADMIN_PASSWORD=<your-strong-password>`
     - `GEMINI_API_KEY=<your-gemini-key>`
     - `DEMO_MODE=true`
2. **Connect to `itsyesh.in/diskagent`:**
   - **Option A (Subdomain — zero path conflicts):** Point CNAME `diskagent.itsyesh.in` to Vercel, and link `https://diskagent.itsyesh.in` from your portfolio's `/diskagent` card or popup modal.
   - **Option B (`itsyesh.in/diskagent` popup/embed):** On your portfolio's `/diskagent` route, render a full-screen iframe/popup pointing to your deployed Vercel URL so clicking it opens the live app seamlessly on `itsyesh.in/diskagent`.
   - Note: Vercel serverless `/tmp` resets on cold starts, and the app automatically recreates and reseeds the SQLite database on first request.

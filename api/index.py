"""Vercel serverless entrypoint for ReelDesk (Support Desk Agent)."""

import os
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# On Vercel serverless, the filesystem is read-only except /tmp
if os.getenv("VERCEL") and not os.getenv("DB_PATH"):
    os.environ["DB_PATH"] = "/tmp/ticketing.db"

from web.main import app, init_app_state  # noqa: E402

if os.getenv("VERCEL"):
    init_app_state()

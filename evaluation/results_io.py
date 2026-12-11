"""Helper to read and atomically update evaluation/results.json."""

import json
from pathlib import Path
import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent


def get_results_path() -> Path:
    with open(ROOT_DIR / "config.yaml", "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    return ROOT_DIR / cfg["paths"].get("results_json", "evaluation/results.json")


def update_results_json(updates: dict) -> Path:
    """Merge `updates` into evaluation/results.json and return the path."""
    path = get_results_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {}
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError):
            data = {}
    data.update(updates)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    return path

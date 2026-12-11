"""Gemini API client with response caching and retry logic."""

import hashlib
import json
import os
import time
from pathlib import Path
import yaml
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


def load_config() -> dict:
    with open(ROOT_DIR / "config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


class GeminiClient:
    """Wrapper around google-genai with local JSON caching and exponential backoff."""

    def __init__(self, model_name: str | None = None, cache_path: str | Path | None = None):
        cfg = load_config()
        self.model_name = model_name or cfg["agent"]["gemini_model"]
        self.max_retries = int(cfg["agent"].get("max_retries", 3))
        self.retry_delay = float(cfg["agent"].get("retry_delay_seconds", 2.0))
        self.cache_path = Path(cache_path) if cache_path else (ROOT_DIR / cfg["paths"]["cache_file"])
        self._cache = self._load_cache()

        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        self.api_key = api_key
        self._client = None
        if api_key and api_key != "your_gemini_api_key_here":
            from google import genai
            self._client = genai.Client(api_key=api_key)

    def _load_cache(self) -> dict[str, str]:
        if self.cache_path.exists():
            try:
                with open(self.cache_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError):
                return {}
        return {}

    def _save_cache(self) -> None:
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.cache_path, "w", encoding="utf-8") as f:
            json.dump(self._cache, f, indent=2)

    @staticmethod
    def _hash_prompt(prompt: str, prompt_version: int | str | None = None) -> str:
        prefix = f"v{prompt_version}:" if prompt_version is not None else ""
        return hashlib.sha256(f"{prefix}{prompt}".encode("utf-8")).hexdigest()

    def generate(self, prompt: str, use_cache: bool = True, prompt_version: int | str | None = None) -> str:
        """Generate a reply from Gemini with caching (keyed by prompt + version) and retries."""
        if prompt_version is None:
            try:
                from agent.prompt import get_active_prompt
                prompt_version, _ = get_active_prompt()
            except Exception:
                prompt_version = 1
        key = self._hash_prompt(prompt, prompt_version=prompt_version)
        if use_cache and key in self._cache:
            return self._cache[key]

        if self._client is None:
            raise RuntimeError(
                "GEMINI_API_KEY is not configured. Add a valid key to .env to enable live Gemini replies."
            )

        last_err = None
        for attempt in range(1, self.max_retries + 1):
            try:
                response = self._client.models.generate_content(
                    model=self.model_name,
                    contents=prompt,
                )
                text = (response.text or "").strip()
                if text:
                    if use_cache:
                        self._cache[key] = text
                        self._save_cache()
                    return text
                raise RuntimeError("Gemini returned an empty response.")
            except Exception as exc:
                last_err = exc
                if attempt < self.max_retries:
                    time.sleep(self.retry_delay * attempt)

        raise RuntimeError(f"Gemini API failed after {self.max_retries} attempts: {last_err}")

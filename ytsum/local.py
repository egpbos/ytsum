"""Local model backend.

Works with any server that exposes an OpenAI-compatible /chat/completions
endpoint: Splash, llama.cpp, Ollama, LM Studio.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from .http import BackendError, post_json
from .prompts import LOCAL_BASE_URL, MAX_TRANSCRIPT_CHARS, SYSTEM_PROMPT, build_user_prompt
from .summary import Summary, parse_summary, truncate


def server_ready(base_url: str) -> bool:
    """Check whether the local server is up. The "auto" backend uses this."""
    try:
        with urllib.request.urlopen(f"{base_url.rstrip('/')}/models", timeout=5) as response:
            return response.status == 200
    except (urllib.error.URLError, OSError):
        return False


def list_models(base_url: str) -> list[str]:
    """Ask the server which models it serves. An empty list when it does not answer."""
    try:
        with urllib.request.urlopen(f"{base_url.rstrip('/')}/models", timeout=5) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError):
        return []
    return [model["id"] for model in data.get("data", []) if model.get("id")]


def discover_model(base_url: str) -> str:
    """The model the server serves. Raises when the server has none."""
    models = list_models(base_url)
    if not models:
        raise BackendError(f"no model at {base_url}. Start the server, or pass --model.")
    return models[0]


def build_payload(
    transcript: str,
    title: str | None = None,
    description: str | None = None,
    model: str | None = None,
    max_chars: int = MAX_TRANSCRIPT_CHARS,
    max_output_tokens: int = 8000,
) -> dict:
    cut, _ = truncate(transcript, max_chars)
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(cut, title, description)},
        ],
        "temperature": 0.2,
        "max_tokens": max_output_tokens,
    }


MAX_OUTPUT_TOKENS_CEILING = 32_000


def generate_text(payload: dict, base_url: str, api_key: str | None = None, timeout: float = 180.0) -> str:
    """Ask the server for an answer.

    A reasoning model spends its token budget thinking before it answers, so a
    short budget comes back empty with finish_reason "length". Double the
    budget and ask again, up to MAX_OUTPUT_TOKENS_CEILING.
    """
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    max_tokens = payload.get("max_tokens", 8000)

    while True:
        data = post_json(url, payload, timeout, headers)
        choices = data.get("choices") or []
        if not choices:
            raise BackendError("the model server returned no answer")

        choice = choices[0]
        content = (choice.get("message") or {}).get("content")
        if content:
            return content.strip()

        if choice.get("finish_reason") != "length" or max_tokens >= MAX_OUTPUT_TOKENS_CEILING:
            raise BackendError(
                f"the model produced no answer ({choice.get('finish_reason', 'unknown')}). Raise --max-tokens or lower --max-chars."
            )

        max_tokens = min(max_tokens * 2, MAX_OUTPUT_TOKENS_CEILING)
        payload["max_tokens"] = max_tokens


def summarize(
    transcript: str,
    title: str | None = None,
    description: str | None = None,
    base_url: str = LOCAL_BASE_URL,
    model: str | None = None,
    api_key: str | None = None,
    max_chars: int = MAX_TRANSCRIPT_CHARS,
    max_output_tokens: int = 8000,
    timeout: float = 180.0,
) -> Summary:
    model = model or discover_model(base_url)
    payload = build_payload(transcript, title, description, model, max_chars, max_output_tokens)
    summary = parse_summary(generate_text(payload, base_url, api_key, timeout), model, "local")
    summary.dropped_chars = truncate(transcript, max_chars)[1]
    return summary

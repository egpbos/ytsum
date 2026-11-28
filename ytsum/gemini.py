"""Gemini backend: one POST to one endpoint."""

from __future__ import annotations

import os
import time

from .http import BackendError, QuotaExceeded, post_json
from .prompts import GEMINI_MODEL, MAX_TRANSCRIPT_CHARS, SYSTEM_PROMPT, build_user_prompt
from .summary import Summary, parse_summary, truncate

API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


def build_payload(
    transcript: str,
    title: str | None = None,
    description: str | None = None,
    max_chars: int = MAX_TRANSCRIPT_CHARS,
    max_output_tokens: int = 1200,
) -> dict:
    cut, _ = truncate(transcript, max_chars)
    return {
        "contents": [{"role": "user", "parts": [{"text": build_user_prompt(cut, title, description)}]}],
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": max_output_tokens},
    }


def generate_text(payload: dict, api_key: str, model: str, timeout: float = 60.0, retries: int = 1) -> str:
    url = f"{API_BASE}/{model}:generateContent?key={api_key}"
    try:
        data = post_json(url, payload, timeout)
    except QuotaExceeded:
        if retries <= 0:
            raise
        time.sleep(30)
        return generate_text(payload, api_key, model, timeout, retries - 1)

    candidates = data.get("candidates") or []
    if not candidates:
        blocked = data.get("promptFeedback", {}).get("blockReason", "no candidate returned")
        raise BackendError(f"Gemini returned no answer: {blocked}")

    candidate = candidates[0]
    text = "".join(
        part["text"] for part in candidate.get("content", {}).get("parts", []) if "text" in part
    ).strip()
    if not text:
        raise BackendError(f"Gemini returned an empty answer ({candidate.get('finishReason', 'unknown')})")
    return text


def summarize(
    transcript: str,
    title: str | None = None,
    description: str | None = None,
    api_key: str | None = None,
    model: str = GEMINI_MODEL,
    max_chars: int = MAX_TRANSCRIPT_CHARS,
    max_output_tokens: int | None = None,
    timeout: float = 60.0,
) -> Summary:
    key = api_key or os.getenv("GEMINI_API_KEY", "")
    if not key:
        raise BackendError("No Gemini key. Set GEMINI_API_KEY, pass --api-key, or use --backend local.")

    payload = build_payload(transcript, title, description, max_chars, max_output_tokens or 1200)
    summary = parse_summary(generate_text(payload, key, model, timeout), model, "gemini")
    summary.dropped_chars = truncate(transcript, max_chars)[1]
    return summary

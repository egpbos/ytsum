"""yt-summarize: transcript in, summary out.

    from ytsum import get_transcript, summarize

    transcript = get_transcript("https://youtu.be/dQw4w9WgXcQ")
    summary = summarize(transcript.text, title="Never Gonna Give You Up", backend="local")
    print(summary.tldr)
"""

import os

from . import gemini, local
from .http import BackendError, QuotaExceeded
from .prompts import DEFAULT_BACKEND, LOCAL_BASE_URL, MAX_TRANSCRIPT_CHARS
from .summary import Summary, split_chunks
from .transcript import (
    Snippet,
    Transcript,
    TranscriptError,
    extract_video_id,
    get_metadata,
    get_transcript,
    read_transcript_file,
)

__version__ = "0.1.0"

BACKENDS = {"gemini": gemini, "local": local}


def resolve_backend(backend: str = DEFAULT_BACKEND, base_url: str = LOCAL_BASE_URL) -> str:
    """Pick a backend. "auto" prefers a running local server, then Gemini."""
    if backend != "auto":
        return backend
    if local.server_ready(base_url):
        return "local"
    return "gemini" if os.getenv("GEMINI_API_KEY") else "local"


def summarize(
    transcript: str,
    title: str | None = None,
    description: str | None = None,
    backend: str = DEFAULT_BACKEND,
    model: str | None = None,
    api_key: str | None = None,
    base_url: str | None = None,
    max_chars: int = MAX_TRANSCRIPT_CHARS,
    max_output_tokens: int | None = None,
    timeout: float | None = None,
    chunk: bool = True,
) -> Summary:
    """Summarize a transcript. Long transcripts are summarized in parts.

    With chunk=True, a transcript longer than max_chars is cut into pieces, each
    piece is summarized, and the parts are combined in a final pass. With
    chunk=False, the middle of the transcript is dropped instead.
    """
    backend = resolve_backend(backend, base_url or LOCAL_BASE_URL)
    if backend not in BACKENDS:
        raise BackendError(f"Unknown backend {backend!r}. Use gemini or local.")

    call = BACKENDS[backend].summarize
    options = {"api_key": api_key, "max_chars": max_chars}
    if model:
        options["model"] = model
    if max_output_tokens is not None:
        options["max_output_tokens"] = max_output_tokens
    if timeout is not None:
        options["timeout"] = timeout
    if backend == "local" and base_url:
        options["base_url"] = base_url

    if not chunk or len(transcript) <= max_chars:
        return call(transcript, title, description, **options)

    parts = split_chunks(transcript, max_chars)
    partials = [call(part, title, description, **options) for part in parts]
    notes = "\n\n".join(
        f"Part {index} of {len(parts)}: {part.tldr}\n" + "\n".join(f"- {point}" for point in part.key_points)
        for index, part in enumerate(partials, 1)
    )
    summary = call(notes, title, description, **options)
    summary.chunks = len(parts)
    return summary


__all__ = [
    "BackendError",
    "QuotaExceeded",
    "Snippet",
    "Summary",
    "Transcript",
    "TranscriptError",
    "extract_video_id",
    "get_metadata",
    "get_transcript",
    "read_transcript_file",
    "resolve_backend",
    "summarize",
]

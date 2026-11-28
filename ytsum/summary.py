"""The model-agnostic part: limits, truncation, chunking, parsing the answer."""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from .prompts import MAX_TRANSCRIPT_CHARS


@dataclass
class Summary:
    tldr: str = ""
    key_points: list[str] = field(default_factory=list)
    topics: list[str] = field(default_factory=list)
    filler: str = ""
    model: str = ""
    backend: str = ""
    dropped_chars: int = 0
    chunks: int = 0

    @property
    def truncated(self) -> bool:
        return self.dropped_chars > 0

    def as_dict(self) -> dict:
        return {
            "tldr": self.tldr,
            "key_points": self.key_points,
            "topics": self.topics,
            "filler": self.filler,
            "model": self.model,
            "backend": self.backend,
            "dropped_chars": self.dropped_chars,
            "chunks": self.chunks,
        }


def truncate(text: str, max_chars: int = MAX_TRANSCRIPT_CHARS) -> tuple[str, int]:
    """Keep the beginning and the end of a too-long transcript.

    Head-only truncation quietly throws away the conclusion, which is usually
    the most informative part of a video. Returns the text and the number of
    characters dropped.
    """
    if not text or len(text) <= max_chars:
        return text, 0

    head = max_chars * 4 // 5
    tail = max_chars - head
    marker = "\n[... middle omitted ...]\n"
    cut = text[:head] + marker + text[-tail:]
    return cut, len(text) - len(cut)


def split_chunks(text: str, chunk_chars: int) -> list[str]:
    """Cut a transcript into pieces, each one ending at a sentence end."""
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_chars, len(text))
        if end < len(text):
            cut = text.rfind(". ", start, end)
            if cut > start:
                end = cut + 2
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        start = end
    return chunks


def parse_summary(text: str, model: str = "", backend: str = "") -> Summary:
    """Read the model's JSON, tolerating stray fences or plain prose."""
    cleaned = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        return Summary(tldr=cleaned, model=model, backend=backend)

    if not isinstance(data, dict):
        return Summary(tldr=cleaned, model=model, backend=backend)

    return Summary(
        tldr=str(data.get("tldr", "")).strip(),
        key_points=[p for p in (str(x).strip() for x in data.get("key_points", [])) if p],
        topics=[t for t in (str(x).strip() for x in data.get("topics", [])) if t],
        filler=str(data.get("filler", "")).strip(),
        model=model,
        backend=backend,
    )

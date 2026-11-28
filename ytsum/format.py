"""Rendering a Transcript + Summary for humans."""

from __future__ import annotations

import json

from .gemini import Summary
from .transcript import Transcript


def _words(text: str) -> int:
    return len(text.split())


def render_text(transcript: Transcript, summary: Summary | None, meta: dict) -> str:
    lines = []
    title = meta.get("title") or transcript.video_id or "transcript"
    channel = meta.get("channel")
    if channel:
        title = f"{title} — {channel}"
    lines.append(title)
    if transcript.video_id:
        lines.append(f"https://www.youtube.com/watch?v={transcript.video_id}")
    lines.append(
        f"transcript: {_words(transcript.text)} words, "
        f"{'auto-generated' if transcript.is_generated else ('pasted' if transcript.source in {'file', 'stdin'} else 'uploaded')}, "
        f"{transcript.language}"
    )

    if summary is None:
        return "\n".join(lines)

    lines.append("")
    lines.append("TL;DR")
    lines.append(summary.tldr)

    if summary.key_points:
        lines.append("")
        lines.append("Key points")
        lines.extend(f"- {point}" for point in summary.key_points)

    if summary.topics:
        lines.append("")
        lines.append("Topics: " + ", ".join(summary.topics))

    if summary.filler:
        lines.append("")
        lines.append(f"Filler: {summary.filler}")

    lines.append("")
    lines.append(f"model: {summary.backend} / {summary.model}")

    if summary.chunks:
        lines.append(f"summarized in {summary.chunks} parts, the whole transcript")
    elif summary.dropped_chars:
        lines.append(f"dropped {summary.dropped_chars:,} characters from the middle of the transcript")

    return "\n".join(lines)


def render_json(transcript: Transcript, summary: Summary | None, meta: dict) -> str:
    return json.dumps(
        {
            "video": meta,
            "transcript": {
                "language": transcript.language,
                "generated": transcript.is_generated,
                "source": transcript.source,
                "chars": len(transcript.text),
            },
            "summary": summary.as_dict() if summary else None,
        },
        indent=2,
    )

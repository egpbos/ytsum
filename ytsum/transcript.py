"""Getting a transcript.

This is the only module that needs a third-party library, and it is kept
separate on purpose: the summarizer in gemini.py takes plain text, so the
core stays portable to places where youtube_transcript_api cannot run (a
browser, a notebook, a Lambda with a different fetcher).
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from youtube_transcript_api import YouTubeTranscriptApi, YouTubeTranscriptApiException

DEFAULT_LANGUAGES = ("en",)
OEMBED_URL = "https://www.youtube.com/oembed"
_USER_AGENT = "yt-summarize/0.1"

_VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


class TranscriptError(RuntimeError):
    """No transcript could be retrieved."""


@dataclass
class Snippet:
    start: float
    duration: float
    text: str


@dataclass
class Transcript:
    video_id: str
    snippets: list[Snippet] = field(default_factory=list)
    language: str = "unknown"
    is_generated: bool = False
    source: str = "youtube_transcript_api"

    @property
    def text(self) -> str:
        return " ".join(s.text for s in self.snippets).strip()

    @property
    def duration_seconds(self) -> float:
        if not self.snippets:
            return 0.0
        last = self.snippets[-1]
        return last.start + last.duration


def extract_video_id(url_or_id: str) -> str:
    """Accept a bare id or any of the URL shapes YouTube uses."""
    value = url_or_id.strip()
    if _VIDEO_ID.match(value):
        return value

    parsed = urlparse(value if "://" in value else f"https://www.youtube.com/watch?v={value}")
    host = parsed.netloc.lower()

    if host in {"youtu.be", "www.youtu.be"}:
        candidate = parsed.path.strip("/")
    elif host in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
        if parsed.path in {"/watch", "/watch/"}:
            candidate = (parse_qs(parsed.query).get("v") or [""])[0]
        else:
            candidate = parsed.path.strip("/").split("/")[-1]
    else:
        candidate = ""

    if "?" in candidate:
        candidate = candidate.split("?")[0]

    if not _VIDEO_ID.match(candidate):
        raise ValueError(f"Could not find a video id in {url_or_id!r}")
    return candidate


def get_metadata(url_or_id: str) -> dict:
    """Title and channel, via the public oEmbed endpoint (no API key)."""
    video_id = extract_video_id(url_or_id)
    url = f"{OEMBED_URL}?url={quote(f'https://www.youtube.com/watch?v={video_id}')}&format=json"
    try:
        with urllib.request.urlopen(
            urllib.request.Request(url, headers={"User-Agent": _USER_AGENT}), timeout=15
        ) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, json.JSONDecodeError):
        return {"video_id": video_id}

    return {
        "video_id": video_id,
        "title": data.get("title", ""),
        "channel": data.get("author_name", ""),
        "url": data.get("url", f"https://www.youtube.com/watch?v={video_id}"),
    }


def get_transcript(
    url_or_id: str,
    languages: tuple[str, ...] = DEFAULT_LANGUAGES,
    fallback_to_ytdlp: bool = True,
) -> Transcript:
    """Fetch a transcript in a preferred language, then in any language."""
    video_id = extract_video_id(url_or_id)
    api = YouTubeTranscriptApi()
    fetched = None
    error = None

    for langs in (list(languages), None):
        try:
            fetched = api.fetch(video_id, languages=langs) if langs else api.fetch(video_id)
            break
        except YouTubeTranscriptApiException as exc:
            error = exc

    if fetched is None:
        if fallback_to_ytdlp:
            fallback = _ytdlp_transcript(video_id, languages)
            if fallback:
                return fallback
        raise TranscriptError(f"No transcript available for {video_id}: {error}")

    return Transcript(
        video_id=video_id,
        snippets=[Snippet(s.start, s.duration, s.text) for s in fetched],
        language=fetched.language,
        is_generated=fetched.is_generated,
    )


def read_transcript_file(path: str | Path) -> Transcript:
    """Summarize a transcript you already have (e.g. one you saved elsewhere)."""
    return _from_plain_text(Path(path).read_text(encoding="utf-8"), source="file")


def read_stdin() -> Transcript:
    """Summarize a transcript piped in from somewhere else."""
    return _from_plain_text(sys.stdin.read(), source="stdin")


def _from_plain_text(text: str, source: str) -> Transcript:
    text = text.strip()
    if not text:
        raise TranscriptError("the transcript you gave me is empty")
    return Transcript(video_id="", snippets=[Snippet(0, 0, text)], language="unknown", source=source)


def _ytdlp_transcript(video_id: str, languages: tuple[str, ...]) -> Transcript | None:
    """Optional fallback: ask yt-dlp for the auto-generated captions."""
    if not _has_ytdlp():
        return None

    lang = ",".join(languages) or "en"
    with tempfile.TemporaryDirectory() as tmp:
        cmd = [
            "yt-dlp",
            "--skip-download",
            "--write-auto-subs",
            "--sub-langs",
            lang,
            "--sub-format",
            "vtt",
            "--output",
            f"{tmp}/%(id)s.vtt",
            "--no-warnings",
            f"https://www.youtube.com/watch?v={video_id}",
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            return None

        if result.returncode != 0:
            return None

        for path in Path(tmp).glob("*.vtt"):
            text = _vtt_to_text(path.read_text(encoding="utf-8", errors="replace"))
            if text:
                return Transcript(
                    video_id=video_id,
                    snippets=[Snippet(0, 0, text)],
                    language=lang.split(",")[0],
                    is_generated=True,
                    source="yt-dlp",
                )
    return None


def _has_ytdlp() -> bool:
    try:
        subprocess.run(["yt-dlp", "--version"], capture_output=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return True


def _vtt_to_text(vtt: str) -> str:
    """Turn a WebVTT caption file into plain text, dropping timestamps and dupes."""
    lines = []
    previous = ""
    for raw in vtt.splitlines():
        line = raw.strip()
        if not line or line.startswith(("WEBVTT", "Kind:", "Language:")) or "-->" in line:
            continue
        line = re.sub(r"<[^>]+>", "", line)
        if line and line != previous:
            lines.append(line)
            previous = line
    return " ".join(lines)

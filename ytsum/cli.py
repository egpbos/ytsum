"""Command line: a URL in, a summary out."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .format import render_json, render_text
from .http import BackendError
from .prompts import DEFAULT_BACKEND, LOCAL_BASE_URL, MAX_TRANSCRIPT_CHARS
from .transcript import (
    TranscriptError,
    get_metadata,
    get_transcript,
    read_stdin,
    read_transcript_file,
)
from . import summarize


def load_dotenv(path: str = ".env") -> None:
    """Minimal .env loader (no dependency, does not overwrite the environment)."""
    file = Path(path)
    if not file.is_file():
        return
    for line in file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="ytsum",
        description="Fetch a YouTube transcript and summarize it with a local model or Gemini.",
        epilog="Examples:\n"
        "  ytsum https://youtu.be/dQw4w9WgXcQ\n"
        "  ytsum dQw4w9WgXcQ --backend local --show-transcript\n"
        "  ytsum --transcript-file talk.txt --title 'Some talk'\n"
        "  ytsum https://youtu.be/dQw4w9WgXcQ --raw-transcript > talk.txt\n",
    )
    parser.add_argument("video", nargs="?", help="YouTube URL or 11-character video id")
    parser.add_argument("--transcript-file", help="summarize this file instead of fetching")
    parser.add_argument("--stdin", action="store_true", help="read the transcript from stdin")
    parser.add_argument("--title", help="override the video title (only with --transcript-file/--stdin)")

    parser.add_argument(
        "--backend",
        choices=("auto", "gemini", "local"),
        default=os.getenv("YTSUM_BACKEND", DEFAULT_BACKEND),
        help="auto picks Gemini when GEMINI_API_KEY is set, otherwise the local model (default: %(default)s)",
    )
    parser.add_argument("--lang", default=os.getenv("YTSUM_LANGUAGES", "en"), help="preferred transcript languages, comma separated (default: en)")
    parser.add_argument("--model", default=os.getenv("YTSUM_MODEL"), help="model name for the chosen backend (default: the model the local server serves)")
    parser.add_argument("--base-url", default=os.getenv("YTSUM_LOCAL_URL", LOCAL_BASE_URL), help="local model server (default: %(default)s)")
    parser.add_argument("--api-key", default=os.getenv("GEMINI_API_KEY", ""), help="Gemini key, or the bearer token for a local server that needs one")
    parser.add_argument("--max-chars", type=int, default=MAX_TRANSCRIPT_CHARS, help="longer transcripts are summarized in parts of this size (default: %(default)s)")
    parser.add_argument("--no-chunk", action="store_true", help="summarize only the start and the end of a very long transcript, instead of every part of it")
    parser.add_argument("--max-tokens", type=int, help="answer length limit (default: 1200 for Gemini, 8000 for a local model)")
    parser.add_argument("--timeout", type=float, help="seconds to wait for the model (default: 60 Gemini, 180 local)")

    parser.add_argument("--no-summary", action="store_true", help="fetch the transcript but do not call a model")
    parser.add_argument("--raw-transcript", action="store_true", help="print the transcript text only, then exit")
    parser.add_argument("--show-transcript", action="store_true", help="append the full transcript to the output")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    parser.add_argument("--save-transcript", metavar="PATH", help="write the transcript to a text file")
    parser.add_argument("--save-summary", metavar="PATH", help="write the summary JSON to a file")

    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    args = parse_args(argv)

    if args.video is None and args.transcript_file is None and not args.stdin:
        print("Give a video URL/id, --transcript-file, or --stdin.", file=sys.stderr)
        return 2

    try:
        if args.transcript_file:
            transcript = read_transcript_file(args.transcript_file)
        elif args.stdin:
            transcript = read_stdin()
        else:
            languages = tuple(code.strip() for code in args.lang.split(",") if code.strip())
            transcript = get_transcript(args.video, languages=languages)

        meta = get_metadata(args.video) if args.video else {"video_id": transcript.video_id}
        if args.title:
            meta["title"] = args.title

        if args.save_transcript:
            Path(args.save_transcript).write_text(transcript.text, encoding="utf-8")
            print(f"saved transcript to {args.save_transcript}", file=sys.stderr)

        if args.raw_transcript:
            print(transcript.text)
            return 0

        summary = None
        if not args.no_summary:
            summary = summarize(
                transcript.text,
                title=meta.get("title"),
                description=meta.get("description"),
                backend=args.backend,
                model=args.model,
                api_key=args.api_key,
                base_url=args.base_url,
                max_chars=args.max_chars,
                max_output_tokens=args.max_tokens,
                timeout=args.timeout,
                chunk=not args.no_chunk,
            )

        if args.save_summary and summary:
            Path(args.save_summary).write_text(render_json(transcript, summary, meta), encoding="utf-8")
            print(f"saved summary to {args.save_summary}", file=sys.stderr)

        if args.json:
            print(render_json(transcript, summary, meta))
        else:
            print(render_text(transcript, summary, meta))
            if args.show_transcript and transcript.text:
                print("\n--- transcript ---\n")
                print(transcript.text)

        return 0

    except TranscriptError as exc:
        print(f"transcript error: {exc}", file=sys.stderr)
        return 1
    except BackendError as exc:
        print(f"model error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())

"""Build the static page for GitHub Pages from the same prompt the CLI uses.

    pixi run web        # writes web/index.html
    pixi run web --open

GitHub Pages serves static files only, so the page cannot call
youtube_transcript_api (YouTube blocks cross-origin requests). The page takes
a transcript pasted in, or fetched through a proxy you control. Everything
else — prompt, payload, parsing — is the code the CLI uses.
"""

from __future__ import annotations

import argparse
import json
import webbrowser
from pathlib import Path

from .prompts import GEMINI_MODEL, LOCAL_BASE_URL, LOCAL_MODEL, MAX_TRANSCRIPT_CHARS, SYSTEM_PROMPT

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "web" / "template.html"
STYLE = ROOT / "web" / "style.css"
SCRIPT = ROOT / "web" / "app.js"


def render() -> str:
    js = (
        SCRIPT.read_text(encoding="utf-8")
        .replace('"__SYSTEM_PROMPT__"', json.dumps(SYSTEM_PROMPT))
        .replace('"__GEMINI_MODEL__"', json.dumps(GEMINI_MODEL))
        .replace('"__LOCAL_MODEL__"', json.dumps(LOCAL_MODEL))
        .replace('"__LOCAL_BASE_URL__"', json.dumps(LOCAL_BASE_URL))
        .replace("__MAX_CHARS__", str(MAX_TRANSCRIPT_CHARS))
    )
    return (
        TEMPLATE.read_text(encoding="utf-8")
        .replace("/* CSS */", STYLE.read_text(encoding="utf-8"))
        .replace("/* JS */", js)
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate the static web page.")
    parser.add_argument("--out", default=str(ROOT / "web" / "index.html"))
    parser.add_argument("--open", action="store_true", help="open the result in a browser")
    args = parser.parse_args(argv)

    out = Path(args.out)
    out.write_text(render(), encoding="utf-8")
    print(f"wrote {out} ({len(out.read_text()):,} chars)")

    if args.open:
        webbrowser.open(f"file://{out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

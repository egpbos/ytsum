# yt-summarize

Give it a YouTube URL, it pulls the transcript and summarizes it: a TL;DR, the
key points, the topics, and one line on how much of the runtime is filler. The
model is your local model server by default, or Gemini if you ask for it.

This is the useful part of [defillyt](../defillyt) — the transcript fetcher and
the model call — extracted into a standalone tool. The feed scraping, the
four-axis scoring and the database are not here.

## Setup

```bash
cp .env.example .env
pixi install
```

## Use it

```bash
pixi run ytsum "https://youtu.be/dQw4w9WgXcQ"
pixi run ytsum dQw4w9WgXcQ --show-transcript
pixi run ytsum "https://youtu.be/dQw4w9WgXcQ" --json
pixi run ytsum "https://youtu.be/dQw4w9WgXcQ" --raw-transcript > talk.txt
pixi run ytsum --transcript-file talk.txt --title "A talk"
cat talk.txt | pixi run ytsum --stdin
```

| flag | what it does |
| --- | --- |
| `--backend auto\|gemini\|local` | which model answers. `auto` uses the local server when it answers |
| `--base-url URL` | address of the local model server |
| `--model NAME` | model name for the chosen back end |
| `--api-key KEY` | Gemini key, or the bearer token a local server needs |
| `--max-tokens N` | answer length limit (1200 Gemini, 3000 local) |
| `--timeout SECONDS` | wait for the model (60 Gemini, 180 local) |
| `--lang en,de` | preferred transcript languages, then any language YouTube has |
| `--max-chars 200000` | longer transcripts are summarized in parts of that size |
| `--no-chunk` | summarize only the first and the last part of a very long transcript |
| `--raw-transcript` | print the transcript only, no summarizing |
| `--no-summary` | fetch the transcript, skip the model |
| `--save-transcript PATH` / `--save-summary PATH` | write the transcript or the JSON summary |
| `--json` | machine-readable output |

If `youtube_transcript_api` cannot get a transcript and `yt-dlp` is on your
PATH, it falls back to yt-dlp auto-captions.

## Long transcripts

A transcript longer than `--max-chars` is cut into parts at sentence boundaries.
The model summarizes each part, then a final call combines the parts into one
summary. The result says `summarized in 3 parts, the whole transcript`.

Use `--no-chunk` to send only the first and the last part instead. The output
then says how many characters were dropped.

The limit is high enough for a three-hour video on the local model, which takes
229,376 input tokens. Raise it with `--max-chars` if you need more.

## Use it as a library

```python
from ytsum import get_transcript, summarize

transcript = get_transcript("https://youtu.be/dQw4w9WgXcQ")
summary = summarize(transcript.text, title="Never Gonna Give You Up", backend="local")
print(summary.tldr, summary.key_points)
```

## How it is laid out

| file | role | needs anything external? |
| --- | --- | --- |
| `ytsum/prompts.py` | the prompt, the model defaults, the length limits | no |
| `ytsum/summary.py` | truncation, chunking, answer parsing | no |
| `ytsum/http.py` | one POST that sends JSON and reads JSON | standard library |
| `ytsum/gemini.py` | Gemini payload and response | no |
| `ytsum/local.py` | chat-completions payload and response | no |
| `ytsum/transcript.py` | URL → video id → transcript text | `youtube_transcript_api` |
| `ytsum/format.py` | render the result for a terminal | no |
| `ytsum/cli.py` | argument parsing and the main loop | no |

The core takes plain text and returns a dataclass, and each back end reaches its
model with one POST. Nothing in `prompts.py`, `summary.py` or `format.py`
touches a filesystem, a database or a server.

## Branches

`pb/web-experiment` holds a single-file browser page that calls the model server
from the page. It works, but a page on another domain cannot read a YouTube
transcript: YouTube sends no CORS headers and captions need a signed poToken, so
you must paste the transcript yourself. That makes the page less useful than the
CLI, and the branch is there in case the idea is worth reviving later.

## Checks

```bash
pixi run test   # no network needed
pixi run lint
```

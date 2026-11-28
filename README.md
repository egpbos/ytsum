# yt-summarize

Give it a YouTube transcript, it returns a TL;DR, the key points, the topics,
and one line on how much of the runtime is filler. The model is your local model
server by default, or Gemini if you ask for it.

This is the useful part of [defillyt](../defillyt) — the transcript fetcher and
the model call — extracted into a standalone tool. The feed scraping, the
four-axis scoring and the database are not here.

There are two front ends: a command line tool and a single HTML page. The page
runs entirely in the browser and talks to your own model server. The CLI fetches
the transcript for you.

## Setup

```bash
cp .env.example .env
pixi install
```

## Command line

```bash
pixi run ytsum "https://youtu.be/dQw4w9WgXcQ"
pixi run ytsum dQw4w9WgXcQ --show-transcript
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

## The web page

```bash
pixi run web --open        # writes web/index.html and opens it
```

The page does everything in the browser:

1. It reads a transcript you paste, or a `.vtt`, `.srt` or `.txt` file you pick.
2. It POSTs that text to the model server you name.
3. It splits long transcripts into parts and combines the parts, in JavaScript.
4. It shows the summary, and gives you Copy as markdown and Download markdown.

Settings stay in `localStorage` on your machine. With the local back end, the
transcript only goes to your own model server.

### Publishing on GitHub Pages

```bash
pixi run pages             # writes index.html at the repository root
git add index.html && git commit -m "Add the web page"
```

Then turn on Pages for the repository (Settings → Pages → source: main branch,
root), and open `https://<your-user>.github.io/yt-summarize/`.

Your model server must accept that page's origin, or the browser blocks the
call. The page prints the exact flag when the connection fails:

| server | flag |
| --- | --- |
| Splash | `--allowed-origin https://<your-user>.github.io` |
| Ollama | `OLLAMA_ORIGINS=https://<your-user>.github.io ollama serve` |
| llama.cpp | `--cors-origins https://<your-user>.github.io` |

### What the page cannot do

It cannot fetch a transcript from YouTube. YouTube sends no CORS headers, and
captions now need a signed poToken, so no browser page on another domain can
read them. Two ways to get the text:

1. Open the video, click More, then Show transcript, and copy the text.
2. Run `pixi run ytsum <url> --raw-transcript > talk.txt` and choose that file
   on the page.

If you use the Gemini back end on a public page, the API key is visible to
anyone who opens it. Put a key you are willing to spend there, or keep the page
for personal use.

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
| `ytsum/web.py` | injects the prompt and the defaults into the page | no |
| `web/` | the page and its JS mirror | a browser |

The prompt, the payload and the JSON parsing live in one place. `pixi run web`
copies them into the page, so the CLI and the browser cannot drift apart.

## Checks

```bash
pixi run test   # no network needed
pixi run lint
```

"""The instruction the model is given, and the defaults for each backend.

Single source of truth: both the CLI and the generated web page read this
module, so the two front ends can never drift apart.
"""

DEFAULT_BACKEND = "auto"
GEMINI_MODEL = "gemini-3.5-flash"
LOCAL_BASE_URL = "http://127.0.0.1:8000/v1"
LOCAL_MODEL = "ISTA-DASLab/Qwen3.8-Flash-Next-GSQ-RCO-GGUF:Q2_0"

MAX_TRANSCRIPT_CHARS = 200_000
MAX_DESCRIPTION_CHARS = 2_000

SYSTEM_PROMPT = """You summarize YouTube videos from their transcripts.

Stay faithful to the transcript: never add facts it does not contain, and do
not pad. If the video is mostly filler, say so plainly.

Return ONLY valid JSON, with no markdown fences:
{
  "tldr": "2-3 sentences on what the video actually says",
  "key_points": ["3-6 substantive points, each a self-contained sentence"],
  "topics": ["2-5 topics the video covers"],
  "filler": "one short sentence on how much of the runtime is padding, ads or repetition; empty string if the transcript is too short to judge"
}"""


def build_user_prompt(
    transcript: str,
    title: str | None = None,
    description: str | None = None,
) -> str:
    """Assemble the text the model actually sees."""
    parts = []
    if title:
        parts.append(f"Title: {title}")
    if description:
        parts.append(f"Description: {description[:MAX_DESCRIPTION_CHARS]}")
    parts.append(f"Transcript:\n{transcript}")
    return "\n".join(parts)

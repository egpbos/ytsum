from ytsum.gemini import build_payload, summarize
from ytsum.http import BackendError
from ytsum.prompts import SYSTEM_PROMPT


def test_gemini_payload_carries_the_prompt_and_the_transcript():
    payload = build_payload("the whole video", title="A video")
    assert payload["systemInstruction"]["parts"][0]["text"] == SYSTEM_PROMPT
    content = payload["contents"][0]["parts"][0]["text"]
    assert "Title: A video" in content
    assert "Transcript:\nthe whole video" in content
    assert payload["generationConfig"]["maxOutputTokens"] == 1200


def test_gemini_needs_a_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    try:
        summarize("some transcript")
    except BackendError as exc:
        assert "GEMINI_API_KEY" in str(exc)
    else:
        raise AssertionError("summarize must fail without a key")

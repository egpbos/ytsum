from ytsum import local, summarize
from ytsum.summary import Summary


def test_long_transcript_is_summarized_in_parts(monkeypatch):
    seen = []

    def fake(text, title=None, description=None, **kwargs):
        seen.append(text)
        return Summary(tldr=f"part {len(seen)}", key_points=["a point"], model="fake", backend="local")

    monkeypatch.setattr(local, "summarize", fake)
    transcript = "sentence number one. " * 5000  # 105,000 characters
    summary = summarize(transcript, backend="local", max_chars=100000)

    assert len(seen) == 3  # two parts, then the combining pass
    assert summary.chunks == 2
    assert summary.dropped_chars == 0
    assert "Part 1 of 2" in seen[2]


def test_short_transcript_needs_one_call(monkeypatch):
    seen = []

    def fake(text, title=None, description=None, **kwargs):
        seen.append(text)
        return Summary(tldr="short", model="fake", backend="local")

    monkeypatch.setattr(local, "summarize", fake)
    summary = summarize("a short one.", backend="local", max_chars=100000)
    assert len(seen) == 1
    assert summary.chunks == 0


def test_no_chunk_sends_only_the_head_and_the_tail(monkeypatch):
    captured = {}

    def fake_generate(payload, base_url, api_key=None, timeout=180.0):
        captured["text"] = payload["messages"][1]["content"]
        return '{"tldr": "cut"}'

    monkeypatch.setattr(local, "generate_text", fake_generate)
    summary = local.summarize("a sentence. " * 10000, max_chars=10000, model="fake")
    assert "[... middle omitted ...]" in captured["text"]
    assert summary.dropped_chars > 0

import pytest

from ytsum import gemini, local
from ytsum.http import BackendError
from ytsum.prompts import SYSTEM_PROMPT


def test_local_payload_is_a_chat_completion_request():
    payload = local.build_payload("the whole video", title="A video", model="m", max_chars=1000)
    assert payload["model"] == "m"
    assert payload["messages"][0] == {"role": "system", "content": SYSTEM_PROMPT}
    assert "Transcript:\nthe whole video" in payload["messages"][1]["content"]
    assert payload["max_tokens"] == 8000


def test_both_back_ends_send_the_same_text():
    gemini_payload = gemini.build_payload("hello there", "A title")
    local_payload = local.build_payload("hello there", "A title", model="m")
    assert gemini_payload["systemInstruction"]["parts"][0]["text"] == local_payload["messages"][0]["content"]
    assert gemini_payload["contents"][0]["parts"][0]["text"] == local_payload["messages"][1]["content"]


def test_a_truncated_answer_is_asked_again_with_a_larger_budget(monkeypatch):
    seen = []

    def fake_post(url, payload, timeout, headers):
        seen.append(payload["max_tokens"])
        if len(seen) == 1:
            return {"choices": [{"message": {"content": None}, "finish_reason": "length"}]}
        return {"choices": [{"message": {"content": "here it is"}}]}

    monkeypatch.setattr(local, "post_json", fake_post)
    assert local.generate_text({"max_tokens": 100}, "http://127.0.0.1:8000/v1") == "here it is"
    assert seen == [100, 200]


def test_a_truncated_answer_stops_at_the_ceiling(monkeypatch):
    monkeypatch.setattr(
        local,
        "post_json",
        lambda url, payload, timeout, headers: {"choices": [{"message": {"content": None}, "finish_reason": "length"}]},
    )
    with pytest.raises(BackendError, match="max-tokens"):
        local.generate_text({"max_tokens": local.MAX_OUTPUT_TOKENS_CEILING}, "http://127.0.0.1:8000/v1")


def test_discover_model_picks_the_first_one(monkeypatch):
    monkeypatch.setattr(local, "list_models", lambda base_url: ["first", "second"])
    assert local.discover_model("http://127.0.0.1:8000/v1") == "first"


def test_discover_model_without_a_model_is_an_error(monkeypatch):
    monkeypatch.setattr(local, "list_models", lambda base_url: [])
    with pytest.raises(BackendError, match="no model"):
        local.discover_model("http://127.0.0.1:8000/v1")


def test_summarize_discovers_the_model_when_none_is_given(monkeypatch):
    asked = []

    def fake_discover(base_url):
        asked.append(base_url)
        return "discovered"

    monkeypatch.setattr(local, "discover_model", fake_discover)
    monkeypatch.setattr(local, "post_json", lambda url, payload, timeout, headers: {"choices": [{"message": {"content": "{}"}}]})
    summary = local.summarize("a sentence.", base_url="http://127.0.0.1:8000/v1")
    assert asked == ["http://127.0.0.1:8000/v1"]
    assert summary.model == "discovered"


def test_summarize_uses_the_model_that_was_given(monkeypatch):
    monkeypatch.setattr(local, "discover_model", lambda base_url: pytest.fail("must not discover"))
    monkeypatch.setattr(local, "post_json", lambda url, payload, timeout, headers: {"choices": [{"message": {"content": "{}"}}]})
    local.summarize("a sentence.", model="explicit")

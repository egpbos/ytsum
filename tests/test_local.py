import pytest

from ytsum import gemini, local
from ytsum.http import BackendError
from ytsum.prompts import LOCAL_MODEL, SYSTEM_PROMPT


def test_local_payload_is_a_chat_completion_request():
    payload = local.build_payload("the whole video", title="A video", max_chars=1000)
    assert payload["model"] == LOCAL_MODEL
    assert payload["messages"][0] == {"role": "system", "content": SYSTEM_PROMPT}
    assert "Transcript:\nthe whole video" in payload["messages"][1]["content"]
    assert payload["max_tokens"] == 3000


def test_both_back_ends_send_the_same_text():
    gemini_payload = gemini.build_payload("hello there", "A title")
    local_payload = local.build_payload("hello there", "A title")
    assert gemini_payload["systemInstruction"]["parts"][0]["text"] == local_payload["messages"][0]["content"]
    assert gemini_payload["contents"][0]["parts"][0]["text"] == local_payload["messages"][1]["content"]


def test_empty_answer_from_the_local_model_is_an_error(monkeypatch):
    monkeypatch.setattr(
        local,
        "post_json",
        lambda url, payload, timeout, headers: {"choices": [{"message": {"content": None}, "finish_reason": "length"}]},
    )
    with pytest.raises(BackendError, match="max-tokens"):
        local.generate_text({}, "http://127.0.0.1:8000/v1")

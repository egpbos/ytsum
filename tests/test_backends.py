import pytest

from ytsum import local, resolve_backend, summarize
from ytsum.http import BackendError


def test_auto_prefers_a_running_local_server(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaTestKey")
    monkeypatch.setattr(local, "server_ready", lambda base_url: True)
    assert resolve_backend() == "local"


def test_auto_uses_gemini_when_no_local_server_is_up(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaTestKey")
    monkeypatch.setattr(local, "server_ready", lambda base_url: False)
    assert resolve_backend() == "gemini"


def test_auto_uses_the_local_model_when_neither_is_available(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(local, "server_ready", lambda base_url: False)
    assert resolve_backend() == "local"


def test_an_explicit_backend_is_used_as_given(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaTestKey")
    monkeypatch.setattr(local, "server_ready", lambda base_url: True)
    assert resolve_backend("gemini") == "gemini"
    assert resolve_backend("local") == "local"


def test_unknown_backend_is_rejected():
    with pytest.raises(BackendError, match="Unknown backend"):
        summarize("a transcript", backend="ollama")

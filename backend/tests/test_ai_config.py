"""The assistant only ever uses the local model; without Ollama there is no fallback (2026-11-16)."""
from app.core.config import Settings, settings


def test_without_ollama_there_is_no_fallback(monkeypatch):
    from app.services import ai
    monkeypatch.setattr(settings, "AI_PROVIDER", "auto")
    monkeypatch.setattr(settings, "OLLAMA_URL", "http://127.0.0.1:1")          # a local assistant is configured
    assert ai.provider() == "ollama"
    monkeypatch.setattr(settings, "OLLAMA_URL", "")
    assert ai.provider() is None


def test_local_model_default_matches_what_the_lab_runs():
    assert Settings(_env_file=None).OLLAMA_MODEL == "qwen2.5:1.5b"

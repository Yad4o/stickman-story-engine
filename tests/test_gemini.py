import base64

import pytest

from storyengine import gemini


def test_classify_free_tier_zero_limit():
    kind, _ = gemini.classify(429, {"error": {"message": "Quota exceeded ... limit: 0, model: gemini-2.5-flash-image"}})
    assert kind == "no_free_quota"


def test_classify_plain_rate_limit_is_retryable():
    assert gemini.classify(429, {"error": {"message": "Too many requests"}})[0] == "rate_limited"


def test_classify_bad_key_and_server():
    assert gemini.classify(400, {"error": {"message": "API key not valid"}})[0] == "invalid_key"
    assert gemini.classify(503, {"error": {"message": "overloaded"}})[0] == "server"
    assert gemini.classify(403, {"error": {"message": "billing required"}})[0] == "no_free_quota"


def test_generate_image_parses_inline_data(monkeypatch):
    png = b"\x89PNGfake"
    body = {"candidates": [{"content": {"parts": [{"text": "ok"}, {"inlineData": {"mimeType": "image/png", "data": base64.b64encode(png).decode()}}]}}]}
    monkeypatch.setattr(gemini, "_post", lambda *a, **k: (200, body))
    assert gemini.generate_image("x", "9:16", api_key="k") == png


def test_generate_image_blocked(monkeypatch):
    monkeypatch.setattr(gemini, "_post", lambda *a, **k: (200, {"promptFeedback": {"blockReason": "SAFETY"}}))
    with pytest.raises(gemini.GeminiError) as e:
        gemini.generate_image("x", "9:16", api_key="k")
    assert e.value.kind == "blocked"


def test_no_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(gemini.GeminiError) as e:
        gemini.generate_image("x", "9:16")
    assert e.value.kind == "no_key"
    assert gemini.check()["ok"] is False


def test_retry_only_transient(monkeypatch):
    monkeypatch.setenv("GEMINI_MIN_INTERVAL", "0")
    monkeypatch.setattr(gemini.time, "sleep", lambda s: None)
    calls = []

    def fake(*a, **k):
        calls.append(1)
        raise gemini.GeminiError("rate_limited", "slow down")

    monkeypatch.setattr(gemini, "generate_image", fake)
    with pytest.raises(gemini.GeminiError):
        gemini.generate_with_retry("x", "9:16", attempts=3)
    assert len(calls) == 3

    calls.clear()
    monkeypatch.setattr(gemini, "generate_image", lambda *a, **k: (calls.append(1), (_ for _ in ()).throw(gemini.GeminiError("no_free_quota", "nope")))[1])
    with pytest.raises(gemini.GeminiError):
        gemini.generate_with_retry("x", "9:16", attempts=3)
    assert len(calls) == 1

import io

from PIL import Image

from storyengine import backgrounds, gemini
from storyengine.story import load_story

STORY = {"locations": {"a": "a room", "b": "a street"}, "shots": [{"text": "x", "location": "a"}, {"text": "y", "location": "b"}]}


import pytest


@pytest.fixture(autouse=True)
def _keys(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)


def _png():
    buf = io.BytesIO()
    Image.new("RGB", (64, 112), (10, 20, 30)).save(buf, "PNG")
    return buf.getvalue()


def test_quota_failure_falls_back_and_stops_calling_gemini(tmp_path, monkeypatch):
    calls = []

    def boom(*a, **k):
        calls.append(1)
        raise gemini.GeminiError("no_free_quota", "limit: 0")

    monkeypatch.setattr(gemini, "generate_with_retry", boom)
    res = backgrounds.ensure_backgrounds(load_story(STORY), (108, 192), "gemini", tmp_path, log=lambda *_: None)
    assert {v["source"] for v in res.values()} == {"placeholder"}
    assert len(calls) == 1                       # gave up after the first quota error


def test_success_is_cached_and_not_regenerated(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(gemini, "generate_with_retry", lambda *a, **k: (calls.append(1), _png())[1])
    story = load_story(STORY)
    first = backgrounds.ensure_backgrounds(story, (108, 192), "gemini", tmp_path, log=lambda *_: None)
    second = backgrounds.ensure_backgrounds(story, (108, 192), "gemini", tmp_path, log=lambda *_: None)
    assert len(calls) == 2                       # one per location, only on the first run
    assert {v["source"] for v in first.values()} == {"gemini"}
    assert {v["source"] for v in second.values()} == {"cache"}


def test_transient_failure_only_affects_that_location(tmp_path, monkeypatch):
    seq = iter([gemini.GeminiError("server", "boom"), _png()])

    def fake(*a, **k):
        v = next(seq)
        if isinstance(v, Exception):
            raise v
        return v

    monkeypatch.setattr(gemini, "generate_with_retry", fake)
    res = backgrounds.ensure_backgrounds(load_story(STORY), (108, 192), "gemini", tmp_path, log=lambda *_: None)
    assert res["a"]["source"] == "placeholder" and res["b"]["source"] == "gemini"


def test_auto_uses_cloudflare_then_falls_back_to_gemini(tmp_path, monkeypatch):
    from storyengine import cloudflare
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "t")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "a")
    cf_calls, gm_calls = [], []

    def cf(*a, **k):
        cf_calls.append(1)
        raise gemini.ImageError("no_free_quota", "daily allocation used")

    monkeypatch.setattr(cloudflare, "generate_with_retry", cf)
    monkeypatch.setattr(gemini, "generate_with_retry", lambda *a, **k: (gm_calls.append(1), _png())[1])
    res = backgrounds.ensure_backgrounds(load_story(STORY), (108, 192), "auto", tmp_path, log=lambda *_: None)
    assert len(cf_calls) == 1                      # disabled after first fatal error
    assert len(gm_calls) == 2
    assert {v["source"] for v in res.values()} == {"gemini"}


def test_auto_without_any_credentials_uses_placeholders(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    res = backgrounds.ensure_backgrounds(load_story(STORY), (108, 192), "auto", tmp_path, log=lambda *_: None)
    assert {v["source"] for v in res.values()} == {"placeholder"}


def test_square_image_is_cropped_to_vertical():
    img = Image.new("RGB", (1024, 1024))
    out = backgrounds.crop_to_aspect(img, "9:16")
    assert out.size == (576, 1024)
    assert backgrounds.crop_to_aspect(Image.new("RGB", (1024, 1024)), "16:9").size == (1024, 576)

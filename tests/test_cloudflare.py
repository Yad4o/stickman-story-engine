import base64

import pytest

from storyengine import cloudflare
from storyengine.imageerrors import ImageError


def test_parses_rest_result_image(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "t")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "acc")
    seen = {}

    def fake(url, payload, token, timeout):
        seen.update(url=url, payload=payload, token=token)
        return 200, {"result": {"image": base64.b64encode(b"JPEGDATA").decode()}, "success": True, "errors": []}

    monkeypatch.setattr(cloudflare, "_post", fake)
    assert cloudflare.generate_image("a room", "9:16") == b"JPEGDATA"
    assert "/accounts/acc/ai/run/@cf/black-forest-labs/flux-1-schnell" in seen["url"]
    assert seen["payload"]["steps"] == 4 and "width" not in seen["payload"]   # flux has no size params


def test_sdxl_models_get_vertical_size(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "t")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "acc")
    seen = {}
    monkeypatch.setattr(cloudflare, "_post", lambda u, p, t, to: (seen.update(p=p), (200, {"result": {"image": "QQ=="}}))[1])
    cloudflare.generate_image("x", "9:16", model="@cf/bytedance/stable-diffusion-xl-lightning")
    assert (seen["p"]["width"], seen["p"]["height"]) == (576, 1024)


def test_missing_credentials(monkeypatch):
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    with pytest.raises(ImageError) as e:
        cloudflare.generate_image("x", "9:16")
    assert e.value.kind == "no_key" and cloudflare.check()["ok"] is False


def test_classify():
    assert cloudflare.classify(401, {"errors": [{"code": 10000, "message": "Authentication error"}]})[0] == "invalid_key"
    assert cloudflare.classify(429, {"errors": [{"code": 3040, "message": "slow down"}]})[0] == "rate_limited"
    assert cloudflare.classify(400, {"errors": [{"code": 4006, "message": "you have used up your daily free allocation of 10,000 neurons"}]})[0] == "no_free_quota"
    assert cloudflare.classify(503, {"errors": []})[0] == "server"

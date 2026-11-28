"""Cloudflare Workers AI image client (REST). Free daily allowance, no card needed to start.

Docs: https://developers.cloudflare.com/workers-ai/models/flux-1-schnell
FLUX.1 schnell accepts only prompt / steps / seed (no width/height), so it returns a square image;
backgrounds.py crops it to the video aspect.
"""
from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.request

from .imageerrors import ImageError

DEFAULT_MODEL = "@cf/black-forest-labs/flux-1-schnell"
ENDPOINT = "https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}"

_last_call = 0.0


def has_credentials() -> bool:
    return bool(os.environ.get("CLOUDFLARE_API_TOKEN") and os.environ.get("CLOUDFLARE_ACCOUNT_ID"))


def classify(status: int, body: dict) -> tuple[str, str]:
    errs = body.get("errors") if isinstance(body, dict) else None
    msg = "; ".join(f"{e.get('code')}: {e.get('message')}" for e in errs) if errs else json.dumps(body)[:300]
    low = msg.lower()
    if "daily free allocation" in low or "neurons" in low and "used" in low:
        return "no_free_quota", msg
    if status in (401, 403):
        return "invalid_key", msg
    if status == 429:
        return "rate_limited", msg
    if status >= 500:
        return "server", msg
    return "other", msg


def _post(url: str, payload: dict, token: str, timeout: int) -> tuple[int, dict]:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(), method="POST",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(raw)
        except json.JSONDecodeError:
            return e.code, {"errors": [{"code": e.code, "message": raw[:300]}]}
    except (urllib.error.URLError, TimeoutError) as e:
        raise ImageError("server", f"network error: {e}") from e


def generate_image(prompt: str, aspect: str, *, model: str | None = None, timeout: int = 120) -> bytes:
    token = os.environ.get("CLOUDFLARE_API_TOKEN")
    account = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    if not token or not account:
        raise ImageError("no_key", "CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID must both be set (put them in .env)")
    model = model or os.environ.get("CLOUDFLARE_IMAGE_MODEL") or DEFAULT_MODEL
    payload: dict = {"prompt": prompt[:2000]}
    if "flux" in model:
        payload["steps"] = int(os.environ.get("CLOUDFLARE_STEPS", "4"))
    else:                                           # e.g. stable-diffusion-xl-lightning: supports size
        w, h = (576, 1024) if aspect == "9:16" else (1024, 576)
        payload.update(width=w, height=h)
    status, body = _post(ENDPOINT.format(account=account, model=model), payload, token, timeout)
    if status != 200 or body.get("success") is False:
        kind, msg = classify(status, body)
        raise ImageError(kind, f"HTTP {status}: {msg}", status)
    result = body.get("result", body)
    data = result.get("image") if isinstance(result, dict) else None
    if not data:
        raise ImageError("other", "response had no image field")
    return base64.b64decode(data)


def generate_with_retry(prompt: str, aspect: str, *, attempts: int = 3, **kw) -> bytes:
    global _last_call
    gap = float(os.environ.get("CLOUDFLARE_MIN_INTERVAL", "1.0"))
    delay = 5.0
    for attempt in range(1, attempts + 1):
        wait = gap - (time.monotonic() - _last_call)
        if wait > 0:
            time.sleep(wait)
        _last_call = time.monotonic()
        try:
            return generate_image(prompt, aspect, **kw)
        except ImageError as e:
            if e.kind not in ("rate_limited", "server") or attempt == attempts:
                raise
            time.sleep(delay)
            delay *= 2
    raise ImageError("other", "unreachable")


def check() -> dict:
    try:
        data = generate_image("A dark empty school bus interior at night, painterly, no people", "9:16")
    except ImageError as e:
        verdicts = {
            "no_key": "Missing credentials. Add CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID to .env",
            "invalid_key": "Cloudflare rejected the token. Re-create it with the Workers AI permission and check the account ID.",
            "no_free_quota": "Today's free allowance is used up. It resets daily; or add a paid Workers plan.",
            "rate_limited": "Rate limited right now. Wait a minute and retry.",
            "server": "Network/server error. Try again.",
        }
        return {"ok": False, "kind": e.kind, "verdict": verdicts.get(e.kind, "Unexpected error"), "detail": str(e)}
    return {"ok": True, "kind": "ok", "verdict": "Cloudflare image generation works.", "bytes": len(data)}

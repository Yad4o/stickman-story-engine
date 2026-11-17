"""Tiny Gemini image client (REST, no SDK). Used only to make one background per location."""
from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.request

DEFAULT_MODEL = "gemini-2.5-flash-image"
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

_last_call = 0.0


class GeminiError(RuntimeError):
    """kind: no_key | invalid_key | no_free_quota | rate_limited | blocked | server | other"""

    def __init__(self, kind: str, message: str, status: int | None = None):
        super().__init__(message)
        self.kind = kind
        self.status = status


def classify(status: int, body: dict | str) -> tuple[str, str]:
    msg = ""
    if isinstance(body, dict):
        msg = str(body.get("error", {}).get("message", "")) or json.dumps(body)[:300]
    else:
        msg = str(body)[:300]
    low = msg.lower()
    if status in (400, 401) and ("api key" in low or "api_key" in low):
        return "invalid_key", msg
    if status == 403:
        return "no_free_quota", msg          # permission / billing required for this model
    if status == 429:
        if "limit: 0" in low or "free_tier" in low or "billing" in low:
            return "no_free_quota", msg
        return "rate_limited", msg
    if status >= 500:
        return "server", msg
    return "other", msg


def _post(url: str, payload: dict, api_key: str, timeout: int) -> tuple[int, dict]:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(), method="POST",
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(raw)
        except json.JSONDecodeError:
            return e.code, {"error": {"message": raw[:300]}}
    except (urllib.error.URLError, TimeoutError) as e:
        raise GeminiError("server", f"network error: {e}") from e


def generate_image(prompt: str, aspect: str, *, api_key: str | None = None,
                   model: str | None = None, timeout: int = 120) -> bytes:
    """One attempt. Returns image bytes or raises GeminiError."""
    key = api_key or os.environ.get("GEMINI_API_KEY")
    if not key:
        raise GeminiError("no_key", "GEMINI_API_KEY is not set (put it in .env)")
    model = model or os.environ.get("GEMINI_IMAGE_MODEL") or DEFAULT_MODEL
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": aspect}},
    }
    status, body = _post(ENDPOINT.format(model=model), payload, key, timeout)
    if status != 200:
        kind, msg = classify(status, body)
        raise GeminiError(kind, f"HTTP {status}: {msg}", status)
    for cand in body.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            inline = part.get("inlineData") or part.get("inline_data")
            if inline and inline.get("data"):
                return base64.b64decode(inline["data"])
    reason = body.get("promptFeedback", {}).get("blockReason") or (
        body.get("candidates", [{}])[0].get("finishReason") if body.get("candidates") else None)
    raise GeminiError("blocked", f"no image in response (reason: {reason})")


def generate_with_retry(prompt: str, aspect: str, *, attempts: int = 3, **kw) -> bytes:
    """Pace calls (free tier is ~10 requests/minute) and retry transient errors only."""
    global _last_call
    gap = float(os.environ.get("GEMINI_MIN_INTERVAL", "6.5"))
    delay = 8.0
    for attempt in range(1, attempts + 1):
        wait = gap - (time.monotonic() - _last_call)
        if wait > 0:
            time.sleep(wait)
        _last_call = time.monotonic()
        try:
            return generate_image(prompt, aspect, **kw)
        except GeminiError as e:
            if e.kind not in ("rate_limited", "server") or attempt == attempts:
                raise
            time.sleep(delay)
            delay *= 2
    raise GeminiError("other", "unreachable")


def check() -> dict:
    """Make one real call and say plainly whether this key can generate images."""
    try:
        data = generate_image("A dark empty school bus interior at night, painterly, no people", "9:16")
    except GeminiError as e:
        verdicts = {
            "no_key": "No key found. Add GEMINI_API_KEY=... to .env",
            "invalid_key": "The key was rejected. Create a new one in Google AI Studio.",
            "no_free_quota": "This key/model has NO free image quota (billing needed) - use --bg library or placeholder, or enable billing.",
            "rate_limited": "Rate limited right now. The free tier exists but you hit the per-minute limit; wait a minute and retry.",
            "blocked": "The request was blocked by safety filters.",
            "server": "Google server/network error. Try again.",
        }
        return {"ok": False, "kind": e.kind, "verdict": verdicts.get(e.kind, "Unexpected error"), "detail": str(e)}
    return {"ok": True, "kind": "ok", "verdict": "Free image generation works with this key.", "bytes": len(data)}

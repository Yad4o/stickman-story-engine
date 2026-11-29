"""ElevenLabs text-to-speech client (stdlib only). Expressive narration with Eleven v3 audio tags.

Key comes from ELEVENLABS_API_KEY (.env). Docs: https://elevenlabs.io/docs/api-reference/text-to-speech
Eleven v3 reads inline tags such as [whispers] [sighs] [nervous] [short pause]; older models do not.
"""
from __future__ import annotations

import base64
import json
import os
import re
import time
import urllib.error
import urllib.request

API = "https://api.elevenlabs.io"
DEFAULT_MODEL = "eleven_v3"
DEFAULT_VOICE = "nPczCjzI2devNBz1zQrb"      # "Brian", a premade narration voice (override with ELEVENLABS_VOICE_ID)
TAG_RE = re.compile(r"\[[^\[\]]*\]")


class ElevenError(RuntimeError):
    """kind: no_key | invalid_key | no_quota | voice_not_found | bad_request | rate_limited | server | other"""

    def __init__(self, kind: str, message: str, status: int | None = None):
        super().__init__(message)
        self.kind = kind
        self.status = status


def api_key() -> str:
    return os.environ.get("ELEVENLABS_API_KEY", "").strip()


def available() -> bool:
    return bool(api_key())


def model_id() -> str:
    return os.environ.get("ELEVENLABS_MODEL", "").strip() or DEFAULT_MODEL


def supports_tags(model: str) -> bool:
    return model.startswith("eleven_v3")


def _classify(status: int, body: str) -> tuple[str, str]:
    low = body.lower()
    if status == 402 or "quota_exceeded" in low or ("quota" in low and status in (400, 401, 403)):
        return "no_quota", body                     # ElevenLabs reports "out of credits" with HTTP 401
    if status == 401:
        return "invalid_key", body
    if status == 404 or "voice_not_found" in low:
        return "voice_not_found", body
    if status in (400, 422):
        return "bad_request", body
    if status == 429:
        return "rate_limited", body
    if status >= 500:
        return "server", body
    return "other", body


def _request(method: str, path: str, body: dict | None = None, accept: str = "application/json", tries: int = 4) -> bytes:
    key = api_key()
    if not key:
        raise ElevenError("no_key", "ELEVENLABS_API_KEY is not set (put it in .env)")
    data = json.dumps(body).encode() if body is not None else None
    for attempt in range(tries):
        req = urllib.request.Request(API + path, data=data, method=method, headers={
            "xi-api-key": key, "Content-Type": "application/json", "Accept": accept})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            text = e.read().decode("utf-8", "replace")[:500]
            kind, msg = _classify(e.code, text)
            if kind in ("rate_limited", "server") and attempt < tries - 1:
                time.sleep(2 * (attempt + 1))
                continue
            raise ElevenError(kind, f"HTTP {e.code}: {msg}", e.code) from None
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt < tries - 1:
                time.sleep(2)
                continue
            raise ElevenError("server", f"ElevenLabs unreachable: {e}") from None
    raise ElevenError("other", "unreachable")


def list_voices() -> list[dict]:
    return json.loads(_request("GET", "/v1/voices"))["voices"]


def subscription() -> dict:
    return json.loads(_request("GET", "/v1/user/subscription"))


_voice_cache: dict[str, str] = {}


def resolve_voice(name_or_id: str) -> str:
    """Accept a voice id or a (case-insensitive) voice name from the account."""
    if re.fullmatch(r"[A-Za-z0-9]{20}", name_or_id):
        return name_or_id
    if not _voice_cache:
        for v in list_voices():
            _voice_cache.setdefault(v["name"].lower(), v["voice_id"])
            _voice_cache.setdefault(v["name"].split(" ")[0].lower(), v["voice_id"])
    key = name_or_id.lower()
    if key not in _voice_cache:
        raise ElevenError("voice_not_found", f"voice {name_or_id!r} not found on your account. Run: python -m storyengine voices")
    return _voice_cache[key]


def voice_settings(model: str) -> dict:
    if supports_tags(model):
        # v3 snaps stability to Creative (0.0) / Natural (0.5) / Robust (1.0). Natural keeps tags reliable.
        return {"stability": float(os.environ.get("ELEVENLABS_STABILITY", "0.5"))}
    return {"stability": 0.40, "similarity_boost": 0.75, "style": 0.40, "use_speaker_boost": True}


def words_from_alignment(al: dict) -> list[tuple[str, float, float]]:
    """Character timings -> word timings, skipping [audio tags]."""
    chars = al.get("characters", [])
    starts = al.get("character_start_times_seconds", [])
    ends = al.get("character_end_times_seconds", [])
    words, cur, a, b, depth = [], "", None, None, 0
    for ch, s, e in zip(chars, starts, ends):
        if ch == "[":
            depth += 1
            continue
        if ch == "]":
            depth = max(0, depth - 1)
            continue
        if depth:
            continue
        if ch.isspace():
            if cur:
                words.append((cur, a, b))
            cur, a = "", None
            continue
        if a is None:
            a = s
        cur += ch
        b = e
    if cur:
        words.append((cur, a, b))
    return [w for w in words if any(c.isalnum() for c in w[0])]


def tts(text: str, voice_id: str, model: str | None = None) -> tuple[bytes, list[tuple[str, float, float]] | None]:
    """-> (mp3 bytes, word timings or None if the endpoint gave no alignment)."""
    model = model or model_id()
    body = {"text": text, "model_id": model, "voice_settings": voice_settings(model)}
    fmt = "?output_format=mp3_44100_128"
    try:
        r = json.loads(_request("POST", f"/v1/text-to-speech/{voice_id}/with-timestamps{fmt}", body))
        audio = base64.b64decode(r["audio_base64"])
        al = r.get("alignment") or r.get("normalized_alignment")
        return audio, (words_from_alignment(al) if al else None)
    except ElevenError as e:
        if e.kind != "bad_request":
            raise
    # some models/plans reject the timestamps endpoint: fall back to plain audio, timings get estimated
    return _request("POST", f"/v1/text-to-speech/{voice_id}{fmt}", body, accept="audio/mpeg"), None

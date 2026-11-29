"""Narration: one audio clip per shot plus word timings (for captions).

elevenlabs = realistic storytelling voice (Eleven v3 audio tags: [whispers], [sighs], [short pause] ...).
edge       = free Microsoft Edge TTS (robotic but free). Hindi: hi-IN voices; Hinglish in Latin script: an en-IN voice.
silent     = no sound, durations estimated from word count. For tests and layout checks only.
auto       = elevenlabs if ELEVENLABS_API_KEY is set (and working), otherwise edge.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import subprocess
import os
import wave
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from . import elevenlabs
from .story import DELIVERIES, Story, strip_tags

VOICES = {"hi": "hi-IN-MadhurNeural", "en": "en-US-GuyNeural"}


class VoiceError(RuntimeError):
    pass


@dataclass
class Spoken:
    path: Path
    duration: float
    words: list[tuple[str, float, float]]      # (word, start, end) seconds from clip start


def estimate_words(text: str, duration: float) -> list[tuple[str, float, float]]:
    toks = text.split()
    if not toks:
        return []
    weights = [len(t) + 1 for t in toks]
    total = sum(weights)
    out, t = [], 0.0
    for tok, w in zip(toks, weights):
        span = duration * w / total
        out.append((tok, t, t + span))
        t += span
    return out


def probe_duration(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError as e:
        raise VoiceError(f"could not read duration of {path}: {r.stderr.strip()}") from e


def _silent_clip(text: str, out: Path) -> Spoken:
    n = max(1, len(text.split()))
    dur = max(1.0, 0.36 * n + 0.3)
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(22050)
        w.writeframes(b"\x00\x00" * int(22050 * dur))
    return Spoken(out, dur, estimate_words(text, dur))


async def _edge_clip(text: str, voice: str, rate: str, out: Path) -> Spoken:
    import edge_tts
    try:
        comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    except TypeError:                                  # older edge-tts without `boundary`
        comm = edge_tts.Communicate(text, voice, rate=rate)
    words: list[tuple[str, float, float]] = []
    try:
        with open(out, "wb") as fh:
            async for chunk in comm.stream():
                if chunk["type"] == "audio":
                    fh.write(chunk["data"])
                elif chunk["type"] == "WordBoundary":
                    s = chunk["offset"] / 1e7
                    words.append((chunk["text"], s, s + chunk["duration"] / 1e7))
    except Exception as e:                              # network / service errors
        raise VoiceError(f"Edge TTS failed for voice {voice}: {e}") from e
    if out.stat().st_size == 0:
        raise VoiceError(f"Edge TTS returned no audio for voice {voice}")
    dur = probe_duration(out)
    return Spoken(out, dur, words or estimate_words(text, dur))


async def _edge_all(jobs: list[tuple[str, str, str, Path]]) -> list[Spoken]:
    sem = asyncio.Semaphore(4)

    async def one(j):
        async with sem:
            return await _edge_clip(*j)

    return await asyncio.gather(*(one(j) for j in jobs))


def fit_words(aligned, text: str, duration: float) -> list[tuple[str, float, float]]:
    """Give the caption words (clean text) timings taken from the voice's own alignment."""
    toks = text.split()
    if not toks:
        return []
    if not aligned:
        return estimate_words(text, duration)
    if len(aligned) == len(toks):
        return [(t, a[1], a[2]) for t, a in zip(toks, aligned)]
    start, end = aligned[0][1], aligned[-1][2]          # same span, words spread by length
    return [(w, s + start, e + start) for w, s, e in estimate_words(text, max(0.1, end - start))]


def _eleven_speech(shot, model: str) -> str:
    text = shot.speech
    if not elevenlabs.supports_tags(model):
        return strip_tags(text)
    if shot.delivery and not text.lstrip().startswith("["):
        text = f"{DELIVERIES[shot.delivery]} {text}"
    return text


def _eleven_voice_id(story: Story) -> str:
    lang = story.language.upper()
    name = story.eleven_voice or os.environ.get(f"ELEVENLABS_VOICE_{lang}") or os.environ.get("ELEVENLABS_VOICE_ID") \
        or elevenlabs.DEFAULT_VOICE
    return elevenlabs.resolve_voice(name)


def _eleven_all(story: Story, vdir: Path, log) -> list[Spoken]:
    model = elevenlabs.model_id()
    try:
        vid = _eleven_voice_id(story)
    except elevenlabs.ElevenError as e:
        raise VoiceError(f"ElevenLabs: {e}") from e
    spoken: list[Spoken | None] = [None] * len(story.shots)
    todo = []
    for i, shot in enumerate(story.shots):
        speech = _eleven_speech(shot, model)
        h = hashlib.sha1(f"el|{model}|{vid}|{elevenlabs.voice_settings(model)}|{speech}".encode()).hexdigest()[:12]
        mp3, meta = vdir / f"{h}.mp3", vdir / f"{h}.json"
        if mp3.exists() and meta.exists():
            d = json.loads(meta.read_text(encoding="utf-8"))
            spoken[i] = Spoken(mp3, d["duration"], fit_words(d.get("aligned"), shot.text, d["duration"]))
        else:
            todo.append((i, speech, mp3, meta))
    if todo:
        log(f"  [voice] ElevenLabs {model}: generating {len(todo)} clip(s), {sum(len(t[1]) for t in todo)} characters")

        def one(job):
            i, speech, mp3, meta = job
            audio, aligned = elevenlabs.tts(speech, vid, model)
            mp3.write_bytes(audio)
            dur = probe_duration(mp3)
            meta.write_text(json.dumps({"duration": dur, "aligned": aligned}), encoding="utf-8")
            return i, Spoken(mp3, dur, fit_words(aligned, story.shots[i].text, dur))

        try:
            with ThreadPoolExecutor(max_workers=2) as ex:
                for i, sp in ex.map(one, todo):
                    spoken[i] = sp
        except elevenlabs.ElevenError as e:
            raise VoiceError(f"ElevenLabs failed ({e.kind}): {e}") from e
    return spoken  # type: ignore[return-value]


def _plain_all(story: Story, provider: str, vdir: Path, log) -> list[Spoken]:
    """edge / silent. Audio tags are removed so they are never read aloud."""
    voice = story.voice or VOICES[story.language]
    spoken: list[Spoken | None] = [None] * len(story.shots)
    todo: list[tuple[int, tuple[str, str, str, Path]]] = []
    for i, shot in enumerate(story.shots):
        speech = strip_tags(shot.speech)
        if provider == "silent":
            h = hashlib.sha1(f"silent|{speech}".encode()).hexdigest()[:12]
            spoken[i] = _silent_clip(speech, vdir / f"{h}.wav")
            continue
        h = hashlib.sha1(f"{voice}|{story.rate}|{speech}".encode()).hexdigest()[:12]
        mp3, meta = vdir / f"{h}.mp3", vdir / f"{h}.json"
        if mp3.exists() and meta.exists():
            d = json.loads(meta.read_text(encoding="utf-8"))
            spoken[i] = Spoken(mp3, d["duration"], [tuple(w) for w in d["words"]])
        else:
            todo.append((i, (speech, voice, story.rate, mp3)))
    if todo:
        log(f"  [voice] Edge TTS ({voice}): synthesizing {len(todo)} clip(s)")
        results = asyncio.run(_edge_all([j for _, j in todo]))
        for (i, (_, _, _, mp3)), sp in zip(todo, results):
            mp3.with_suffix(".json").write_text(json.dumps({"duration": sp.duration, "words": sp.words}), encoding="utf-8")
            spoken[i] = sp
    return spoken  # type: ignore[return-value]


def synthesize(story: Story, provider: str, cache_dir: Path, log=print) -> list[Spoken]:
    """provider: auto | elevenlabs | edge | silent. One voice for the whole video, never a mix."""
    vdir = cache_dir / "voice"
    vdir.mkdir(parents=True, exist_ok=True)
    if provider == "auto":
        if elevenlabs.available():
            try:
                return _eleven_all(story, vdir, log)
            except VoiceError as e:
                log(f"  [voice] WARNING: {e}")
                log("  [voice] WARNING: using the robotic free Edge voice for this whole video instead")
        else:
            log("  [voice] no ELEVENLABS_API_KEY in .env - using the free Edge voice")
        return _plain_all(story, "edge", vdir, log)
    if provider == "elevenlabs":
        return _eleven_all(story, vdir, log)
    return _plain_all(story, provider, vdir, log)

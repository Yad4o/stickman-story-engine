"""Narration: one audio clip per shot plus word timings (for captions).

edge   = free Microsoft Edge TTS (needs internet). Hindi: hi-IN voices. Hinglish in Latin script: use an en-IN voice.
silent = no sound, durations estimated from word count. For tests and layout checks only.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path

from .story import Story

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


def synthesize(story: Story, provider: str, cache_dir: Path, log=print) -> list[Spoken]:
    vdir = cache_dir / "voice"
    vdir.mkdir(parents=True, exist_ok=True)
    voice = story.voice or VOICES[story.language]
    spoken: list[Spoken | None] = [None] * len(story.shots)
    todo: list[tuple[int, tuple[str, str, str, Path]]] = []
    for i, shot in enumerate(story.shots):
        if provider == "silent":
            h = hashlib.sha1(f"silent|{shot.speech}".encode()).hexdigest()[:12]
            spoken[i] = _silent_clip(shot.speech, vdir / f"{h}.wav")
            continue
        h = hashlib.sha1(f"{voice}|{story.rate}|{shot.speech}".encode()).hexdigest()[:12]
        mp3, meta = vdir / f"{h}.mp3", vdir / f"{h}.json"
        if mp3.exists() and meta.exists():
            d = json.loads(meta.read_text(encoding="utf-8"))
            spoken[i] = Spoken(mp3, d["duration"], [tuple(w) for w in d["words"]])
        else:
            todo.append((i, (shot.speech, voice, story.rate, mp3)))
    if todo:
        log(f"  [voice] synthesizing {len(todo)} clip(s) with {voice}")
        results = asyncio.run(_edge_all([j for _, j in todo]))
        for (i, (_, _, _, mp3)), sp in zip(todo, results):
            mp3.with_suffix(".json").write_text(json.dumps({"duration": sp.duration, "words": sp.words}), encoding="utf-8")
            spoken[i] = sp
    return spoken  # type: ignore[return-value]

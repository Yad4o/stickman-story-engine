import base64
import json
import subprocess
from pathlib import Path

import pytest

from storyengine import elevenlabs, voice
from storyengine.story import load_story, strip_tags


def make_mp3(path: Path, seconds: float = 1.5):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency=330:duration={seconds}",
                    "-ar", "44100", "-ac", "1", str(path)], check=True)
    return path.read_bytes()


STORY = {"locations": {"a": "x"}, "language": "en", "shots": [
    {"text": "Open the door", "speech": "[whispers] Open the door. [short pause] Please.", "location": "a"},
    {"text": "It is cold", "location": "a", "delivery": "scared"},
]}


def test_strip_tags():
    assert strip_tags("[whispers] Hi [short pause] there") == "Hi there"


def test_alignment_skips_tags():
    chars = list("[whispers] Hi there")
    al = {"characters": chars, "character_start_times_seconds": [i * 0.1 for i in range(len(chars))],
          "character_end_times_seconds": [i * 0.1 + 0.1 for i in range(len(chars))]}
    words = elevenlabs.words_from_alignment(al)
    assert [w[0] for w in words] == ["Hi", "there"]
    assert words[0][1] == pytest.approx(1.1)


def test_fit_words_equal_and_mismatch():
    aligned = [("a", 0.0, 0.5), ("b", 0.6, 1.0)]
    assert voice.fit_words(aligned, "x y", 1.2) == [("x", 0.0, 0.5), ("y", 0.6, 1.0)]
    out = voice.fit_words(aligned, "one two three", 1.2)
    assert [w[0] for w in out] == ["one", "two", "three"] and out[-1][2] == pytest.approx(1.0)
    assert voice.fit_words(None, "a b", 2.0)[-1][2] == pytest.approx(2.0)


def test_tts_parses_timestamps_and_falls_back(monkeypatch):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "k")
    body = {"audio_base64": base64.b64encode(b"MP3").decode(),
            "alignment": {"characters": list("Hi you"), "character_start_times_seconds": [0, .1, .2, .3, .4, .5],
                          "character_end_times_seconds": [.1, .2, .3, .4, .5, .6]}}
    monkeypatch.setattr(elevenlabs, "_request", lambda *a, **k: json.dumps(body).encode())
    audio, words = elevenlabs.tts("Hi you", "v" * 20, "eleven_v3")
    assert audio == b"MP3" and [w[0] for w in words] == ["Hi", "you"]

    calls = []

    def flaky(method, path, body=None, accept="application/json", tries=4):
        calls.append(path)
        if "with-timestamps" in path:
            raise elevenlabs.ElevenError("bad_request", "nope", 422)
        return b"PLAIN"

    monkeypatch.setattr(elevenlabs, "_request", flaky)
    assert elevenlabs.tts("x", "v" * 20, "eleven_v3") == (b"PLAIN", None)
    assert len(calls) == 2


def test_classify_errors():
    assert elevenlabs._classify(401, "invalid_api_key")[0] == "invalid_key"
    assert elevenlabs._classify(401, '{"detail":{"status":"quota_exceeded"}}')[0] == "no_quota"
    assert elevenlabs._classify(404, "voice_not_found")[0] == "voice_not_found"
    assert elevenlabs._classify(429, "")[0] == "rate_limited"


def test_eleven_path_uses_tags_and_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "k")
    monkeypatch.setenv("ELEVENLABS_VOICE_ID", "v" * 20)
    mp3 = make_mp3(tmp_path / "src.mp3")
    sent = []

    def fake_tts(text, vid, model=None):
        sent.append(text)
        return mp3, None

    monkeypatch.setattr(elevenlabs, "tts", fake_tts)
    story = load_story(STORY)
    out = voice.synthesize(story, "elevenlabs", tmp_path, log=lambda *_: None)
    assert sent[0].startswith("[whispers] Open the door")           # tags kept for v3
    assert sent[1].startswith("[nervous]")                           # delivery -> tag
    assert len(out) == 2 and out[0].duration > 1.0
    voice.synthesize(story, "elevenlabs", tmp_path, log=lambda *_: None)
    assert len(sent) == 2                                            # second run fully cached


def test_non_v3_model_strips_tags(tmp_path, monkeypatch):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "k")
    monkeypatch.setenv("ELEVENLABS_VOICE_ID", "v" * 20)
    monkeypatch.setenv("ELEVENLABS_MODEL", "eleven_multilingual_v2")
    mp3 = make_mp3(tmp_path / "src.mp3")
    sent = []
    monkeypatch.setattr(elevenlabs, "tts", lambda t, v, m=None: (sent.append(t), (mp3, None))[1])
    voice.synthesize(load_story(STORY), "elevenlabs", tmp_path, log=lambda *_: None)
    assert all("[" not in t for t in sent)


def test_auto_falls_back_to_edge_for_whole_video(tmp_path, monkeypatch):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "k")
    monkeypatch.setenv("ELEVENLABS_VOICE_ID", "v" * 20)

    def boom(*a, **k):
        raise elevenlabs.ElevenError("no_quota", "out of credits")

    monkeypatch.setattr(elevenlabs, "tts", boom)
    used = {}

    async def fake_edge(jobs):
        used["texts"] = [j[0] for j in jobs]
        return [voice._silent_clip(j[0], tmp_path / f"e{i}.wav") for i, j in enumerate(jobs)]

    monkeypatch.setattr(voice, "_edge_all", fake_edge)
    logs = []
    out = voice.synthesize(load_story(STORY), "auto", tmp_path, log=logs.append)
    assert len(out) == 2 and all("[" not in t for t in used["texts"])   # tags never read aloud by Edge
    assert any("WARNING" in m for m in logs)


def test_explicit_elevenlabs_failure_raises(tmp_path, monkeypatch):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "k")
    monkeypatch.setenv("ELEVENLABS_VOICE_ID", "v" * 20)
    monkeypatch.setattr(elevenlabs, "tts", lambda *a, **k: (_ for _ in ()).throw(elevenlabs.ElevenError("no_quota", "x")))
    with pytest.raises(voice.VoiceError):
        voice.synthesize(load_story(STORY), "elevenlabs", tmp_path, log=lambda *_: None)

import json
import subprocess

import pytest

from storyengine import elevenlabs, pipeline, voice
from storyengine.config import Options


def _story(tmp_path):
    p = tmp_path / "s.json"
    p.write_text(json.dumps({"title": "AudioCheck", "language": "en", "aspect": "9:16", "locations": {"a": "x"},
                             "shots": [{"text": "one two three", "speech": "[whispers] one two three", "location": "a"},
                                       {"text": "four five", "location": "a"}]}))
    return p


def test_final_video_has_audible_audio_and_narration_file(tmp_path, monkeypatch):
    mp3 = tmp_path / "t.mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=2", "-ar", "44100",
                    "-ac", "1", str(mp3)], check=True)
    monkeypatch.setenv("ELEVENLABS_API_KEY", "k")
    monkeypatch.setenv("ELEVENLABS_VOICE_ID", "v" * 20)
    monkeypatch.setattr(elevenlabs, "tts", lambda t, v, m=None: (mp3.read_bytes(), None))
    meta = pipeline.run(_story(tmp_path), Options(bg="placeholder", voice="elevenlabs", quality="draft",
                                                  out_dir=tmp_path / "out", cache_dir=tmp_path / "cache"), log=lambda *_: None)
    assert meta["audio"]["has_audio"] and meta["audio"]["mean_db"] > -40
    assert (tmp_path / "out").rglob("*_narration.mp3")


def test_verify_audio_detects_missing_track(tmp_path):
    silent_video = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=64x64:d=1", str(silent_video)], check=True)
    assert pipeline.verify_audio(silent_video)["has_audio"] is False

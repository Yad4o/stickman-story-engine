import json
import subprocess

from storyengine.config import Options
from storyengine.pipeline import run

STORY = {
    "title": "Smoke Test", "language": "en", "aspect": "16:9",
    "locations": {"room": "a dark room"},
    "shots": [
        {"text": "Hello there.", "location": "room", "pose": "stand", "face": "smile", "overlay": {"type": "title", "text": "HELLO"}},
        {"text": "Something is wrong.", "location": "room", "pose": "walk", "face": "scared", "framing": "wide"},
    ],
}


def test_end_to_end_draft(tmp_path):
    story = tmp_path / "s.json"
    story.write_text(json.dumps(STORY))
    meta = run(story, Options(bg="placeholder", voice="silent", quality="draft", out_dir=tmp_path / "out",
                              cache_dir=tmp_path / "cache"), log=lambda *_: None)
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=width,height",
                          "-of", "json", meta["video"]], capture_output=True, text=True)
    info = json.loads(out.stdout)
    w, h = info["streams"][0]["width"], info["streams"][0]["height"]
    assert (w, h) == (960, 540)                   # 16:9 draft
    assert abs(float(info["format"]["duration"]) - meta["duration_seconds"]) < 0.2
    assert (tmp_path / "out" / "smoke-test" / "thumbnail.png").exists()

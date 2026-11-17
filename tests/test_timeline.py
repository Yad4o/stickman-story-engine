from pathlib import Path

from storyengine.story import load_story
from storyengine.timeline import build_timeline
from storyengine.voice import Spoken, estimate_words


def test_estimate_words_covers_whole_clip():
    w = estimate_words("one two three", 3.0)
    assert [x[0] for x in w] == ["one", "two", "three"]
    assert abs(w[-1][2] - 3.0) < 1e-6 and w[0][1] == 0


def test_timeline_is_frame_aligned():
    story = load_story({"locations": {"a": "x"}, "shots": [{"text": "a", "location": "a"}, {"text": "b", "location": "a"}]})
    spoken = [Spoken(Path("x"), 2.013, []), Spoken(Path("y"), 0.2, [])]
    t = build_timeline(story, spoken, fps=30)
    for tm in t:
        assert abs(tm.duration * 30 - round(tm.duration * 30)) < 1e-9
    assert t[1].start == t[0].duration
    assert t[1].duration >= 1.6                  # minimum shot length

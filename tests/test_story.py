import pytest

from storyengine.story import AUTO_CAMERAS, StoryError, load_story

BASE = {"locations": {"a": "a room"}, "shots": [{"text": "hello", "location": "a"}]}


def test_valid_story_gets_defaults():
    s = load_story(BASE)
    assert s.aspect == "9:16" and s.language == "en"
    assert s.shots[0].face == "neutral" and s.shots[0].camera == AUTO_CAMERAS[0]


def test_overrides_win():
    s = load_story({**BASE, "language": "hi", "aspect": "9:16"}, lang="en", aspect="16:9")
    assert (s.language, s.aspect) == ("en", "16:9")


def test_auto_camera_varies():
    data = {"locations": {"a": "x"}, "shots": [{"text": "t", "location": "a"} for _ in range(4)]}
    assert [s.camera for s in load_story(data).shots] == list(AUTO_CAMERAS)


def test_reports_every_problem_at_once():
    bad = {"locations": {"a": "x"}, "shots": [{"text": "", "location": "zzz", "face": "wow", "overlay": {"type": "x"}}]}
    with pytest.raises(StoryError) as e:
        load_story(bad)
    text = " | ".join(e.value.problems)
    assert "text is empty" in text and "zzz" in text and "face" in text and "overlay" in text


def test_speech_defaults_to_text_and_can_differ():
    d = {"locations": {"a": "x"}, "shots": [{"text": "Mr. Hale", "speech": "Mister Hale", "location": "a"}]}
    s = load_story(d).shots[0]
    assert s.text == "Mr. Hale" and s.speech == "Mister Hale"


def test_bad_json_file(tmp_path):
    p = tmp_path / "x.json"
    p.write_text("{nope")
    with pytest.raises(StoryError):
        load_story(p)

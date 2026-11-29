"""The story file: schema, defaults and validation.

One JSON file describes a whole video. See docs/STORY_FORMAT.md.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

FACES = ("neutral", "worried", "scared", "sweating", "shocked", "smile", "sad", "angry")
POSES = ("none", "stand", "sit", "hold_phone", "point", "walk")
CAMERAS = ("auto", "static", "push_in", "pull_out", "pan_left", "pan_right")
FRAMINGS = ("wide", "medium", "close")
PLACES = ("left", "center", "right")
OVERLAYS = ("phone", "title")
LANGS = ("hi", "en")
ASPECT_VALUES = ("9:16", "16:9")
AUTO_CAMERAS = ("push_in", "pan_left", "pull_out", "pan_right")

# Optional per-shot delivery -> Eleven v3 audio tag put in front of the line (ignored by other voices).
DELIVERIES = {
    "calm": "[calm]", "whisper": "[whispers]", "scared": "[nervous]", "sad": "[sorrowful]",
    "shocked": "[gasps]", "creepy": "[whispers][ominous]", "urgent": "[urgent]", "crying": "[crying]",
    "tense": "[tense]", "exhausted": "[sighs]",
}
TAG_RE = re.compile(r"\[[^\[\]]*\]")


def strip_tags(text: str) -> str:
    """Remove [audio tags] and tidy spaces: for captions and for voices that cannot act on tags."""
    return re.sub(r"\s+", " ", TAG_RE.sub(" ", text)).strip()

DEFAULT_STYLE = (
    "dark painterly horror illustration, moody teal and amber lighting, fog, "
    "soft brush strokes, cinematic, high detail"
)


class StoryError(ValueError):
    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("; ".join(problems))


@dataclass
class Shot:
    index: int
    text: str                 # shown in captions
    speech: str               # read by TTS; may contain [audio tags] for ElevenLabs v3 (defaults to text)
    location: str
    pose: str = "stand"
    face: str = "neutral"
    camera: str = "push_in"
    framing: str = "medium"
    place: str = "center"
    overlay: dict | None = None
    pause: float = 0.35
    delivery: str | None = None


@dataclass
class Story:
    title: str
    language: str
    aspect: str
    style: str
    hoodie: str
    locations: dict[str, str]
    shots: list[Shot]
    voice: str | None = None
    rate: str = "+0%"
    eleven_voice: str | None = None
    music: str | None = None
    slug: str = field(default="story")


def slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return s[:60] or "story"


def load_story(source: str | Path | dict, lang: str | None = None, aspect: str | None = None) -> Story:
    """Load and validate a story. Raises StoryError listing every problem found."""
    if isinstance(source, dict):
        data = source
    else:
        try:
            data = json.loads(Path(source).read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError as e:
            raise StoryError([f"not valid JSON: {e}"]) from e
    problems: list[str] = []

    title = str(data.get("title") or "Untitled")
    language = lang or data.get("language") or "en"
    if language not in LANGS:
        problems.append(f"language must be one of {LANGS}, got {language!r}")
    asp = aspect or data.get("aspect") or "9:16"
    if asp not in ASPECT_VALUES:
        problems.append(f"aspect must be one of {ASPECT_VALUES}, got {asp!r}")
    hoodie = str(data.get("character", {}).get("hoodie", "#3b6fb5"))
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", hoodie):
        problems.append(f"character.hoodie must look like #3b6fb5, got {hoodie!r}")

    locations = data.get("locations")
    if not isinstance(locations, dict) or not locations:
        problems.append("locations must be an object: {name: description}")
        locations = {}
    for name, desc in locations.items():
        if not isinstance(desc, str) or not desc.strip():
            problems.append(f"location {name!r} needs a text description")

    raw_shots = data.get("shots")
    if not isinstance(raw_shots, list) or not raw_shots:
        problems.append("shots must be a non-empty list")
        raw_shots = []

    shots: list[Shot] = []
    for i, s in enumerate(raw_shots):
        tag = f"shot {i + 1}"
        if not isinstance(s, dict):
            problems.append(f"{tag}: must be an object")
            continue
        raw_text = str(s.get("text", "")).strip()
        text = strip_tags(raw_text)
        if not text:
            problems.append(f"{tag}: text is empty")
        loc = s.get("location")
        if loc not in locations:
            problems.append(f"{tag}: location {loc!r} is not defined in locations")
        pose = s.get("pose", "stand")
        face = s.get("face", "neutral")
        camera = s.get("camera", "auto")
        framing = s.get("framing", "medium")
        place = s.get("place", "center")
        for field_name, value, allowed in (
            ("pose", pose, POSES), ("face", face, FACES), ("camera", camera, CAMERAS),
            ("framing", framing, FRAMINGS), ("place", place, PLACES),
        ):
            if value not in allowed:
                problems.append(f"{tag}: {field_name} {value!r} not in {allowed}")
        overlay = s.get("overlay")
        if overlay is not None:
            if not isinstance(overlay, dict) or overlay.get("type") not in OVERLAYS or not str(overlay.get("text", "")).strip():
                problems.append(f"{tag}: overlay needs type in {OVERLAYS} and a text")
        delivery = s.get("delivery")
        if delivery is not None and delivery not in DELIVERIES:
            problems.append(f"{tag}: delivery {delivery!r} not in {tuple(DELIVERIES)}")
        try:
            pause = float(s.get("pause", 0.35))
        except (TypeError, ValueError):
            problems.append(f"{tag}: pause must be a number")
            pause = 0.35
        if camera == "auto":
            camera = AUTO_CAMERAS[i % len(AUTO_CAMERAS)]
        shots.append(Shot(i, text, str(s.get("speech") or raw_text).strip(), str(loc), pose, face,
                          camera, framing, place, overlay, pause, delivery))

    if problems:
        raise StoryError(problems)
    return Story(title=title, language=language, aspect=asp, style=str(data.get("style") or DEFAULT_STYLE),
                 hoodie=hoodie, locations=dict(locations), shots=shots, voice=data.get("voice"),
                 rate=str(data.get("rate", "+0%")), eleven_voice=data.get("eleven_voice"), music=data.get("music"), slug=slugify(title) if re.search(r"[A-Za-z0-9]", title) else slugify(Path(source).stem if not isinstance(source, dict) else "story"))

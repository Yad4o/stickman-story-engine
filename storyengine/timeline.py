"""Turn per-shot audio into exact frame-aligned shot timings."""
from __future__ import annotations

from dataclasses import dataclass

from .story import Story
from .voice import Spoken

LEAD = 0.15          # silence before each line
MIN_SHOT = 1.6
OUTRO = 0.6          # extra hold after the last line


@dataclass
class ShotTiming:
    start: float
    duration: float
    frames: int
    lead: float


def build_timeline(story: Story, spoken: list[Spoken], fps: int) -> list[ShotTiming]:
    out, t = [], 0.0
    last = len(story.shots) - 1
    for shot, sp in zip(story.shots, spoken):
        dur = LEAD + sp.duration + shot.pause + (OUTRO if shot.index == last else 0.0)
        dur = max(dur, MIN_SHOT)
        frames = max(1, round(dur * fps))
        dur = frames / fps
        out.append(ShotTiming(start=t, duration=dur, frames=frames, lead=LEAD))
        t += dur
    return out

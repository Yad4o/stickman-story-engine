"""Paths, output sizes, quality presets and run options."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ASPECTS = {"9:16": (1080, 1920), "16:9": (1920, 1080)}

QUALITY = {
    # draft: half resolution, fast encode. For quick checks.
    "draft": dict(scale=0.5, fps=24, crf=27, preset="ultrafast"),
    # final: full resolution.
    "final": dict(scale=1.0, fps=30, crf=20, preset="veryfast"),
}


def load_env(path: Path | None = None) -> None:
    """Minimal .env loader (no dependency). Existing environment variables win."""
    p = path or ROOT / ".env"
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if value and key not in os.environ:
            os.environ[key] = value


def frame_size(aspect: str, quality: str) -> tuple[int, int]:
    w, h = ASPECTS[aspect]
    s = QUALITY[quality]["scale"]
    return int(w * s) // 2 * 2, int(h * s) // 2 * 2


@dataclass
class Options:
    lang: str | None = None          # override story language: hi | en
    aspect: str | None = None        # override story aspect: 9:16 | 16:9
    bg: str = "auto"                 # auto | cloudflare | gemini | library | placeholder
    voice: str = "auto"              # auto | elevenlabs | edge | silent
    quality: str = "final"           # draft | final
    captions: bool = True
    out_dir: Path = ROOT / "out"
    cache_dir: Path = ROOT / ".cache"
    workers: int = 0                 # 0 = auto
    music: str | None = None         # path to a music file (optional)

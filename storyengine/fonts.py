"""Find a bold font that can draw the story's language (Devanagari needs a special one)."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

from .config import ROOT

_FONTS = ROOT / "assets" / "fonts"

_CANDIDATES = {
    "hi": [
        _FONTS / "NotoSansDevanagari-Bold.ttf",
        "C:/Windows/Fonts/NirmalaB.ttf",
        "C:/Windows/Fonts/Nirmala.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
        "/System/Library/Fonts/Supplemental/DevanagariMT.ttc",
    ],
    "en": [
        _FONTS / "caption-en.ttf",
        "C:/Windows/Fonts/seguibl.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    ],
}


def find_font(lang: str) -> str:
    env = os.environ.get("STORY_FONT")
    if env and Path(env).exists():
        return env
    for cand in _CANDIDATES.get(lang, []) + _CANDIDATES["en"]:
        if Path(cand).exists():
            return str(cand)
    raise RuntimeError(
        f"No usable font found for language {lang!r}. Run `python scripts/fetch_fonts.py` "
        "or set STORY_FONT=path/to/font.ttf"
    )


@lru_cache(maxsize=64)
def load_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)

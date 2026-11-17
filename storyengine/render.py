"""Draw every frame of a shot and pipe it to ffmpeg. One process per shot, run in parallel."""
from __future__ import annotations

import math
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from .character import BASE_Y, DEFAULT_BASE_Y
from .character import draw_character
from .fonts import load_font

COVER = 1.3            # background is prepared 30% larger than the frame so the camera can move


# ---------- background + camera ----------

def load_background(path: str, W: int, H: int) -> Image.Image:
    """Cover-fit to COVER x frame, then apply one fixed dark teal grade."""
    img = Image.open(path).convert("RGB")
    tw, th = int(W * COVER), int(H * COVER)
    s = max(tw / img.width, th / img.height)
    img = img.resize((math.ceil(img.width * s), math.ceil(img.height * s)), Image.LANCZOS)
    l, t = (img.width - tw) // 2, (img.height - th) // 2
    img = img.crop((l, t, l + tw, t + th))
    a = np.asarray(img, dtype=np.float32) * np.array([0.86, 0.95, 1.04], dtype=np.float32) * 0.92
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def camera_box(kind: str, p: float, W: int, H: int, bw_img: int, bh_img: int):
    """Source rectangle (floats) inside the cover-sized background at progress p (0..1)."""
    k0, k1, f0, f1 = {
        "static": (1.20, 1.20, 0.5, 0.5),
        "push_in": (1.30, 1.12, 0.5, 0.5),
        "pull_out": (1.12, 1.30, 0.5, 0.5),
        "pan_left": (1.18, 1.18, 0.75, 0.25),
        "pan_right": (1.18, 1.18, 0.25, 0.75),
    }[kind]
    k = k0 + (k1 - k0) * p
    fx = f0 + (f1 - f0) * p
    bw, bh = W * k, H * k
    x0 = (bw_img - bw) * fx
    y0 = (bh_img - bh) * 0.5
    return (x0, y0, x0 + bw, y0 + bh)


@lru_cache(maxsize=4)
def vignette_mask(W: int, H: int) -> Image.Image:
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((x / W - 0.5) * 1.1) ** 2 + (y / H - 0.5) ** 2)
    a = np.clip((r - 0.30) / 0.55, 0, 1) ** 1.6 * 150
    return Image.fromarray(a.astype(np.uint8), "L")


# ---------- character layers ----------

def _character_plan(job: dict):
    W, H = job["size"]
    framing, pose = job["framing"], job["pose"]
    base = W if H >= W else H
    head_frac = {"wide": 0.16, "medium": 0.42, "close": 0.90}[framing]
    head_px = head_frac * base
    hx = W * {"left": 0.32, "center": 0.5, "right": 0.68}[job["place"]]
    if framing == "wide":
        k = head_px / 260
        by = BASE_Y.get(pose, DEFAULT_BASE_Y)
        hy = H * (0.88 if pose == "sit" else 0.93) - (by - 170) * k
    elif framing == "medium":
        hy = H * 0.36
    else:
        hy = H * (0.42 if H >= W else 0.46)
    return head_px, hx, hy


def build_character_layers(job: dict):
    """{(phase, blink): (RGBA layer, (x, y))} cropped to its bounding box."""
    if job["pose"] == "none":
        return {}
    W, H = job["size"]
    m = max(24, int(H * 0.03))
    head_px, hx, hy = _character_plan(job)
    phases = (0, 1) if job["pose"] == "walk" else (0,)
    blinks = (False,) if job["face"] in ("scared", "shocked") else (False, True)
    layers = {}
    for ph in phases:
        for bl in blinks:
            img = draw_character(job["pose"], job["face"], job["hoodie"], head_px=head_px, hx=hx, hy=hy,
                                 canvas=(W + 2 * m, H + 2 * m), margin=m, blink=bl, phase=ph)
            bbox = img.getbbox()
            if bbox:
                layers[(ph, bl)] = (img.crop(bbox), (bbox[0] - m, bbox[1] - m))
    return layers


# ---------- text helpers ----------

class Fonts:
    """Primary font plus a Latin fallback, chosen per word (Devanagari fonts lack Latin letters)."""

    def __init__(self, primary: str, latin: str, size: int):
        self.size = size
        self.primary = load_font(primary, size)
        self.latin = load_font(latin, size)

    def pick(self, word: str):
        return self.primary if any("\u0900" <= c <= "\u097f" for c in word) else self.latin

    def length(self, d, text: str) -> float:
        parts = text.split(" ")
        total = sum(d.textlength(w, font=self.pick(w)) for w in parts)
        return total + d.textlength(" ", font=self.latin) * (len(parts) - 1)

    def draw(self, d, xy, text: str, **kw) -> None:
        x, y = xy
        space = d.textlength(" ", font=self.latin)
        for w in text.split(" "):
            f = self.pick(w)
            d.text((x, y), w, font=f, **kw)
            x += d.textlength(w, font=f) + space


def _wrap(draw, text, font, max_w):
    lines, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if font.length(draw, trial) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def make_overlay(kind: str, text: str, W: int, H: int, fonts: tuple[str, str], label: str = "Unknown number") -> tuple[Image.Image, tuple[int, int]]:
    """Return (RGBA image, centre position)."""
    unit = min(W, H)
    if kind == "title":
        font = Fonts(*fonts, int(unit * 0.085))
        probe = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
        lines = _wrap(probe, text, font, W * 0.86)
        lh = int(unit * 0.11)
        img = Image.new("RGBA", (W, lh * len(lines) + 20), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        for i, ln in enumerate(lines):
            tw = font.length(d, ln)
            font.draw(d, ((W - tw) / 2, 10 + i * lh), ln, fill=(255, 255, 255, 255),
                      stroke_width=max(3, unit // 150), stroke_fill=(0, 0, 0, 255))
        return img, (W // 2, int(H * 0.14))
    # phone message card
    cw = int(unit * (0.78 if H >= W else 0.62))
    font = Fonts(*fonts, int(cw * 0.085))
    small = Fonts(*fonts, int(cw * 0.05))
    probe = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    lines = _wrap(probe, text, font, cw * 0.78)
    lh = int(cw * 0.115)
    ch = int(cw * 0.30) + lh * len(lines)
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, cw - 1, ch - 1), radius=int(cw * 0.08), fill=(18, 20, 26, 255))
    pad = int(cw * 0.035)
    d.rounded_rectangle((pad, pad, cw - pad, ch - pad), radius=int(cw * 0.06), fill=(222, 241, 255, 255))
    small.draw(d, (cw * 0.09, cw * 0.075), label, fill=(90, 100, 120, 255))
    for i, ln in enumerate(lines):
        font.draw(d, (cw * 0.09, cw * 0.20 + i * lh), ln, fill=(15, 20, 30, 255))
    img = img.rotate(-4, expand=True, resample=Image.BICUBIC)
    # lower-left, so the stickman's face stays visible (like the reference video)
    return img, (int(W * (0.40 if H >= W else 0.27)), int(H * (0.62 if H >= W else 0.55)))


def build_caption_groups(words, max_words=3, max_chars=22):
    groups, cur = [], []
    for w in words:
        cur.append(w)
        text = " ".join(x[0] for x in cur)
        if len(cur) >= max_words or len(text) >= max_chars or w[0][-1:] in ".!?,;:।":
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    return groups


def caption_image(group, active: int, font, W: int, unit: int) -> Image.Image:
    probe = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    space = probe.textlength(" ", font=font.latin)
    widths = [font.length(probe, w[0]) for w in group]
    total = int(sum(widths) + space * (len(group) - 1)) + 24
    h = int(font.size * 1.5)
    img = Image.new("RGBA", (max(total, 8), h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x = 12
    for i, (w, wd) in enumerate(zip(group, widths)):
        font.draw(d, (x, int(font.size * 0.12)), w[0], fill=(255, 216, 74, 255) if i == active else (255, 255, 255, 255),
                  stroke_width=max(3, unit // 130), stroke_fill=(0, 0, 0, 255))
        x += wd + space
    return img


# ---------- the shot renderer ----------

def render_shot(job: dict) -> str:
    W, H = job["size"]
    fps, n = job["fps"], job["frames"]
    unit = min(W, H)
    bg = load_background(job["bg"], W, H)
    layers = build_character_layers(job)
    mask = vignette_mask(W, H)
    black = Image.new("RGB", (W, H), (0, 0, 0))

    overlay = job.get("overlay")
    ov_img = ov_pos = None
    if overlay:
        ov_img, ov_pos = make_overlay(overlay["type"], overlay["text"], W, H, (job["font"], job["font_latin"]), job["phone_label"])

    groups, cap_cache, cap_font = [], {}, None
    if job["captions"] and job["words"]:
        cap_font = Fonts(job["font"], job["font_latin"], int(unit * 0.085))
        groups = build_caption_groups([(w, s, e) for w, s, e in job["words"]])
    cap_y = int(H * (0.78 if H >= W else 0.88))

    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(fps), "-i", "-", "-an", "-c:v", "libx264", "-preset", job["preset"], "-crf", str(job["crf"]),
           "-pix_fmt", "yuv420p", job["out"]]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    thumb_at = n // 2
    try:
        for i in range(n):
            t, p = i / fps, i / max(1, n - 1)
            box = camera_box(job["camera"], p, W, H, bg.width, bg.height)
            frame = bg.resize((W, H), Image.BILINEAR, box=box)

            if layers:
                bob = math.sin(2 * math.pi * 0.6 * t) * H * 0.004
                if job["pose"] == "walk":
                    bob = -abs(math.sin(2 * math.pi * 2.0 * t)) * H * 0.012
                phase = int(t / 0.25) % 2 if job["pose"] == "walk" else 0
                blink = (t - 1.0 - 0.37 * (job["index"] % 3)) % 3.2 < 0.14 and t > 1.0
                layer, (lx, ly) = layers.get((phase, blink)) or layers.get((phase, False)) or next(iter(layers.values()))
                frame.paste(layer, (int(lx), int(ly + bob)), layer)

            if ov_img is not None and t >= job["lead"]:
                u = min(1.0, (t - job["lead"]) / 0.25)
                s = 0.6 + 0.4 * (1 - (1 - u) ** 3)
                img = ov_img if s >= 0.999 else ov_img.resize((max(1, int(ov_img.width * s)), max(1, int(ov_img.height * s))), Image.BILINEAR)
                frame.paste(img, (ov_pos[0] - img.width // 2, ov_pos[1] - img.height // 2), img)

            frame.paste(black, mask=mask)

            if groups:
                ta = t - job["lead"]
                cur = None
                for gi, g in enumerate(groups):
                    end = groups[gi + 1][0][1] if gi + 1 < len(groups) else g[-1][2] + 0.4
                    if g[0][1] <= ta < end:
                        act = max((wi for wi, w in enumerate(g) if w[1] <= ta), default=0)
                        cur = (gi, act)
                        break
                if cur:
                    if cur not in cap_cache:
                        cap_cache[cur] = caption_image(groups[cur[0]], cur[1], cap_font, W, unit)
                    ci = cap_cache[cur]
                    frame.paste(ci, ((W - ci.width) // 2, cap_y - ci.height // 2), ci)

            if job["first"] and i < 8:
                frame = Image.blend(black, frame, (i + 1) / 9)
            if job["last"] and i >= n - 10:
                frame = Image.blend(black, frame, max(0.0, (n - 1 - i) / 10))

            if job.get("thumb") and i == thumb_at:
                frame.save(job["thumb"])
            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
        rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed for shot {job['index'] + 1} (exit {rc})")
    return job["out"]

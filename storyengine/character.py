"""The stickman, drawn in code so he is identical in every shot.

Geometry is defined in "sprite units": head centre (300, 170), head radius 130.
draw_character() maps those units onto the frame and returns a transparent layer.
"""
from __future__ import annotations

from PIL import Image, ImageChops, ImageDraw

HEAD_C = (300, 170)
HEAD_R = 130
INK = (14, 14, 18)
SKIN = (246, 246, 244)
BASE_Y = {"sit": 770}          # lowest visible point of the sprite per pose
DEFAULT_BASE_Y = 895

_LEGS = {
    "stand": [[(272, 570), (268, 890)], [(328, 570), (332, 890)]],
    "point": [[(272, 570), (268, 890)], [(328, 570), (332, 890)]],
    "hold_phone": [[(272, 570), (268, 890)], [(328, 570), (332, 890)]],
    "sit": [[(272, 570), (450, 575), (455, 765)], [(328, 572), (468, 580), (472, 768)]],
    "walk0": [[(272, 570), (232, 885)], [(328, 570), (385, 880)]],
    "walk1": [[(272, 570), (320, 880)], [(328, 570), (278, 885)]],
}
_ARMS = {
    "stand": [[(235, 335), (210, 560)], [(365, 335), (390, 560)]],
    "point": [[(235, 335), (150, 320), (60, 290)], [(365, 335), (390, 560)]],
    "hold_phone": [[(235, 335), (210, 560)], [(365, 335), (405, 470), (338, 402)]],
    "sit": [[(235, 335), (230, 470), (300, 540)], [(365, 335), (385, 470), (430, 545)]],
    "walk0": [[(235, 335), (262, 555)], [(365, 335), (345, 555)]],
    "walk1": [[(235, 335), (208, 555)], [(365, 335), (392, 555)]],
}


def _hex(c: str) -> tuple[int, int, int]:
    c = c.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def _shade(rgb, f):
    return tuple(max(0, min(255, int(v * f))) for v in rgb)


def draw_character(pose: str, face: str, hoodie: str, *, head_px: float, hx: float, hy: float,
                   canvas: tuple[int, int], margin: int, blink: bool = False,
                   phase: int = 0, ss: int = 2) -> Image.Image:
    """Return an RGBA layer of `canvas` size (frame + margin on each side).

    head_px: head diameter in output pixels. (hx, hy): head centre in frame pixels.
    """
    k = head_px / (2 * HEAD_R) * ss
    cw, ch = canvas
    ox = (hx + margin) * ss - HEAD_C[0] * k
    oy = (hy + margin) * ss - HEAD_C[1] * k
    img = Image.new("RGBA", (cw * ss, ch * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cloth = _hex(hoodie)

    def P(x, y):
        return (ox + x * k, oy + y * k)

    def W(v):
        return max(1, int(v * k))

    def thick(points, width, fill):
        pts = [P(*p) for p in points]
        d.line(pts, fill=fill, width=W(width), joint="curve")
        r = W(width) / 2
        for (x, y) in (pts[0], pts[-1]):
            d.ellipse((x - r, y - r, x + r, y + r), fill=fill)

    key = f"walk{phase}" if pose == "walk" else pose

    # backpack (behind torso)
    d.rounded_rectangle((*P(192, 330), *P(252, 525)), radius=W(22), fill=(122, 92, 62), outline=INK, width=W(7))
    # legs + shoes
    for leg in _LEGS[key]:
        thick(leg, 16, INK)
        x, y = P(*leg[-1])
        d.ellipse((x - 30 * k, y - 8 * k, x + 30 * k, y + 18 * k), fill=INK)
    # torso
    d.rounded_rectangle((*P(225, 300), *P(375, 575)), radius=W(46), fill=cloth, outline=INK, width=W(8))
    d.rounded_rectangle((*P(252, 468), *P(348, 530)), radius=W(14), fill=_shade(cloth, 0.88), outline=INK, width=W(5))
    d.line([P(245, 335), P(250, 505)], fill=(98, 72, 48), width=W(9))
    # arms
    for arm in _ARMS[key]:
        thick(arm, 14, INK)
        x, y = P(*arm[-1])
        r = 12 * k
        d.ellipse((x - r, y - r, x + r, y + r), fill=SKIN, outline=INK, width=W(5))
    if pose == "hold_phone":
        d.rounded_rectangle((*P(314, 350), *P(366, 434)), radius=W(8), fill=(190, 226, 255), outline=INK, width=W(6))
    # hood + strings
    d.ellipse((*P(232, 280), *P(368, 345)), fill=_shade(cloth, 0.78), outline=INK, width=W(7))
    d.line([P(286, 335), P(283, 385)], fill=(235, 235, 235), width=W(5))
    d.line([P(314, 335), P(317, 385)], fill=(235, 235, 235), width=W(5))

    # head
    cx, cy = P(*HEAD_C)
    R = HEAD_R * k
    box = (cx - R, cy - R, cx + R, cy + R)
    d.ellipse(box, fill=SKIN, outline=INK, width=W(12))
    _head_shading(img, cx, cy, R)
    d = ImageDraw.Draw(img)
    _draw_face(d, P, k, face, blink)

    if ss > 1:
        img = img.resize((cw, ch), Image.LANCZOS)
    return img


def _head_shading(img: Image.Image, cx: float, cy: float, R: float) -> None:
    """Soft crescent on the lower right of the head so it reads as a sphere."""
    pad = int(R * 0.2)
    size = int(2 * R + 2 * pad)
    local_c = size / 2
    m1 = Image.new("L", (size, size), 0)
    m2 = Image.new("L", (size, size), 0)
    r_in = R - 6
    ImageDraw.Draw(m1).ellipse((local_c - r_in, local_c - r_in, local_c + r_in, local_c + r_in), fill=255)
    off = R * 0.14
    ImageDraw.Draw(m2).ellipse((local_c - r_in - off, local_c - r_in - off, local_c + r_in - off, local_c + r_in - off), fill=255)
    crescent = ImageChops.subtract(m1, m2).point(lambda v: int(v * 0.35))
    shade = Image.new("RGBA", (size, size), (120, 125, 140, 255))
    shade.putalpha(crescent)
    x0, y0 = int(cx - local_c), int(cy - local_c)
    region = img.crop((x0, y0, x0 + size, y0 + size))
    region.alpha_composite(shade)
    img.paste(region, (x0, y0))


def _draw_face(d, P, k, face, blink):
    def W(v):
        return max(1, int(v * k))

    ex_l, ex_r, ey = 258, 342, 165

    def dot(x, y, r):
        a, b = P(x - r, y - r), P(x + r, y + r)
        d.ellipse((*a, *b), fill=INK)

    def big_eye(x, y, r, pr):
        a, b = P(x - r, y - r), P(x + r, y + r)
        d.ellipse((*a, *b), fill=(255, 255, 255), outline=INK, width=W(5))
        dot(x, y + 2, pr)

    def brow(x, y, side, tilt):
        # side -1 = left eye (inner end is its right end), +1 = right eye
        if side < 0:
            p1, p2 = (x - 20, y + tilt), (x + 20, y - tilt)
        else:
            p1, p2 = (x - 20, y - tilt), (x + 20, y + tilt)
        d.line([P(*p1), P(*p2)], fill=INK, width=W(7))

    def line(p1, p2, w=7):
        d.line([P(*p1), P(*p2)], fill=INK, width=W(w))

    def arc(box, a0, a1, w=7):
        d.arc((*P(box[0], box[1]), *P(box[2], box[3])), a0, a1, fill=INK, width=W(w))

    wide_eyes = face in ("scared", "shocked")
    if face == "scared":
        big_eye(ex_l, ey, 24, 7)
        big_eye(ex_r, ey, 24, 7)
    elif face == "shocked":
        big_eye(ex_l, ey, 29, 5)
        big_eye(ex_r, ey, 29, 5)
    elif blink:
        line((ex_l - 14, ey), (ex_l + 14, ey))
        line((ex_r - 14, ey), (ex_r + 14, ey))
    else:
        dot(ex_l, ey, 9)
        dot(ex_r, ey, 9)

    tilt = {"worried": 10, "sweating": 10, "sad": 13, "angry": -12, "scared": 4, "shocked": 0}.get(face)
    if tilt is not None:
        by = ey - (62 if wide_eyes else 42)
        brow(ex_l, by, -1, tilt)
        brow(ex_r, by, +1, tilt)

    if face == "neutral":
        line((278, 225), (322, 225))
    elif face in ("worried", "sweating"):
        arc((272, 222, 328, 252), 200, 340)
    elif face == "sad":
        arc((262, 224, 338, 264), 200, 340)
    elif face == "angry":
        line((272, 232), (328, 228), 9)
    elif face == "smile":
        arc((262, 205, 338, 255), 20, 160)
    elif face == "scared":
        d.ellipse((*P(282, 215), *P(318, 255)), fill=(60, 25, 25), outline=INK, width=W(6))
    elif face == "shocked":
        d.ellipse((*P(276, 208), *P(324, 266)), fill=(60, 25, 25), outline=INK, width=W(6))

    if face == "sweating":
        for (x, y) in ((392, 105), (414, 165), (205, 125)):
            d.polygon([P(x, y - 24), P(x - 13, y + 4), P(x + 13, y + 4)], fill=(140, 205, 255), outline=INK)
            d.ellipse((*P(x - 13, y - 7), *P(x + 13, y + 19)), fill=(140, 205, 255), outline=INK, width=W(3))

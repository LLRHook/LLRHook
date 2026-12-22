"""Small drawing kit: text as outlines, so no fonts are needed to view the SVGs.

To redraw: put the Google Fonts TTFs named in labels.py and glyphs.py in art/fonts/, then
uv run --with fonttools python art/labels.py
"""

import math
from functools import lru_cache
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

FONTS = Path(__file__).resolve().parent / "fonts"


@lru_cache
def font(name):
    face = TTFont(FONTS / f"{name}.ttf")
    return face, face.getGlyphSet(), face.getBestCmap(), face["head"].unitsPerEm


def measure(text, name, size, track=0):
    face, _, cmap, upm = font(name)
    return sum(face["hmtx"][cmap[ord(c)]][0] * size / upm + track for c in text) - track


def outline(text, name, size, x=0, y=0, anchor="start", track=0, fit=None, arc=None):
    """Path data for text. fit: scale to this width. arc: radius, bends the line up around its centre."""
    if fit:
        size *= fit / measure(text, name, size, track)
    face, glyphs, cmap, upm = font(name)
    width, k = measure(text, name, size, track), size / upm
    left = x - {"start": 0, "middle": width / 2, "end": width}[anchor]
    pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    for char in text:
        glyph, advance = cmap[ord(char)], face["hmtx"][cmap[ord(char)]][0] * k
        if arc:
            a = (left + advance / 2 - x) / arc
            cx, cy = x + arc * math.sin(a), y + arc * (1 - math.cos(a))
            c, s = math.cos(a), math.sin(a)
            t = (k * c, k * s, k * s, -k * c, cx - advance / 2 * c, cy - advance / 2 * s)
        else:
            t = (k, 0, 0, -k, left, y)
        glyphs[glyph].draw(TransformPen(pen, t))
        left += advance + track
    return pen.getCommands()


def text(value, name, size, x, y, fill, **options):
    return f'<path fill="{fill}" d="{outline(value, name, size, x, y, **options)}"/>'


def poly(points, fill, extra=""):
    return f'<path fill="{fill}" {extra} d="M{" L".join(f"{x:.1f} {y:.1f}" for x, y in points)}Z"/>'


def rays(cx, cy, r0, r1, count, fill, turn=0.0, share=0.5):
    out = []
    for i in range(count):
        a, w = turn + i * math.tau / count, math.tau / count * share / 2
        out.append("M" + " L".join(f"{cx + r * math.cos(b):.1f} {cy + r * math.sin(b):.1f}"
                                   for r, b in ((r0, a - w), (r1, a - w), (r1, a + w), (r0, a + w))) + "Z")
    return f'<path fill="{fill}" d="{"".join(out)}"/>'

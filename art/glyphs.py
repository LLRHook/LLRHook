"""Bake the letters the usage card needs, so GitHub Actions can draw it without fonts."""

import json
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from kit import font

FACES = {"big": "RammettoOne-Regular", "bold": "BarlowCondensed-Bold", "text": "BarlowCondensed-SemiBold"}
CHARS = "".join(map(chr, range(32, 127)))
baked = {}
for key, name in FACES.items():
    face, glyphs, cmap, upm = font(name)
    baked[key] = {}
    for char in CHARS if key != "big" else "0123456789.KMBT$,k":
        if ord(char) in cmap:
            pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.0f}")
            k = 1000 / upm
            glyphs[cmap[ord(char)]].draw(TransformPen(pen, (k, 0, 0, -k, 0, 0)))
            baked[key][char] = [round(face["hmtx"][cmap[ord(char)]][0] * k), pen.getCommands()]
out = Path(__file__).resolve().parent.parent / "scripts" / "glyphs.json"
out.write_text(json.dumps(baked, separators=(",", ":")) + "\n", encoding="utf-8")
print(f"{out.stat().st_size / 1024:.0f} KB")

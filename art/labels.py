"""Matchbox labels for the project shelf. Three inks each, printed slightly out of register."""

import math
from pathlib import Path

from kit import outline, poly, rays, text

OUT = Path(__file__).resolve().parent.parent / "assets" / "labels"
W, H = 360, 500
PAPER = "#fdf8ee"
SMALL, BOLD = "BarlowCondensed-Bold", "BarlowCondensed-Bold"
# two-frame flipbook, like a cheap printed animation
FLIP = ("<style>.a,.b{animation:f 1.1s steps(1) infinite}.b{animation-delay:-.55s}"
        "@keyframes f{0%{opacity:1}50%,100%{opacity:0}}"
        "@media(prefers-reduced-motion:reduce){.a,.b{animation:none}.b{opacity:0}}</style>")


def label(slug, alt, ground, dark, body, title, line, side, title_ink=PAPER, plate=None, line_ink=None):
    plate = plate or dark
    head = []
    for value, face, y, fit, size in title:
        head.append(f'<path fill="{dark}" transform="translate(3.5 3.5)" d="{outline(value, face, size, 180, y, anchor="middle", fit=fit)}"/>')
        head.append(f'<path fill="{title_ink}" d="{outline(value, face, size, 180, y, anchor="middle", fit=fit)}"/>')
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{alt}"><title>{alt}</title>{FLIP}
<defs><clipPath id="c"><rect x="13" y="13" width="334" height="420"/></clipPath>
<pattern id="h" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(38)"><circle cx="3.5" cy="3.5" r="1.7" fill="{dark}"/></pattern>
<pattern id="s" width="9" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="9" height="9" fill="#4a2a24"/><circle cx="4.5" cy="4.5" r="2.6" fill="#33191a"/></pattern>
<filter id="g" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency=".85" numOctaves="2" seed="{len(slug)}"/><feColorMatrix values="0 0 0 0 1  0 0 0 0 .97  0 0 0 0 .9  0 0 0 -9 3.1"/></filter></defs>
<rect width="{W}" height="{H}" rx="9" fill="{PAPER}"/><rect x="13" y="13" width="334" height="420" fill="{ground}"/>
<g clip-path="url(#c)">{body}</g>
{"".join(head)}
<rect x="13" y="389" width="334" height="44" fill="{plate}"/>
{text(line, BOLD, 25, 180, 420, line_ink or PAPER, anchor="middle", track=1.6)}
<rect x="13" y="446" width="334" height="41" fill="url(#s)"/>
<rect x="{180 - len(side) * 4.6 - 10:.0f}" y="455" width="{len(side) * 9.2 + 20:.0f}" height="23" fill="{PAPER}"/>
{text(side, SMALL, 16, 180, 472, "#33191a", anchor="middle", track=1.8)}
<rect width="{W}" height="{H}" rx="9" filter="url(#g)" opacity=".5"/>
</svg>'''
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{slug}.svg").write_text(svg, encoding="utf-8")


def linky():
    blue, navy, pink = "#2f49e0", "#131a56", "#ff9fc4"
    def link(x, y, turn, fill, gap=""):
        shape = 'x="-88" y="-46" width="176" height="92" rx="46"'
        return (f'<g transform="translate({x} {y}) rotate({turn})"><rect {shape} fill="none" stroke="{navy}" stroke-width="44"/>'
                f'<rect {shape} fill="none" stroke="{fill}" stroke-width="32" {gap}/>'
                f'<path d="M-46 -54H46" stroke="{PAPER}" stroke-width="5" stroke-linecap="round" opacity=".85"/></g>')
    plaster = (f'<g transform="translate(184 270) rotate(38)"><rect x="-62" y="-21" width="124" height="42" rx="21" fill="{PAPER}" stroke="{navy}" stroke-width="6"/>'
               f'<rect x="-21" y="-21" width="42" height="42" fill="{pink}" stroke="{navy}" stroke-width="5"/>'
               + "".join(f'<circle cx="{sx * dx}" cy="{dy}" r="2.6" fill="{navy}"/>' for sx in (-1, 1) for dx in (34, 46) for dy in (-7, 7)) + "</g>")
    def spark(cls, turn):
        return f'<g class="{cls}">{rays(182, 268, 138, 176, 14, PAPER, turn, .07)}</g>'
    body = (rays(180, 258, 0, 420, 18, "#4a62f0") + spark("a", .1) + spark("b", .32)
            + link(126, 218, 42, pink) + link(240, 322, 42, PAPER) + plaster)
    label("linky", "linky: mends broken links", blue, navy, body,
          [("linky", "Chango-Regular", 102, 296, 80)], "MENDS BROKEN LINKS", "SAFE IN ALL SERVERS")


def billington():
    teal, ink, mint, gold = "#1f8f86", "#12282b", "#dcebe4", "#f2b63c"
    zig = lambda y, up: " ".join(f"L{92 + k * 16} {y + (up if k % 2 else 0)}" for k in range(12))
    back = " ".join(f"L{92 + k * 16} {366 + (12 if k % 2 else 0)}" for k in range(11, -1, -1))
    paper = f"M92 172{zig(172, -12)}{back}Z"
    rows = "".join(f'<path d="M{x} {y}h{w}" stroke="#8fb0aa" stroke-width="8"/>' for x, y, w in [(114, 196, 132), (114, 226, 46), (114, 246, 38), (114, 266, 46), (114, 342, 60), (222, 342, 24)])
    def face(cls, tilt, glint):
        half = "M180 300C172 284 150 282 140 296 132 308 118 306 114 292 106 318 126 332 148 328 164 326 176 318 180 308Z"
        return (f'<g class="{cls}"><g transform="rotate({tilt} 180 304)"><path d="{half}" fill="{ink}"/><path d="{half}" fill="{ink}" transform="matrix(-1 0 0 1 360 0)"/></g>'
                f'<path d="M{glint} 252l22-26" stroke="{PAPER}" stroke-width="9" stroke-linecap="round"/></g>')
    coin = lambda x, y, r: (f'<circle cx="{x + 4}" cy="{y + 4}" r="{r}" fill="{ink}"/><circle cx="{x}" cy="{y}" r="{r}" fill="{gold}" stroke="{ink}" stroke-width="6"/>'
                            f'<circle cx="{x}" cy="{y}" r="{r - 10}" fill="none" stroke="{ink}" stroke-width="3" stroke-dasharray="5 5"/>')
    body = (rays(180, 262, 0, 420, 20, "#2aa399") + coin(58, 336, 27) + coin(306, 330, 30) + coin(50, 200, 20) + coin(312, 196, 22)
            + f'<g transform="rotate(-4 180 270)"><path d="{paper}" fill="{ink}" transform="translate(8 8)"/><path d="{paper}" fill="{mint}" stroke="{ink}" stroke-width="8" stroke-linejoin="round"/>{rows}'
            f'<circle cx="214" cy="240" r="31" fill="#a9d3cb" stroke="{ink}" stroke-width="9"/><circle cx="216" cy="244" r="6" fill="{ink}"/>'
            f'<path d="M245 250q22 26 8 78" fill="none" stroke="{ink}" stroke-width="5"/>' + face("a", -3, 196) + face("b", 4, 202) + "</g>")
    label("billington", "billington: splits the bill", teal, ink, body,
          [("billington", "Shrikhand-Regular", 104, 306, 78)], "SPLITS THE BILL", "NO ACCOUNTS NEEDED")


for draw in (linky, billington):
    draw()

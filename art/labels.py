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


def citybase():
    yellow, black, red = "#ffc71f", "#1d1522", "#f0432a"
    hexes, size, k = [], 33, .56
    def tower(cx, cy, height, top, left, right, lit=0):
        p = [(cx + size * math.cos(math.radians(a)), cy + size * k * math.sin(math.radians(a))) for a in range(0, 360, 60)]
        up = lambda q: (q[0], q[1] - height)
        out = [poly([p[3], p[2], up(p[2]), up(p[3])], left), poly([p[2], p[1], up(p[1]), up(p[2])], right),
               poly([p[1], p[0], up(p[0]), up(p[1])], left), poly([up(q) for q in p], top)]
        out.append(f'<path fill="none" stroke="{black}" stroke-width="3" stroke-linejoin="round" d="M' + " L".join(f"{x:.1f} {y:.1f}" for x, y in
                   [p[3], up(p[3]), up(p[4]), up(p[5]), up(p[0]), p[0], p[1], p[2], p[3], up(p[3]), up(p[2]), up(p[1]), up(p[0])]) + f'M{p[2][0]:.1f} {p[2][1]:.1f}V{p[2][1] - height:.1f}M{p[1][0]:.1f} {p[1][1]:.1f}V{p[1][1] - height:.1f}"/>')
        for row in range(int(height // 19)):
            for col in range(2):
                y = cy + size * k * .87 - height + 13 + row * 19
                cls = ' class="a"' if (row * 5 + col * 3 + lit) % 7 == 0 else ""
                out.append(f'<rect{cls} x="{cx - 11 + col * 13:.1f}" y="{y:.1f}" width="8" height="10" fill="{yellow if right != yellow else black}"/>')
        return "".join(out)
    plan = [(-1, -2, 60), (0, -2, 118), (1, -2, 44), (-2, -1, 40), (-1, -1, 96), (0, -1, 160), (1, -1, 82), (2, -1, 30),
            (-2, 0, 74), (-1, 0, 36), (0, 0, 66), (1, 0, 122), (2, 0, 56), (-1, 1, 52), (0, 1, 26), (1, 1, 40)]
    for q, r, height in plan:
        cx, cy = 180 + q * size * 1.53, 308 + (r + (q % 2) * .5) * size * k * 1.8
        hexes.append((cy, cx, height))
    city = ""
    for i, (cy, cx, height) in enumerate(sorted(hexes)):
        tone = i % 3
        city += tower(cx, cy, height, (PAPER, red, PAPER)[tone], (red, black, red)[tone], (black, red, black)[tone], i)
    flag = f'<path d="M180 88v54" stroke="{black}" stroke-width="4"/>'
    body = (rays(180, 236, 0, 420, 24, "#ff9d12") + f'<circle cx="180" cy="232" r="122" fill="{red}"/><circle cx="180" cy="232" r="122" fill="url(#h)" opacity=".28"/>'
            + city)
    label("citybase", "citybase: your repo, but a city", yellow, black, body,
          [("CITYBASE", "DelaGothicOne-Regular", 78, 312, 60)], "YOUR REPO, BUT A CITY", "AGENTS LIVE HERE")


def mailit():
    red, black, sky = "#e8352b", "#1c1416", "#ffd9c9"
    wing_up = "M146 240C104 206 78 160 84 118c14 20 28 28 42 32-6-20-4-38 6-52 10 24 22 36 38 46 0-14 4-26 12-34 18 38 26 84 12 134z"
    wing_down = "M150 236C104 236 62 262 44 302c22-6 36-4 50 0-10 12-14 26-12 42 18-18 34-26 52-30-4 12-2 24 4 36 32-26 58-62 66-108z"
    def bird(cls, wing):
        return (f'<g class="{cls}"><path d="{wing}" fill="{PAPER}" stroke="{black}" stroke-width="7" stroke-linejoin="round"/>'
                f'<path d="{wing}" fill="url(#h)" opacity=".4"/></g>')
    body = (rays(196, 236, 0, 440, 20, "#f4553f")
            + f'<g transform="translate(4 34) scale(.97 .95)"><path d="M92 262 34 236l12 34-24 22 74-4z" fill="{black}"/>'
            f'<path d="M84 262c22-40 72-58 122-46 14-32 34-48 58-46 26 2 40 22 38 46l34 14-38 12c-8 54-58 86-116 78-46-6-80-28-98-58z" fill="{black}"/>'
            f'<path d="M92 262c22-34 68-50 118-38 14-30 32-46 54-46 22 2 34 20 32 42-6 56-52 92-112 86-42-4-74-20-92-44z" fill="{sky}"/>'
            f'<path d="M206 224c14-30 34-46 56-46 24 2 34 20 32 44-24 12-62 14-88 2z" fill="{black}"/>'
            f'<circle cx="268" cy="206" r="11" fill="{PAPER}"/><circle cx="270" cy="206" r="5" fill="{black}"/>'
            f'<path d="m300 214 36 16-38 10z" fill="#ffb01f" stroke="{black}" stroke-width="4" stroke-linejoin="round"/>'
            + bird("a", wing_up) + bird("b", wing_down)
            + f'<g transform="rotate(9 292 300)"><rect x="238" y="260" width="106" height="72" fill="{PAPER}" stroke="{black}" stroke-width="7"/>'
            f'<path d="m240 262 51 40 51-40" fill="none" stroke="{black}" stroke-width="6"/><rect x="317" y="306" width="18" height="18" fill="{red}"/></g></g>')
    label("mailit", "mailit: self-hosted email", red, black, body,
          [("mailit", "BagelFatOne-Regular", 98, 262, 80)], "EMAIL, SELF HOSTED", "369 TESTS INSIDE")


def mad():
    pink, black, red = "#ffb3cd", "#25101c", "#ea2f2c"
    def steam(cls, s, dy):
        puff = lambda x, y, r: f'<circle cx="{x}" cy="{y}" r="{r}" fill="{PAPER}" stroke="{black}" stroke-width="6"/>'
        side = lambda m: f'<g transform="translate(180 0) scale({m} 1)">{puff(136 + s, 226 + dy, 16)}{puff(150 + s, 200 + dy, 20)}{puff(134 + s, 178 + dy, 15)}</g>'
        return f'<g class="{cls}">{side(1)}{side(-1)}</g>'
    teeth = "".join(f'<path d="M{x} 322v30" stroke="{black}" stroke-width="5"/>' for x in (148, 164, 180, 196, 212))
    body = (rays(180, 268, 0, 420, 16, "#ff94b8") + steam("a", 0, 0) + steam("b", 8, -14)
            + f'<ellipse cx="180" cy="276" rx="112" ry="104" fill="{black}"/><ellipse cx="180" cy="274" rx="104" ry="97" fill="{red}"/>'
            f'<path d="M258 210a104 97 0 0 1-150 128 120 110 0 0 0 150-128z" fill="url(#h)" opacity=".55"/>'
            f'<path d="M104 216l62 32M256 216l-62 32" stroke="{black}" stroke-width="17" stroke-linecap="round"/>'
            f'<path d="M112 262q28-14 54 4-10 26-30 24-20-2-24-28zM248 262q-28-14-54 4 10 26 30 24 20-2 24-28z" fill="{PAPER}" stroke="{black}" stroke-width="6"/>'
            f'<circle cx="146" cy="272" r="7" fill="{black}"/><circle cx="214" cy="272" r="7" fill="{black}"/>'
            f'<rect x="128" y="320" width="104" height="34" rx="14" fill="{PAPER}" stroke="{black}" stroke-width="7"/>{teeth}<path d="M130 337h100" stroke="{black}" stroke-width="5"/>'
            f'<path d="M214 190l12-16 4 14 16-6-8 16" fill="none" stroke="{black}" stroke-width="7" stroke-linejoin="round" stroke-linecap="round"/>')
    label("what-made-em-so-mad", "what made em so mad: finds the moment a streamer lost it", pink, black, body,
          [("what made em", "Shrikhand-Regular", 66, 272, 50), ("so mad", "Shrikhand-Regular", 136, 258, 80)],
          "FINDS THE RAGE", "KEEP AWAY FROM CHAT", title_ink=red)


def appshot():
    green, black, mint, yellow = "#0c7f5c", "#0d1f1b", "#b8f0d2", "#ffc62b"
    lashes = "".join(f'<path d="M{180 + 66 * math.cos(a):.1f} {278 + 66 * math.sin(a):.1f}L{180 + 80 * math.cos(a):.1f} {278 + 80 * math.sin(a):.1f}" stroke="{black}" stroke-width="7"/>'
                     for a in [math.radians(d) for d in range(0, 360, 30)])
    def flash(cls, r, turn):
        return f'<g class="{cls}">{rays(276, 168, 14, r, 8, yellow, turn, .42)}<circle cx="276" cy="168" r="17" fill="{PAPER}"/></g>'
    body = (rays(180, 270, 0, 430, 20, "#158f69", .1) + flash("a", 70, 0) + flash("b", 48, .39)
            + f'<path d="M116 200l14-34h64l14 34z" fill="{black}"/><rect x="42" y="192" width="276" height="180" rx="22" fill="{black}"/>'
            f'<rect x="52" y="202" width="256" height="160" rx="14" fill="{mint}"/><path d="M52 316h256v32a14 14 0 0 1-14 14H66a14 14 0 0 1-14-14z" fill="url(#h)" opacity=".7"/>'
            f'<rect x="246" y="190" width="54" height="26" rx="5" fill="{PAPER}" stroke="{black}" stroke-width="7"/><circle cx="78" cy="228" r="11" fill="{yellow}" stroke="{black}" stroke-width="5"/>'
            f'<circle cx="180" cy="278" r="82" fill="{PAPER}" stroke="{black}" stroke-width="8"/>{lashes}'
            f'<path d="M122 278q58-62 116 0-58 62-116 0z" fill="{PAPER}" stroke="{black}" stroke-width="8" stroke-linejoin="round"/>'
            f'<circle cx="180" cy="278" r="27" fill="{green}" stroke="{black}" stroke-width="6"/>'
            f'<rect x="170" y="262" width="20" height="33" rx="4" fill="{black}"/><circle cx="191" cy="265" r="6" fill="{PAPER}"/>')
    label("appshot", "appshot: app store screenshots", green, black, body,
          [("appshot", "RammettoOne-Regular", 96, 296, 70)], "APP STORE GLAMOUR SHOTS", "NO STUDIO REQUIRED")


def shorts():
    sky, navy, red = "#8fd3f4", "#14204a", "#f23b35"
    garment = "M112 168H248L272 344 194 352 180 262 166 352 88 344Z"
    dots = "".join(f'<circle cx="{x + (y // 26 % 2) * 14}" cy="{y}" r="6" fill="{red}"/>' for y in range(196, 352, 26) for x in range(92, 280, 28))
    ban = (f'<circle cx="180" cy="262" r="116" fill="none" stroke="{navy}" stroke-width="36"/><path d="M98 180 262 344" stroke="{navy}" stroke-width="36"/>'
           f'<circle cx="180" cy="262" r="116" fill="none" stroke="{red}" stroke-width="24"/><path d="M99 181 261 343" stroke="{red}" stroke-width="24"/>')
    wiggle = lambda cls, a: f'<g class="{cls}" transform="rotate({a} 180 262)"><path d="{garment}" fill="#ffd23d" stroke="{navy}" stroke-width="8" stroke-linejoin="round"/><g clip-path="url(#k)">{dots}</g><path d="M112 190H250M180 190v72" stroke="{navy}" stroke-width="6"/><path d="M170 190q-10 34-22 26M190 190q10 34 22 26" fill="none" stroke="{navy}" stroke-width="5"/></g>'
    body = (rays(180, 262, 0, 420, 18, "#a9e0fa") + f'<clipPath id="k"><path d="{garment}"/></clipPath>' + f'<g transform="translate(9 9) scale(.95)">' + wiggle("a", -4) + wiggle("b", 4) + ban + "</g>")
    label("fix-youtube", "fix-youtube: hides shorts", sky, navy, body,
          [("fix youtube", "LilitaOne-Regular", 92, 300, 60)], "ABSOLUTELY NO SHORTS", "WATCH LESS. OR DONT.".replace("DONT", "DON'T"))


for draw in (linky, citybase, mailit, mad, appshot, shorts):
    draw()

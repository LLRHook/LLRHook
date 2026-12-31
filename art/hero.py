"""hi, i'm victor. Laid out in matches. Sometimes it lights."""

import argparse
import math
import os
import random
import tempfile
from collections import OrderedDict
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "assets" / "hero.svg"
W, H, LOOP = 1200, 430, 16.0
BASE, X, A = 318, 122, 196          # baseline, x-height, ascender height

# every stroke is one match: (x1, y1) tail to (x2, y2) head, y measured up from the baseline
LETTERS = [
    ("h", 104, [((0, 0), (0, 94)), ((3, 100), (0, A)), ((8, 88), (68, X)), ((78, 112), (80, 0))]),
    ("i", 34, [((0, 0), (0, X))]),
    (",", 60, [((-14, -40), (6, 14))]),
    ("i", 36, [((0, 0), (0, X))]),
    ("'", 34, [((0, 130), (10, A))]),
    ("m", 164, [((0, 0), (0, X)), ((8, 88), (54, X)), ((64, 0), (62, 112)), ((72, 88), (118, X)), ((128, 112), (128, 0))]),
    (" ", 40, []),
    ("v", 118, [((44, 0), (0, X)), ((50, 0), (96, X))]),
    ("i", 36, [((0, 0), (0, X))]),
    ("c", 104, [((74, 116), (10, 92)), ((2, 88), (6, 26)), ((12, 16), (78, 4))]),
    ("t", 90, [((30, 0), (30, 176)), ((-6, 118), (70, 122))]),
    ("o", 116, [((34, 0), (0, 58)), ((4, 66), (42, X + 2)), ((52, X), (86, 62)), ((82, 54), (44, 0))]),
    ("r", 66, [((0, 0), (0, X)), ((8, 84), (62, 118))]),
]
DOTS = {1: (0, 160), 3: (0, 160), 8: (0, 160)}   # loose match heads over the i's
DUD = 8                                           # victor's i needs a second try
START, PER = 2.5, 0.0052                          # seconds before it catches, seconds per pixel


def pct(seconds):
    value = f"{max(0, min(100, seconds / LOOP * 100)):.2f}".rstrip("0").rstrip(".")
    return f"{value}%"


def frames(name, stops):
    grouped = OrderedDict()
    for t, body in stops:
        grouped.setdefault(body, []).append(pct(t))
    return f"@keyframes {name}{{" + "".join(f"{','.join(times)}{{{body}}}" for body, times in grouped.items()) + "}"


def render():
    rng = random.Random(8)
    css, wood, fires, glows, smoke = [], [], [], [], []
    total = sum(w for _, w, _ in LETTERS)
    cursor, index = (W - total) / 2 + 10, 0

    def flame(x, y, size, key, lit, out):
        """A flame that catches at `lit` and dies at `out`."""
        beat = rng.uniform(.34, .62)
        s = size / 100
        css.append(frames(f"l{key}", [(0, "opacity:0;transform:scale(.1)"), (lit, "opacity:0;transform:scale(.1)"),
                                      (lit + .12, "opacity:1;transform:scale(1.5)"), (lit + .5, "opacity:1;transform:scale(1)"),
                                      (out - 1.1, "opacity:1;transform:scale(.92)"), (out, "opacity:0;transform:scale(.15)"), (LOOP, "opacity:0;transform:scale(.1)")]))
        fires.append(
            f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.2f})"><g class="l" style="animation-name:l{key}">'
            f'<use class="k" href="#f" style="animation-duration:{beat:.2f}s;animation-delay:-{rng.random():.2f}s"/></g></g>')

    def stick(x1, y1, x2, y2, key, lit, out):
        """Tail to head. Wood on top of its own charred copy, which shows once the wood burns away."""
        length, turn = math.hypot(x2 - x1, y2 - y1), math.degrees(math.atan2(y2 - y1, x2 - x1))
        burn = out - lit - .8
        css.append(frames(f"w{key}", [(0, "transform:none"), (lit + .5, "transform:none"), (lit + .5 + burn, "transform:scaleX(.16)"),
                                      (LOOP - 1.4, "transform:scaleX(.16);opacity:1"), (LOOP - 1.39, "transform:none;opacity:0"), (LOOP, "transform:none;opacity:1")]))
        css.append(frames(f"r{key}", [(0, "opacity:1"), (lit + .1, "opacity:1"), (lit + .7, "opacity:0"), (LOOP - 1.4, "opacity:0"), (LOOP, "opacity:1")]))
        css.append(frames(f"e{key}", [(0, "opacity:0"), (lit + 1, "opacity:0"), (lit + 1.6, "opacity:1"), (out, "opacity:1"), (out + 2.4, "opacity:0"), (LOOP, "opacity:0")]))
        bend = rng.uniform(-5, 5)
        wood.append(
            f'<g transform="translate({x1:.1f} {y1:.1f}) rotate({turn:.1f})">'
            f'<rect x="2" y="1" width="{length:.1f}" height="11" rx="2" fill="#000" opacity=".5"/>'
            f'<path class="c1" d="M0 0Q{length * .6:.1f} {bend:.1f} {length:.1f} {-bend * .6:.1f}"/>'
            f'<path class="c2" d="M4 -1.6Q{length * .6:.1f} {bend - 1.6:.1f} {length - 3:.1f} {-bend * .6 - 1.6:.1f}"/>'
            f'<path class="e" style="animation-name:e{key}" d="M{length * .3:.1f} {bend * .5:.1f}Q{length * .7:.1f} {bend:.1f} {length:.1f} {-bend * .6:.1f}"/>'
            f'<g class="w" style="animation-name:w{key}"><rect y="-5.5" width="{length:.1f}" height="11" rx="1.5" fill="#d9a868"/><rect y="-5.5" width="{length:.1f}" height="4" rx="1.5" fill="#f3cf97"/><rect y="2.6" width="{length:.1f}" height="2.9" fill="#a9743c"/></g>'
            f'<use class="r" href="#h" x="{length:.1f}" style="animation-name:r{key}"/></g>')

    for number, (letter, advance, strokes) in enumerate(LETTERS):
        left = cursor
        for (ax, ay), (bx, by) in strokes:
            j = lambda: rng.uniform(-2.2, 2.2)
            x1, y1, x2, y2 = left + ax + j(), BASE - ay + j(), left + bx + j(), BASE - by + j()
            lit = START + (min(x1, x2) - (W - total) / 2) * PER + rng.uniform(0, .16)
            out = 11.2 + (x1 - 100) * .0011 + rng.uniform(-.5, .5)
            if number == DUD:
                lit += 2.5
            stick(x1, y1, x2, y2, index, lit, out)
            flame(x2, y2, rng.uniform(56, 70), f"{index}a", lit, out)
            if math.hypot(x2 - x1, y2 - y1) > 88:      # long matches carry a second flame down the wood
                flame(x2 + (x1 - x2) * .5, y2 + (y1 - y2) * .5, rng.uniform(34, 44), f"{index}b", lit + 1.1, out - .4)
            if index % 3 == 0:
                smoke.append(f'<g transform="translate({x2:.0f} {y2:.0f})"><path class="s" style="animation-delay:{out - .1:.2f}s" d="M0 0C-16-24 14-40 0-66S10-104 0-122"/></g>')
            index += 1
        if number in DOTS:
            dx, dy = DOTS[number]
            cx, cy = left + dx, BASE - dy
            lit = START + (cx - (W - total) / 2) * PER + .3 + (2.5 if number == DUD else 0)
            css.append(frames(f"d{number}", [(0, "opacity:1"), (lit, "opacity:1"), (lit + .5, "opacity:0"), (LOOP - 1.4, "opacity:0"), (LOOP, "opacity:1")]))
            wood.append(f'<circle cx="{cx:.0f}" cy="{cy}" r="9" fill="#2b2422"/><g class="r" style="animation-name:d{number}"><circle cx="{cx:.0f}" cy="{cy}" r="11" fill="#d8262c"/><ellipse cx="{cx - 2:.0f}" cy="{cy - 4}" rx="5" ry="3" fill="#ff8078"/></g>')
            flame(cx, cy, 50, f"d{number}", lit, 11.4)
        if strokes:
            lit = START + (left - (W - total) / 2) * PER + (2.5 if number == DUD else 0)
            css.append(frames(f"g{number}", [(0, "opacity:0"), (lit, "opacity:0"), (lit + .3, "opacity:1"), (10.6, "opacity:.9"), (12.4, "opacity:0"), (LOOP, "opacity:0")]))
            glows.append(f'<ellipse class="g" style="animation-name:g{number}" cx="{left + advance * .4:.0f}" cy="{BASE - 60}" rx="250" ry="215" fill="url(#o)"/>')
        cursor += advance

    first = (W - total) / 2 + 10

    def spark(x, y, at):
        lines = "".join(f"M{math.cos(a) * r0:.0f} {math.sin(a) * r0:.0f}L{math.cos(a) * r1:.0f} {math.sin(a) * r1:.0f}"
                        for a, r0, r1 in ((i * math.tau / 11 + rng.uniform(-.2, .2), rng.uniform(12, 20), rng.uniform(30, 58)) for i in range(11)))
        return f'<g transform="translate({x:.0f} {y:.0f})"><path class="p" style="animation-delay:{at:.2f}s" d="{lines}"/></g>'

    dud_x = first + sum(w for _, w, _ in LETTERS[:DUD])
    sparks = "".join([spark(first, BASE - 94, .8), spark(first, BASE - 94, 1.65), spark(first, BASE - 94, 2.44),
                      spark(dud_x, BASE - X, START + (dud_x - first) * PER + .2), spark(dud_x, BASE - X, START + (dud_x - first) * PER + 1.3)])
    css.append(frames("sm", [(0, "opacity:0;transform:none"), (.6, "opacity:.5;transform:translateY(-26px)"),
                             (2.7, "opacity:0;transform:translateY(-120px) scaleX(2.4)"), (2.71, "opacity:0;transform:none"), (LOOP, "opacity:0;transform:none")]))
    css.append(frames("sp", [(0, "opacity:0;transform:scale(.2)"), (.04, "opacity:1;transform:scale(.6)"),
                             (.26, "opacity:0;transform:scale(1.3)"), (.27, "opacity:0;transform:scale(.2)"), (LOOP, "opacity:0;transform:scale(.2)")]))
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="hi, i'm victor, spelled in matches that catch fire"><title>hi, i'm victor</title>
<style>.l,.w,.r,.e,.g,.s,.p{{animation-duration:{LOOP:g}s;animation-iteration-count:infinite;animation-timing-function:linear}}
.k{{animation:k .5s ease-in-out infinite alternate}}@keyframes k{{0%{{transform:scale(1,.94) skewX(-5deg)}}50%{{transform:scale(.93,1.08) skewX(2deg)}}100%{{transform:scale(1.05,1) skewX(6deg)}}}}
.g,.e,.s,.p{{opacity:0}}.w{{transform-origin:0 0}}
.c1,.c2,.e,.s{{stroke-linecap:round;fill:none}}.c1{{stroke:#2b2422;stroke-width:7.5}}.c2{{stroke:#51423b;stroke-width:1.8}}
.e{{stroke:#ff4a12;stroke-width:3.6;stroke-dasharray:9 5 3 7}}.s{{animation-name:sm;stroke:#8d8791;stroke-width:5}}.p{{animation-name:sp;stroke:#ffd98a;stroke-width:4;stroke-linecap:round}}
@media(prefers-reduced-motion:reduce){{.l,.w,.r,.e,.g,.s,.p,.k{{animation:none}}.g{{opacity:1}}}}
{"".join(css)}</style>
<defs><radialGradient id="o"><stop offset="0" stop-color="#ff7a1c" stop-opacity=".34"/><stop offset=".5" stop-color="#e2430f" stop-opacity=".13"/><stop offset="1" stop-color="#c02a08" stop-opacity="0"/></radialGradient>
<radialGradient id="v" cx=".5" cy=".55" r=".75"><stop offset="0" stop-color="#1d1820"/><stop offset="1" stop-color="#0c0a0f"/></radialGradient>
<g id="f"><path fill="#ff6a1f" d="M0 14C-30 10-32-24-16-52-8-68 2-82 0-108 22-84 36-46 28-14 24 4 12 14 0 14Z"/><path fill="#ffb52e" d="M0 12C-20 8-22-16-11-38-4-50 2-60 2-78 16-58 24-32 19-10 16 4 9 12 0 12Z"/><path fill="#fff3c4" d="M0 10C-11 7-12-8-6-22-2-30 1-36 2-46 9-34 13-20 10-6 8 4 5 10 0 10Z"/></g>
<g id="h"><ellipse rx="13" ry="9.5" fill="#d8262c"/><ellipse cx="1" cy="-3.4" rx="6.5" ry="2.7" fill="#ff8078"/></g></defs>
<rect width="{W}" height="{H}" rx="14" fill="url(#v)"/>{"".join(glows)}{"".join(wood)}{"".join(fires)}{"".join(smoke)}{sparks}
</svg>'''
    return svg, index, total


def _write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
        os.replace(tmp_path, path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    svg, index, total = render()
    _write_atomic(args.out, svg)
    print(f"{len(svg) / 1024:.0f} KB, {index} matches, text width {total}")


if __name__ == "__main__":
    main()

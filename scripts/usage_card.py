#!/usr/bin/env python3
"""Draw the last 30 days of token usage as a book of matches, one match per day.

Reads every machine's ledger in data/usage/ and writes assets/usage-{dark,light}.svg.
"""

import argparse
import json
import math
import random
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

REPO = Path(__file__).resolve().parent.parent
GLYPHS = json.loads((Path(__file__).resolve().parent / "glyphs.json").read_text(encoding="utf-8"))
DAYS, W, H = 30, 840, 500
TOOLS = {"claude": "Claude Code", "codex": "Codex", "antigravity": "Gemini"}
THEMES = {
    "dark": {"ink": "#f3ede4", "soft": "#a59d95", "char": "#3b3533", "edge": "#6a5d57", "shade": "#000000"},
    "light": {"ink": "#1f1a1c", "soft": "#6b6260", "char": "#2a2423", "edge": "#5d504a", "shade": "#c9beb2"},
}
TINT = {"claude": "#f0632d", "codex": "#2f6fe0", "antigravity": "#17996b"}


def words(value, face, size, x, y, fill, anchor="start", track=0.0):
    k, chars = size / 1000, [GLYPHS[face][c] for c in str(value)]
    width = sum(advance * k + track for advance, _ in chars) - track
    x -= {"start": 0, "middle": width / 2, "end": width}[anchor]
    out = []
    for advance, path in chars:
        if path:
            out.append(f'<path transform="translate({x:.1f} {y:.1f}) scale({k:.4f})" d="{path}"/>')
        x += advance * k + track
    return f'<g fill="{fill}">{"".join(out)}</g>'


def short(n):
    for size, unit in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if n >= size:
            return f"{float(f'{n / size:.3g}'):g}{unit}"
    return str(n)


def load(folder, start, end):
    days, tools, models, cost = Counter(), Counter(), Counter(), 0.0
    ledgers = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(folder.glob("*.json"))]
    for ledger in ledgers:
        for day, tool, model, *counts, usd in ledger["rows"]:
            if start <= date.fromisoformat(day) <= end:
                n = sum(counts)
                days[day] += n
                tools[tool] += n
                models[(tool, model)] += n
                cost += usd
    updated = max(datetime.fromisoformat(ledger["updated"]) for ledger in ledgers).date()
    return {"days": [days[(start + timedelta(days=i)).isoformat()] for i in range(DAYS)], "tools": tools,
            "models": models, "cost": cost, "total": sum(days.values()), "machines": len(ledgers),
            "start": start, "end": end, "updated": updated}


def draw(s, theme):
    c, out = THEMES[theme], []
    peak = max(s["days"]) or 1
    left, step, foot, tall = 50, 25.4, 376, 208
    day_name = lambda d: f"{d:%b} {d.day}".lower()

    out.append(words(short(s["total"]), "big", 74, 24, 82, c["ink"]))
    out.append(words("tokens burned in 30 days", "bold", 23, 27, 114, c["ink"]))
    facts = [(f"${s['cost']:,.0f}", "at API prices"), (short(peak), f"hottest day, {day_name(s['start'] + timedelta(days=s['days'].index(peak)))}")]
    for i, (value, label) in enumerate(facts):
        x = 816 - (len(facts) - 1 - i) * 168
        out.append(words(value, "bold", 34, x, 62, c["ink"], "end"))
        out.append(words(label, "text", 17, x, 86, c["soft"], "end"))

    for i, tokens in enumerate(s["days"]):
        rng = random.Random((s["start"] + timedelta(days=i)).toordinal())   # a day keeps its shape
        x, burned = left + i * step, tokens / peak
        lean = rng.uniform(-1.4, 1.4)
        keep = tall * (1 - burned * .93)
        top = foot - keep
        stick = [f'<g transform="rotate({lean:.2f} {x:.1f} {foot})">']
        if tokens < peak * .004:      # untouched
            top = foot - tall
            stick.append(f'<rect x="{x - 5.5:.1f}" y="{top:.1f}" width="11" height="{tall + 14}" fill="#e2b678"/><rect x="{x - 5.5:.1f}" y="{top:.1f}" width="4" height="{tall + 14}" fill="#f4d6a2"/>'
                         f'<rect x="{x - 8:.1f}" y="{top - 9:.1f}" width="16" height="27" rx="7.5" fill="#dc2a2e"/><rect x="{x - 4.8:.1f}" y="{top - 5:.1f}" width="4" height="13" rx="2" fill="#ff8c84"/>')
        else:
            length = max(foot - tall - 6 - top, -tall - 6)
            curl = rng.choice((-1, 1)) * min(15, 4 + burned * 15) * rng.uniform(.7, 1.1)
            tip = (x + curl, top + length * rng.uniform(.88, 1))
            bend = f'M{x:.1f} {top + 3:.1f}C{x - curl * .5:.1f} {top + length * .35:.1f} {x + curl * 1.3:.1f} {top + length * .6:.1f} {tip[0]:.1f} {tip[1]:.1f}'
            stick.append(f'<path d="{bend}" stroke="{c["char"]}" stroke-width="7.5" stroke-linecap="round" fill="none"/>'
                         f'<path d="{bend}" stroke="{c["edge"]}" stroke-width="1.5" stroke-linecap="round" fill="none" transform="translate(-1.6 0)"/>'
                         f'<ellipse cx="{tip[0]:.1f}" cy="{tip[1]:.1f}" rx="6" ry="8" fill="{c["char"]}"/>'
                         f'<rect x="{x - 5.5:.1f}" y="{top:.1f}" width="11" height="{keep + 14:.1f}" fill="#e2b678"/><rect x="{x - 5.5:.1f}" y="{top:.1f}" width="4" height="{keep + 14:.1f}" fill="#f4d6a2"/>'
                         f'<path d="M{x - 5.5:.1f} {top + 15:.1f}V{top - 2:.1f}q3-5 5.5-2t5.5 0V{top + 10:.1f}q-3 7-5.5 2t-5.5 3Z" fill="{c["char"]}"/>'
                         f'<path class="e" style="animation-delay:-{rng.uniform(0, 3):.1f}s" d="M{x - 5:.1f} {top + 14:.1f}q3-6 5.5-2t5-2" stroke="#ff5a1a" stroke-width="2.6" fill="none"/>')
        stick.append("</g>")
        if i == DAYS - 1 and tokens >= peak * .004:     # today is still burning
            stick.append(f'<g transform="translate({x:.1f} {top + 6:.1f}) scale(.42)"><g class="k"><path fill="#ff6a1f" d="M0 14C-30 10-32-24-16-52-8-68 2-82 0-108 22-84 36-46 28-14 24 4 12 14 0 14Z"/>'
                         '<path fill="#ffb52e" d="M0 12C-20 8-22-16-11-38-4-50 2-60 2-78 16-58 24-32 19-10 16 4 9 12 0 12Z"/><path fill="#fff3c4" d="M0 10C-11 7-12-8-6-22-2-30 1-36 2-46 9-34 13-20 10-6 8 4 5 10 0 10Z"/></g></g>')
        out.append("".join(stick))

    out.append(f'<rect x="24" y="{foot}" width="792" height="50" rx="4" fill="#e23a2e"/><rect x="24" y="{foot}" width="792" height="6" fill="#ff7463"/><rect x="24" y="{foot + 41}" width="792" height="9" rx="4" fill="#b5251f"/>')
    for x in (300, 540):
        out.append(f'<rect x="{x - 17}" y="{foot + 11}" width="34" height="5" rx="2.5" fill="#8d1b17"/><rect x="{x - 17}" y="{foot + 9}" width="34" height="5" rx="2.5" fill="#e9e4e0"/>')
    for i in range(1, DAYS, 7):
        out.append(words(day_name(s["start"] + timedelta(days=i)), "bold", 17, left + i * step, foot + 33, "#fff4e6", "middle"))

    x, total = 24.0, sum(s["tools"].values()) or 1
    for tool, n in s["tools"].most_common():
        width = 792 * n / total
        out.append(f'<rect x="{x:.1f}" y="446" width="{max(width - 3, 1):.1f}" height="9" fill="{TINT.get(tool, c["soft"])}"/>')
        x += width
    x = 24.0
    for tool, n in s["tools"].most_common():
        name, share = TOOLS.get(tool, tool), f"{n / total * 100:.0f}%" if n / total >= .01 else "<1%"
        out.append(f'<rect x="{x:.1f}" y="470" width="11" height="11" fill="{TINT.get(tool, c["soft"])}"/>' + words(f"{name} {share}", "bold", 18, x + 18, 482, c["ink"]))
        x += 36 + sum(GLYPHS["bold"][ch][0] for ch in f"{name} {share}") * .018
    (_, model), n = s["models"].most_common(1)[0]
    out.append(words(f"mostly {model}, {short(n)}", "text", 18, 816, 482, c["soft"], "end"))

    title = f'{short(s["total"])} tokens burned from {s["start"]} to {s["end"]}, about ${s["cost"]:,.0f} at API prices. One match per day; more burned means more tokens.'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{title}"><title>{title}</title>'
            "<style>.e{animation:e 3s ease-in-out infinite}@keyframes e{0%,100%{opacity:.25}50%{opacity:1}}.k{animation:k .5s ease-in-out infinite alternate}"
            "@keyframes k{0%{transform:scale(1,.94) skewX(-5deg)}50%{transform:scale(.93,1.08) skewX(2deg)}100%{transform:scale(1.05,1) skewX(6deg)}}"
            "@media(prefers-reduced-motion:reduce){.e,.k{animation:none}}</style>" + "".join(out) + "</svg>\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=REPO / "data" / "usage")
    parser.add_argument("--out", type=Path, default=REPO / "assets")
    args = parser.parse_args()
    # end on the last day any machine reported, so a quiet week does not drain the card
    updated = max(datetime.fromisoformat(json.loads(p.read_text(encoding="utf-8"))["updated"]) for p in args.data.glob("*.json"))
    end = updated.astimezone(ZoneInfo("America/New_York")).date()
    summary = load(args.data, end - timedelta(days=DAYS - 1), end)
    for theme in THEMES:
        (args.out / f"usage-{theme}.svg").write_text(draw(summary, theme), encoding="utf-8", newline="\n")
    print(f'{short(summary["total"])} tokens from {summary["machines"]} machines, ${summary["cost"]:,.0f}')


if __name__ == "__main__":
    main()

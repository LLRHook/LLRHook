#!/usr/bin/env python3
"""Draw the last 30 days of token usage as a book of matches, one match per day.

Reads every machine's ledger in data/usage/ and writes assets/usage-{dark,light}.svg.
"""

import argparse
import json
import math
import os
import random
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

REPO = Path(__file__).resolve().parent.parent
GLYPHS = json.loads((Path(__file__).resolve().parent / "glyphs.json").read_text(encoding="utf-8"))
DAYS, W, H = 30, 840, 560
TOOLS = {"claude": "Claude Code", "codex": "Codex", "antigravity": "Gemini"}
THEMES = {
    "dark": {"ink": "#f3ede4", "soft": "#a59d95", "char": "#3b3533", "edge": "#6a5d57", "shade": "#000000"},
    "light": {"ink": "#1f1a1c", "soft": "#6b6260", "char": "#2a2423", "edge": "#5d504a", "shade": "#c9beb2"},
}
TINT = {"claude": "#f0632d", "codex": "#2f6fe0", "antigravity": "#17996b"}
XML_ATTR_ENTITIES = {'"': "&quot;"}
# Scale the outlined labels about their alignment points inside a narrow <img>.
# The match positions and the lengths of the bars always use the same coordinates.
NARROW = (
    "@media(max-width:520px){.start,.end,.date,.key{transform:scale(1.5);transform-box:fill-box;"
    "transform-origin:center}.start{transform-origin:left bottom}.end{transform-origin:right bottom}}"
)


def _glyph(face, ch):
    table = GLYPHS[face]
    entry = table.get(ch)
    if entry is not None:
        return entry
    return table.get("?") or table.get(" ") or [0, ""]


def _measure_units(value, face):
    return sum(_glyph(face, ch)[0] for ch in str(value))


def words(value, face, size, x, y, fill, anchor="start", track=0.0, glyph_defs=None):
    k = size / 1000
    text = str(value)
    if not text:
        return ""
    chars = [(ch, *_glyph(face, ch)) for ch in text]
    width = sum(advance * k + track for _, advance, _ in chars) - track
    x -= {"start": 0, "middle": width / 2, "end": width}[anchor]
    if glyph_defs is not None:
        out, cursor_u = [], 0.0
        track_u = track / k if track else 0.0
        for ch, advance, path in chars:
            if path:
                key = (face, ch)
                gid = glyph_defs["ids"].get(key)
                if gid is None:
                    gid = f"g{len(glyph_defs['ids'])}"
                    glyph_defs["ids"][key] = gid
                    glyph_defs["paths"].append(f'<path id="{gid}" d="{path}"/>')
                if cursor_u == 0:
                    out.append(f'<use href="#{gid}"/>')
                else:
                    pos = f"{int(cursor_u)}" if cursor_u == int(cursor_u) else f"{cursor_u:.1f}"
                    out.append(f'<use href="#{gid}" x="{pos}"/>')
            cursor_u += advance + track_u
        return f'<g fill="{fill}" transform="translate({x:.1f} {y:.1f}) scale({k:.4f})">{"".join(out)}</g>'
    out = []
    for _, advance, path in chars:
        if path:
            out.append(f'<path transform="translate({x:.1f} {y:.1f}) scale({k:.4f})" d="{path}"/>')
        x += advance * k + track
    return f'<g fill="{fill}">{"".join(out)}</g>'


def short(n):
    units = ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K"))
    for idx, (size, unit) in enumerate(units):
        if n >= size:
            rounded = float(f"{n / size:.3g}")
            if rounded >= 1000 and idx > 0:
                size, unit = units[idx - 1]
                rounded = float(f"{n / size:.3g}")
            text = f"{rounded:.0f}" if rounded >= 1000 else f"{rounded:g}"
            return f"{text}{unit}"
    return str(int(n)) if isinstance(n, float) and n.is_integer() else str(n)


def validate_ledger(ledger, source="<ledger>"):
    errors = []
    if not isinstance(ledger, dict):
        return [f"{source}: root must be a JSON object"]
    updated = ledger.get("updated")
    if not isinstance(updated, str):
        errors.append(f"{source}: missing or non-string 'updated'")
    else:
        try:
            datetime.fromisoformat(updated)
        except ValueError:
            errors.append(f"{source}: invalid ISO timestamp in 'updated': {updated!r}")
    rows = ledger.get("rows")
    if not isinstance(rows, list):
        errors.append(f"{source}: missing or non-list 'rows'")
        return errors
    seen = set()
    for idx, row in enumerate(rows):
        if not isinstance(row, list) or len(row) != 8:
            errors.append(f"{source}: row {idx} must have 8 elements")
            continue
        day, tool, model, *counts, usd = row
        if not isinstance(day, str):
            errors.append(f"{source}: row {idx} day must be string")
        else:
            try:
                date.fromisoformat(day)
            except ValueError:
                errors.append(f"{source}: row {idx} invalid ISO date {day!r}")
        if not isinstance(tool, str) or not tool:
            errors.append(f"{source}: row {idx} provider must be non-empty string")
        if not isinstance(model, str) or not model:
            errors.append(f"{source}: row {idx} model must be non-empty string")
        for c_idx, count in enumerate(counts):
            if isinstance(count, bool) or not isinstance(count, int) or count < 0:
                errors.append(f"{source}: row {idx} token count[{c_idx}] must be non-negative int")
        if isinstance(usd, bool) or not isinstance(usd, (int, float)) or not math.isfinite(usd) or usd < 0:
            errors.append(f"{source}: row {idx} usd must be finite non-negative number")
        key = (day, tool, model)
        if key in seen:
            errors.append(f"{source}: row {idx} duplicate key {key!r}")
        seen.add(key)
    return errors


def validate_glyphs(glyphs=GLYPHS):
    errors = []
    for face in ("big", "bold", "text"):
        table = glyphs.get(face)
        if not isinstance(table, dict) or not table:
            errors.append(f"glyphs.json: missing face {face!r}")
    for ch in "0123456789.KMBT":
        if ch not in glyphs.get("big", {}):
            errors.append(f"glyphs.json: big face missing {ch!r}")
    return errors


def load_ledgers(folder):
    paths = sorted(Path(folder).glob("*.json"))
    if not paths:
        raise ValueError(f"no usage ledgers found in {folder}")
    ledgers, errors = [], []
    for path in paths:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            errors.append(f"{path.name}: {exc}")
            continue
        ledger_errors = validate_ledger(data, path.name)
        if ledger_errors:
            errors.extend(ledger_errors)
        else:
            ledgers.append(data)
    if errors:
        raise ValueError("ledger validation failed:\n" + "\n".join(errors))
    return ledgers


def resolve_end_date(ledgers):
    updated = max(datetime.fromisoformat(ledger["updated"]) for ledger in ledgers)
    try:
        return updated.astimezone(ZoneInfo("America/New_York")).date()
    except ZoneInfoNotFoundError:
        tz = updated.tzinfo or timezone.utc
        return updated.astimezone(tz).date()


def load(folder, start, end, ledgers=None):
    days, tools, models, cost = Counter(), Counter(), Counter(), 0.0
    if ledgers is None:
        ledgers = load_ledgers(folder)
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
    glyph_defs = {"ids": {}, "paths": []}
    shape_defs = [
        f'<path id="mc" d="M-5.5 15V-2q3-5 5.5-2t5.5 0V10q-3 7-5.5 2t-5.5 3Z" fill="{c["char"]}"/>',
        '<path id="me" d="M-5 14q3-6 5.5-2t5-2" stroke="#ff5a1a" stroke-width="2.6" fill="none"/>',
    ]
    raw_peak = max(s["days"]) if s["days"] else 0
    peak = raw_peak or 1
    left, step, foot, tall = 50, 25.4, 376, 208
    day_name = lambda d: f"{d:%b} {d.day}".lower()
    hottest_day = s["start"] + timedelta(days=s["days"].index(raw_peak)) if s["days"] else s["start"]

    out.append(words(short(s["total"]), "big", 74, 24, 76, c["ink"], glyph_defs=glyph_defs))
    out.append('<g class="start">' + words("tokens burned in 30 days", "bold", 24, 27, 116, c["ink"], glyph_defs=glyph_defs) + '</g>')
    facts = [(535, f"${s['cost']:,.0f}", "at API prices"), (816, short(raw_peak), f"hottest day, {day_name(hottest_day)}")]
    for x, value, label in facts:
        out.append(words(value, "bold", 48, x, 76, c["ink"], "end", glyph_defs=glyph_defs))
        out.append('<g class="end">' + words(label, "text", 24, x, 116, c["soft"], "end", glyph_defs=glyph_defs) + '</g>')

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
            bid = f"b{i}"
            shape_defs.append(f'<path id="{bid}" d="{bend}"/>')
            stick.append(f'<use class="c" href="#{bid}" stroke="{c["char"]}" stroke-width="7.5"/>'
                         f'<use class="c" href="#{bid}" stroke="{c["edge"]}" stroke-width="1.5" transform="translate(-1.6 0)"/>'
                         f'<ellipse cx="{tip[0]:.1f}" cy="{tip[1]:.1f}" rx="6" ry="8" fill="{c["char"]}"/>'
                         f'<rect x="{x - 5.5:.1f}" y="{top:.1f}" width="11" height="{keep + 14:.1f}" fill="#e2b678"/><rect x="{x - 5.5:.1f}" y="{top:.1f}" width="4" height="{keep + 14:.1f}" fill="#f4d6a2"/>'
                         f'<use href="#mc" x="{x:.1f}" y="{top:.1f}"/>'
                         f'<use class="e" style="animation-delay:-{rng.uniform(0, 3):.1f}s" href="#me" x="{x:.1f}" y="{top:.1f}"/>')
        stick.append("</g>")
        if i == DAYS - 1 and tokens >= peak * .004:     # today is still burning
            stick.append(f'<g transform="translate({x:.1f} {top + 6:.1f}) scale(.42)"><g class="k"><path fill="#ff6a1f" d="M0 14C-30 10-32-24-16-52-8-68 2-82 0-108 22-84 36-46 28-14 24 4 12 14 0 14Z"/>'
                         '<path fill="#ffb52e" d="M0 12C-20 8-22-16-11-38-4-50 2-60 2-78 16-58 24-32 19-10 16 4 9 12 0 12Z"/><path fill="#fff3c4" d="M0 10C-11 7-12-8-6-22-2-30 1-36 2-46 9-34 13-20 10-6 8 4 5 10 0 10Z"/></g></g>')
        out.append("".join(stick))

    out.append(f'<rect x="24" y="{foot}" width="792" height="50" rx="4" fill="#cb3026"/><rect x="24" y="{foot}" width="792" height="6" fill="#ff7463"/><rect x="24" y="{foot + 41}" width="792" height="9" rx="4" fill="#b5251f"/>')
    for x in (340, 520):
        out.append(f'<rect x="{x - 17}" y="{foot + 11}" width="34" height="5" rx="2.5" fill="#8d1b17"/><rect x="{x - 17}" y="{foot + 9}" width="34" height="5" rx="2.5" fill="#e9e4e0"/>')
    for i in range(1, DAYS, 7):
        x = min(left + i * step, 763)
        out.append('<g class="date">' + words(day_name(s["start"] + timedelta(days=i)), "bold", 24, x, foot + 34, "#fff4e6", "middle", glyph_defs=glyph_defs) + '</g>')

    x, total = 24.0, sum(s["tools"].values()) or 1
    tools = s["tools"].most_common()
    tool_parts = []
    for tool, n in tools:
        width = 792 * n / total
        out.append(f'<rect x="{x:.1f}" y="446" width="{max(width - 3, 1):.1f}" height="9" fill="{TINT.get(tool, c["soft"])}"/>')
        x += width
        name, share = TOOLS.get(tool, tool), f"{n / total * 100:.0f}%" if n / total >= .01 else "<1%"
        tool_parts.append(f"{name} {share}")
    widths = [24 + _measure_units(part, "bold") * .024 for part in tool_parts]
    x = (W - sum(widths) - 24 * (len(widths) - 1)) / 2
    out.append('<g class="key">')
    for (tool, _), part, width in zip(tools, tool_parts, widths):
        out.append(f'<rect x="{x:.1f}" y="478" width="15" height="15" fill="{TINT.get(tool, c["soft"])}"/>' + words(part, "bold", 24, x + 24, 494, c["ink"], glyph_defs=glyph_defs))
        x += width + 24
    top_model_note = ""
    if s["models"]:
        (_, model), n = s["models"].most_common(1)[0]
        out.append(words(f"mostly {model}, {short(n)}", "text", 24, W / 2, 526, c["soft"], "middle", glyph_defs=glyph_defs))
        top_model_note = f" Mostly {model} ({short(n)})."
    out.append('</g>')

    title = f'{short(s["total"])} tokens burned from {s["start"]} to {s["end"]}, about ${s["cost"]:,.0f} at API prices. One match per day; more burned means more tokens.'
    desc = f'Hottest day: {short(raw_peak)} on {day_name(hottest_day)}.'
    if tool_parts:
        desc += f' Breakdown: {", ".join(tool_parts)}.'
    desc += top_model_note
    title_attr = xml_escape(title, XML_ATTR_ENTITIES)
    title_text = xml_escape(title)
    desc_text = xml_escape(desc)
    defs_xml = "".join(shape_defs) + "".join(glyph_defs["paths"])
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{title_attr}"><title>{title_text}</title><desc>{desc_text}</desc>'
            "<style>.c{stroke-linecap:round;fill:none}.e{animation:e 3s ease-in-out infinite}@keyframes e{0%,100%{opacity:.25}50%{opacity:1}}.k{animation:k .5s ease-in-out infinite alternate}"
            "@keyframes k{0%{transform:scale(1,.94) skewX(-5deg)}50%{transform:scale(.93,1.08) skewX(2deg)}100%{transform:scale(1.05,1) skewX(6deg)}}"
            f"{NARROW}@media(prefers-reduced-motion:reduce){{.e,.k{{animation:none}}}}</style>"
            f"<defs>{defs_xml}</defs>" + "".join(out) + "</svg>\n")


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
    parser.add_argument("--data", type=Path, default=REPO / "data" / "usage")
    parser.add_argument("--out", type=Path, default=REPO / "assets")
    parser.add_argument("--check", action="store_true", help="validate ledgers, glyphs, and rendered SVG XML without writing files")
    args = parser.parse_args()
    glyph_errors = validate_glyphs()
    if glyph_errors:
        raise ValueError("\n".join(glyph_errors))
    # end on the last day any machine reported, so a quiet week does not drain the card
    ledgers = load_ledgers(args.data)
    end = resolve_end_date(ledgers)
    summary = load(args.data, end - timedelta(days=DAYS - 1), end, ledgers=ledgers)
    rendered = {theme: draw(summary, theme) for theme in THEMES}
    if args.check:
        for theme, svg in rendered.items():
            ET.fromstring(svg)
        print(f'OK: {short(summary["total"])} tokens from {summary["machines"]} machines, ${summary["cost"]:,.0f}')
        return
    for theme, svg in rendered.items():
        _write_atomic(args.out / f"usage-{theme}.svg", svg)
    print(f'{short(summary["total"])} tokens from {summary["machines"]} machines, ${summary["cost"]:,.0f}')


if __name__ == "__main__":
    try:
        main()
    except ValueError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        sys.exit(1)

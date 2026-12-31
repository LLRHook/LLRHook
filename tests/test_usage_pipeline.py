#!/usr/bin/env python3
"""Offline regression and data-validation tests for LLRHook visual & usage pipelines."""

import json
import math
import os
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "art"))

import hero as hero_art
import usage_card
import usage_ledger
import usage_logs


class UsageCardTests(unittest.TestCase):
    def test_real_ledgers_and_glyphs_validate(self):
        self.assertEqual(usage_card.validate_glyphs(), [])
        ledgers = usage_card.load_ledgers(REPO / "data" / "usage")
        self.assertGreaterEqual(len(ledgers), 1)

    def test_short_formatting_boundaries(self):
        cases = {
            0: "0",
            42: "42",
            999: "999",
            1_000: "1K",
            12_340: "12.3K",
            999_400: "999K",
            999_900: "1M",
            999_900_000: "1B",
            29_700_000_000: "29.7B",
            999_900_000_000: "1T",
            1_500_000_000_000: "1.5T",
            1_000_000_000_000_000: "1000T",
        }
        big_glyphs = usage_card.GLYPHS["big"]
        for value, expected in cases.items():
            rendered = usage_card.short(value)
            self.assertEqual(rendered, expected, f"short({value})")
            for ch in rendered:
                self.assertIn(ch, big_glyphs, f"missing big glyph {ch!r} for {rendered!r}")

    def test_empty_window_renders_valid_svg_without_crash(self):
        summary = {
            "days": [0] * usage_card.DAYS,
            "tools": usage_card.Counter(),
            "models": usage_card.Counter(),
            "cost": 0.0,
            "total": 0,
            "machines": 1,
            "start": date(2026, 12, 1),
            "end": date(2026, 12, 30),
            "updated": date(2026, 12, 30),
        }
        for theme in usage_card.THEMES:
            svg = usage_card.draw(summary, theme)
            root = ET.fromstring(svg)
            self.assertEqual(root.attrib["role"], "img")
            self.assertIn("0 tokens burned", root.attrib["aria-label"])
            self.assertIn("Hottest day: 0", svg)

    def test_unknown_glyphs_and_xml_escaping(self):
        summary = {
            "days": [0] * (usage_card.DAYS - 1) + [12_500],
            "tools": usage_card.Counter({"custom<tool>&\"": 12_500}),
            "models": usage_card.Counter({("custom<tool>&\"", "model-Ω<test>&\""): 12_500}),
            "cost": 1.25,
            "total": 12_500,
            "machines": 1,
            "start": date(2026, 12, 1),
            "end": date(2026, 12, 30),
            "updated": date(2026, 12, 30),
        }
        svg = usage_card.draw(summary, "dark")
        root = ET.fromstring(svg)
        desc = root.find("{http://www.w3.org/2000/svg}desc")
        self.assertIsNotNone(desc)
        self.assertIn("model-Ω<test>&\"", desc.text)

    def test_glyph_deduplication_and_accessibility_in_checked_in_svgs(self):
        for theme in usage_card.THEMES:
            path = REPO / "assets" / f"usage-{theme}.svg"
            text = path.read_text(encoding="utf-8")
            root = ET.fromstring(text)
            self.assertEqual(root.attrib["role"], "img")
            self.assertTrue(root.attrib.get("aria-label"))
            self.assertIsNotNone(root.find("{http://www.w3.org/2000/svg}title"))
            self.assertIsNotNone(root.find("{http://www.w3.org/2000/svg}desc"))
            self.assertIn("prefers-reduced-motion:reduce", text)
            d_vals = re.findall(r'\bd="([^"]+)"', text)
            # Every glyph and bent-match path is defined once in <defs>
            self.assertEqual(len(d_vals), len(set(d_vals)), f"duplicate path data in {path.name}")
            self.assertIn("<defs>", text)
            self.assertIn('<use ', text)
            self.assertLess(len(text.encode("utf-8")), 55_000)

    def test_main_reads_each_ledger_once(self):
        read_count = 0
        real_read_text = Path.read_text

        def counting_read(self, *args, **kwargs):
            nonlocal read_count
            if self.suffix == ".json" and self.parent.name == "usage":
                read_count += 1
            return real_read_text(self, *args, **kwargs)

        expected_files = len(list((REPO / "data" / "usage").glob("*.json")))
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(Path, "read_text", counting_read):
            argv_bak = sys.argv
            try:
                sys.argv = ["usage_card.py", "--data", str(REPO / "data" / "usage"), "--out", tmp]
                usage_card.main()
            finally:
                sys.argv = argv_bak
        self.assertEqual(read_count, expected_files)

    def test_validate_ledger_rejects_malformed_inputs(self):
        bad_cases = [
            [],
            {"updated": "not-a-date", "rows": []},
            {"updated": "2026-12-29T20:00:00-05:00", "rows": "nope"},
            {"updated": "2026-12-29T20:00:00-05:00", "rows": [["2026-12-29", "claude"]]},
            {"updated": "2026-12-29T20:00:00-05:00", "rows": [["2026-13-40", "claude", "m", 1, 0, 0, 0, 0.1]]},
            {"updated": "2026-12-29T20:00:00-05:00", "rows": [["2026-12-29", "claude", "m", -1, 0, 0, 0, 0.1]]},
            {"updated": "2026-12-29T20:00:00-05:00", "rows": [["2026-12-29", "claude", "m", True, 0, 0, 0, 0.1]]},
            {"updated": "2026-12-29T20:00:00-05:00", "rows": [["2026-12-29", "claude", "m", 1, 0, 0, 0, math.nan]]},
            {
                "updated": "2026-12-29T20:00:00-05:00",
                "rows": [
                    ["2026-12-29", "claude", "m", 1, 0, 0, 0, 0.1],
                    ["2026-12-29", "claude", "m", 2, 0, 0, 0, 0.2],
                ],
            },
        ]
        for case in bad_cases:
            errors = usage_card.validate_ledger(case, "synthetic.json")
            self.assertTrue(errors, f"expected validation errors for {case!r}")


class UsageLogsTests(unittest.TestCase):
    def test_json_escapes_do_not_hide_usage_or_model_events(self):
        lines = [
            r'{"timestamp":"2026-10-11T12:00:00+00:00","sessionId":"sample","mess\u0061ge":{"id":"1","model":"example","us\u0061ge":{"output_tokens":9}}}',
            r'{"type":"session_met\u0061","payload":{"id":"sample"}}',
            r'{"type":"turn_conte\u0078t","payload":{"model":"example"}}',
            r'{"type":"event_msg","timestamp":"2026-10-11T12:00:00+00:00","payload":{"type":"token_\u0063ount","info":{"total_token_usage":{"total_tokens":9},"last_token_usage":{"output_tokens":9}}}}',
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "escaped.jsonl").write_text("\n".join(lines), encoding="utf-8")
            for parser in (usage_logs.parse_claude, usage_logs.parse_codex):
                self.assertEqual([(r.session, r.model, r.tokens) for r in parser(root, 0)], [("sample", "example", 9)])


    def test_claude_parser_dedups_filters_and_skips_non_usage_json_loads(self):
        base = datetime(2026, 12, 20, 10, 0, 0, tzinfo=timezone.utc)
        since_ms = int((base - timedelta(days=1)).timestamp() * 1000)
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "proj" / "sess.jsonl"
            log.parent.mkdir(parents=True)
            lines = [
                json.dumps({"type": "progress", "payload": "x" * 500}) for _ in range(50)
            ] + [
                "not valid json at all",
                json.dumps({
                    "timestamp": base.isoformat().replace("+00:00", "Z"),
                    "sessionId": "s1",
                    "requestId": "r1",
                    "message": {
                        "id": "m1",
                        "model": "claude-opus-5-6",
                        "usage": {"input_tokens": 10, "cache_read_input_tokens": 100, "output_tokens": 5},
                    },
                }),
                # Same id:requestId overwrites with final usage
                json.dumps({
                    "timestamp": base.isoformat().replace("+00:00", "Z"),
                    "sessionId": "s1",
                    "requestId": "r1",
                    "message": {
                        "id": "m1",
                        "model": "claude-opus-5-6",
                        "usage": {"input_tokens": 10, "cache_read_input_tokens": 100, "cache_creation_input_tokens": 20, "output_tokens": 50},
                    },
                }),
                # Synthetic model ignored
                json.dumps({
                    "timestamp": base.isoformat().replace("+00:00", "Z"),
                    "sessionId": "s1",
                    "requestId": "r2",
                    "message": {"id": "m2", "model": "<synthetic>", "usage": {"input_tokens": 99}},
                }),
                # Second distinct request
                json.dumps({
                    "timestamp": (base + timedelta(minutes=5)).isoformat().replace("+00:00", "Z"),
                    "sessionId": "s1",
                    "requestId": "r3",
                    "message": {"id": "m3", "model": "claude-opus-5-6", "usage": {"input_tokens": 7, "output_tokens": 3}},
                }),
            ]
            log.write_text("\n".join(lines) + "\n", encoding="utf-8")

            real_loads = json.loads
            calls = 0

            def counting_loads(s, *a, **kw):
                nonlocal calls
                calls += 1
                return real_loads(s, *a, **kw)

            with mock.patch.object(usage_logs.json, "loads", side_effect=counting_loads):
                recs = usage_logs.parse_claude(Path(tmp), since_ms)

        self.assertEqual(len(recs), 2)
        by_tokens = sorted(r.tokens for r in recs)
        self.assertEqual(by_tokens, [10, 180])
        # Bounded work: 50 progress lines + 1 invalid line must NOT hit json.loads
        self.assertEqual(calls, 4)

    def test_codex_parser_tracks_model_forks_dedup_and_skips_noise(self):
        base = datetime(2026, 12, 20, 10, 0, 0, tzinfo=timezone.utc)
        since_ms = int((base - timedelta(days=1)).timestamp() * 1000)
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "2026" / "sess.jsonl"
            log.parent.mkdir(parents=True)
            lines = [
                json.dumps({"type": "session_meta", "timestamp": base.isoformat(), "payload": {"id": "child-session"}}),
                json.dumps({"type": "session_meta", "timestamp": base.isoformat(), "payload": {"id": "parent-session"}}),
                json.dumps({"type": "turn_context", "timestamp": base.isoformat(), "payload": {"model": "gpt-6.3-astra"}}),
            ] + [
                json.dumps({"type": "response_item", "payload": {"output": "y" * 500}}) for _ in range(40)
            ] + [
                json.dumps({
                    "type": "event_msg",
                    "timestamp": base.isoformat().replace("+00:00", "Z"),
                    "payload": {
                        "type": "token_count",
                        "info": {
                            "total_token_usage": {"total_tokens": 1000},
                            "last_token_usage": {"input_tokens": 900, "cached_input_tokens": 700, "cache_write_input_tokens": 50, "output_tokens": 100},
                        },
                    },
                }),
                # Duplicate total_tokens must be ignored
                json.dumps({
                    "type": "event_msg",
                    "timestamp": base.isoformat().replace("+00:00", "Z"),
                    "payload": {
                        "type": "token_count",
                        "info": {
                            "total_token_usage": {"total_tokens": 1000},
                            "last_token_usage": {"input_tokens": 900, "cached_input_tokens": 700, "cache_write_input_tokens": 50, "output_tokens": 100},
                        },
                    },
                }),
            ]
            log.write_text("\n".join(lines) + "\n", encoding="utf-8")

            real_loads = json.loads
            calls = 0

            def counting_loads(s, *a, **kw):
                nonlocal calls
                calls += 1
                return real_loads(s, *a, **kw)

            with mock.patch.object(usage_logs.json, "loads", side_effect=counting_loads):
                recs = usage_logs.parse_codex(Path(tmp), since_ms)

        self.assertEqual(len(recs), 1)
        rec = recs[0]
        self.assertEqual(rec.session, "child-session")
        self.assertEqual(rec.model, "gpt-6.3-astra")
        self.assertEqual((rec.input, rec.cache_read, rec.cache_write, rec.output), (150, 700, 50, 100))
        self.assertEqual(calls, 5)

    def test_missing_directory_returns_empty(self):
        missing = Path(tempfile.gettempdir()) / "nonexistent-llrhook-dir-999999"
        self.assertEqual(usage_logs.parse_claude(missing, 0), [])
        self.assertEqual(usage_logs.parse_codex(missing, 0), [])


class UsageLedgerTests(unittest.TestCase):
    def test_merge_is_monotonic_and_atomic_write_validates(self):
        ledger = {}
        usage_ledger.merge(ledger, [["2026-12-20", "claude", "opus", 10, 100, 0, 5, 1.0]])
        # Lower reading must not regress
        usage_ledger.merge(ledger, [["2026-12-20", "claude", "opus", 10, 50, 0, 5, 2.0]])
        self.assertEqual(ledger[("2026-12-20", "claude", "opus")], [10, 100, 0, 5, 1.0])
        # Same tokens, higher cost wins
        usage_ledger.merge(ledger, [["2026-12-20", "claude", "opus", 10, 100, 0, 5, 1.5]])
        self.assertEqual(ledger[("2026-12-20", "claude", "opus")], [10, 100, 0, 5, 1.5])

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "synth.json"
            rows = sorted([*k, *v] for k, v in ledger.items())
            usage_ledger.write_ledger(out, rows, updated="2026-12-20T20:00:00-05:00")
            self.assertEqual(list(Path(tmp).glob("*.tmp")), [])
            parsed = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(usage_card.validate_ledger(parsed, out.name), [])


class HeroSvgTests(unittest.TestCase):
    def test_hero_svg_matches_generator_and_is_valid_deduped_xml(self):
        svg, matches, width = hero_art.render()
        self.assertEqual(matches, 27)
        self.assertEqual(width, 1002)
        checked_in = (REPO / "assets" / "hero.svg").read_text(encoding="utf-8")
        self.assertEqual(checked_in, svg)
        root = ET.fromstring(svg)
        self.assertEqual(root.attrib["role"], "img")
        self.assertIn("hi, i'm victor", root.attrib["aria-label"])
        self.assertIn("prefers-reduced-motion:reduce", svg)
        self.assertIn('<g id="f">', svg)
        self.assertIn('<g id="h">', svg)
        self.assertIn('href="#f"', svg)
        self.assertIn('href="#h"', svg)
        self.assertLess(len(svg.encode("utf-8")), 55_000)


if __name__ == "__main__":
    unittest.main()

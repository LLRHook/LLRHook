"""The portable file includes each experiment once and no animated previews."""
import importlib.util
import json
from pathlib import Path
import re
import unittest

script = Path(__file__).resolve().parents[1] / "scripts" / "offline_lab.py"
spec = importlib.util.spec_from_file_location("offline_lab", script)
lab = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lab)


class PortableLab(unittest.TestCase):
    def test_pack_is_repeatable(self):
        page = lab.render()
        self.assertEqual(page, lab.render())
        self.assertLess(len(page.encode("utf-8")), 260_000)
        self.assertEqual(page.count("data:image/webp;base64,"), 3)
        self.assertEqual(page.count("data:font/woff2;base64,"), 1)
        self.assertNotIn("__SCENES__", page)
        self.assertNotIn(".webp", page)
        self.assertEqual(page.count("</script>"), 1)

    def test_independent_scenes(self):
        page = lab.render()
        scenes = json.loads(re.search(r"^const scenes = (.+);$", page, re.M).group(1))
        self.assertEqual(list(scenes), ["burn", "moths", "planet"])
        for key, doc in scenes.items():
            with self.subTest(key=key):
                self.assertIn(f'href="#{key}" data-scene="{key}"', page)
                self.assertIn('data-poster="@POSTER@"', doc)
                self.assertIn('id="motion"', doc)
                self.assertIn('function run(', doc)
                self.assertNotIn("../", doc)
                self.assertNotIn("import {", doc)
                self.assertNotIn("export function", doc)
                self.assertEqual(doc.count("</script>"), 1)

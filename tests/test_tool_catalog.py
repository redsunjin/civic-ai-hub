"""The public index is a read-only view, including for stale entries."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from preview.catalog_cards import BUSAN, SEOUL, CARDS, FORM, cards, state

ROOT = Path(__file__).resolve().parents[1]
PINS = json.loads((ROOT / "preview/catalog-pins.json").read_text())


class ToolCatalog(unittest.TestCase):
    def test_pinned_review_paths(self):
        self.assertEqual(set(PINS), set(CARDS))
        with patch("socket.socket.connect", side_effect=AssertionError), \
             patch("subprocess.Popen", side_effect=AssertionError):
            html = cards(ROOT)
        self.assertEqual(html.count('class="toolCard"'), 4)
        self.assertEqual(html.count(FORM), 4)
        index = [part.split('"')[0] for part in html.split('data-search="')[1:]]
        self.assertEqual(sum("교육" in row for row in index), 4)
        self.assertEqual(sum("MCP" in row for row in index), 2)
        self.assertIn("실행 시 서울시 접속", html)
        self.assertIn("합성 파일 읽기", html)
        self.assertNotIn("<script", html)
        self.assertNotIn("<form", html)
        self.assertEqual(html.count("<button"), 1)
        self.assertIn('id="openWiki"', html)
        for key, pin in PINS.items():
            self.assertIn(key + "%20" + pin["version"], html)
            self.assertIn(state(ROOT, key, pin), {"운영 미승인", "철회"})

    def test_revocation_and_drift(self):
        for key, pin in PINS.items():
            self.assertEqual(state(ROOT, key, pin | {"withdrawn": True}), "철회")
            self.assertEqual(state(ROOT, key, pin | {"version": "other"}), "버전 불일치")
            self.assertEqual(state(ROOT, key, pin | {"files": {}}), "재검토 필요")
            changed = deepcopy(pin)
            changed["files"][next(iter(pin["files"]))] = "0" * 64
            self.assertEqual(state(ROOT, key, changed), "재검토 필요")

    def test_proposal_body_is_never_rendered(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ["preview/catalog-pins.json", *(p for pin in PINS.values() for p in pin["files"])]:
                path = root / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes((ROOT / name).read_bytes())
            path = root / "catalog.json"
            path.write_text(json.dumps(json.loads(path.read_text()) | {"withdrawn": True}))
            (root / "civic/seoul_course.py").write_text('raise AssertionError("unexpected import")')
            path = root / "community/context/youth-learning.json"
            path.write_text(json.dumps(json.loads(path.read_text()) | {"purpose": "<script>danger</script>"}))
            with patch("socket.socket.connect", side_effect=AssertionError), \
                 patch("subprocess.Popen", side_effect=AssertionError):
                html = cards(root)
            self.assertEqual(state(root, BUSAN, PINS[BUSAN]), "철회")
            self.assertEqual(state(root, SEOUL, PINS[SEOUL]), "재검토 필요")
            self.assertNotIn("danger", html)
            self.assertNotIn("unexpected import", html)
            self.assertNotIn("실행 시 서울시 접속", html)

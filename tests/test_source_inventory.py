"""The discovery list is evidence for review, never an installation manifest."""
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Inventory(unittest.TestCase):
    def test_unique_official_references(self):
        doc = (ROOT / "docs/source-discovery.md").read_text()
        rows = [line for line in doc.splitlines() if line.startswith("| [")]
        self.assertEqual(len(rows), int(re.search(r"(\d+)개 후보", doc)[1]))
        urls = set()
        for row in rows:
            url = re.match(r"\| \[[^]]+\]\((https://(?:www\.data\.go\.kr|data\.seoul\.go\.kr|www\.moel\.go\.kr)/[^)]+)\)", row)
            self.assertIsNotNone(url, row)
            self.assertNotIn(url[1], urls)
            urls.add(url[1])
            self.assertTrue(all(cell.strip() for cell in row.strip("|").split("|")))

    def test_discovery_does_not_expand_synthetic_permissions(self):
        catalog = json.loads((ROOT / "catalog.json").read_text())
        self.assertIs(catalog["network"], False)
        self.assertEqual(catalog["tools"], ["lookup_youth_program"])
        self.assertEqual(catalog["permissions"], ["read:bundled-synthetic-fixture"])
        self.assertEqual(catalog["status"], "Community")

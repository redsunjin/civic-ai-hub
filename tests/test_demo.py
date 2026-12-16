"""Ensure the downloadable simulation replays the actual synthetic responses."""
from datetime import datetime
import json
import re
import unittest

from civic.contract import IDS, ROOT, catalog
from civic.server import lookup


class DemoTests(unittest.TestCase):
    def test_recorded_examples_follow_connector(self):
        page = (ROOT / "demo" / "civic-ai.html").read_text(encoding="utf-8")
        marker = '<script type="application/json" id="samples">'
        self.assertEqual(page.count(marker), 1)
        records = json.loads(page.split(marker)[1].split("</script>")[0])
        self.assertEqual(len(records), 5)
        for policy_id, saved in zip(IDS, records, strict=True):
            with self.subTest(policy_id=policy_id):
                live = lookup({"policy_id": policy_id})
                # A new run has a different retrieval time; the data timestamp must match.
                self.assertIsNotNone(datetime.fromisoformat(saved.pop("retrieved_at")).tzinfo)
                live.pop("retrieved_at")
                self.assertEqual(saved, live)
                self.assertTrue(saved["is_synthetic"])
                self.assertIsNone(saved["last_successful_source_check_at"])

    def test_review_matches_catalog_and_public_form(self):
        page = (ROOT / "demo/civic-ai.html").read_text(encoding="utf-8")
        form = (ROOT / ".github/ISSUE_TEMPLATE/connector-feedback.yml").read_text(encoding="utf-8")
        meta = catalog()
        self.assertIn(meta["status"] + " · 독립 검토 전", page)
        self.assertEqual(meta["status"], "Community")
        self.assertFalse(meta["withdrawn"])
        self.assertEqual(meta["permissions"], ["read:bundled-synthetic-fixture"])
        self.assertIs(meta["network"], False)
        self.assertIn(meta["id"] + " " + meta["version"], form)
        self.assertIn('href="https://github.com/redsunjin/civic-ai-hub/issues/new?template=connector-feedback.yml"', page)
        kinds = re.findall(r'<option value="[^"]+">([^<]+)</option>', page)
        scenes = json.loads(page.split("const scenes=")[1].splitlines()[0])
        self.assertEqual(len(kinds), 5)
        self.assertEqual(len(scenes), len(IDS))
        for label in kinds + scenes:
            self.assertIn("        - " + label, form.splitlines())
        self.assertIn("default-src 'none'", page)
        self.assertIn("form-action 'none'", page)

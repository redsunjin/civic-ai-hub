"""Ensure the downloadable simulation replays the actual synthetic responses."""
from datetime import datetime
import json
import unittest

from civic.contract import IDS, ROOT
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

"""Keep the offline review exercise consistent with the single bundled connector."""
import json
import unittest

from civic.contract import ROOT, catalog
from experiments.registry import Entry, simulate, snapshot


def directory():
    page = (ROOT / "demo/civic-ai.html").read_text(encoding="utf-8")
    marker = '<script type="application/json" id="directoryData">'
    return json.loads(page.split(marker)[1].split("</script>")[0])


class DirectoryTests(unittest.TestCase):
    def test_profile_matches_local_catalog(self):
        data = directory()
        meta = catalog()
        for key in ("id", "version", "status", "tools", "transport", "permissions",
                    "network", "withdrawn", "provider", "source_url"):
            self.assertEqual(data[key], meta[key], key)
        self.assertEqual(data["status"], "Community")
        self.assertFalse(data["withdrawn"])
        self.assertFalse(data["network"])
        self.assertEqual(data["permissions"], ["read:bundled-synthetic-fixture"])
        page = (ROOT / "demo/civic-ai.html").read_text(encoding="utf-8")
        self.assertIn(f'href="{data["source_url"]}"', page)

    def test_each_displayed_decision_matches_replay(self):
        data = directory()
        revision = snapshot()

        def event(action, actor, until=None):
            return Entry(revision, action, actor, "synthetic evidence", until)

        start = [event("checks", "ci"), event("citizen", "reader"),
                 event("recommend", "reader")]
        events = {
            "complete": event("technical", "reviewer"),
            "early": event("decide", "operator", 7),
            "self": event("decide", "author", 7),
            "approve": event("decide", "operator", 7),
            "hold": event("hold", "operator"),
            "withdraw": event("withdraw", "operator"),
        }
        self.assertEqual(set(data["actions"]), set(events) | {"expire"})
        self.assertEqual(data["steps"]["withdraw"]["actions"], [])
        expected = {"pending": "community", "ready": "community",
                    "hold": "hold", "mock-approved": "mock-approved",
                    "expired": "expired", "withdraw": "withdraw"}
        seen = set()

        def visit(key, history, day, path):
            self.assertNotIn(key, path)
            trial = simulate(revision, history, day)
            self.assertEqual(trial.state, expected[key])
            self.assertEqual(trial.recommendations, 1)
            for action in data["steps"][key]["actions"]:
                seen.add(action)
                label, role, reason, target = data["actions"][action]
                self.assertTrue(label and role and reason)
                updated = history if action == "expire" else history + [events[action]]
                new_day = 7 if action == "expire" else day
                if action in ("early", "self"):
                    self.assertEqual(key, target)
                    self.assertEqual(simulate(revision, updated, day).state, "community")
                else:
                    visit(target, updated, new_day, path + [key])

        visit("pending", start, 1, [])
        self.assertEqual(seen, set(data["actions"]))

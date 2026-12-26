import unittest
from civic.community import inventory, revision
from experiments.registry import Entry, simulate


class Community(unittest.TestCase):
    def test_separate_review(self):
        cards = inventory()
        self.assertTrue({"context", "skill", "mcp"} <= {k for k, _ in cards})
        item = cards["context", "youth-learning"]
        target = revision(item)
        history = [Entry(target, action, actor, "합성 검토", 7)
                   for action, actor in (("checks", "ci"), ("citizen", "reader"),
                                         ("technical", "reviewer"), ("decide", "operator"))]
        self.assertEqual(simulate(target, history, 1).state, "mock-approved")
        for other in list(cards.values()) + [dict(item, rules=["수정"]), dict(item, withdrawn=True)]:
            if other != item:
                self.assertEqual(simulate(revision(other), history, 1).state, "community")
        self.assertEqual(inventory(), cards)

    def test_proposals_cannot_grant_access(self):
        item = inventory()["skill", "compare-courses"]
        for patch in ({"status": "Verified"}, {"permissions": ["write"]}, {"command": "run"},
                      {"rules": []}, {"withdrawn": 0}, {"expected": ""}):
            with self.assertRaises(ValueError):
                revision(item | patch)

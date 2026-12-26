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

    def test_startup_changes_only_invalidate_the_tool(self):
        from pathlib import Path
        from unittest.mock import patch
        from civic.contract import ROOT
        cards = inventory()
        mcp = cards["mcp", "busan-youth-synthetic"]
        context = cards["context", "youth-learning"]
        tool_before, context_before = revision(mcp), revision(context)
        original = Path.read_bytes
        for name in ("civic/__init__.py", "pyproject.toml"):
            def changed(path):
                return original(path) + (b" " if path == ROOT / name else b"")
            with patch.object(Path, "read_bytes", changed):
                self.assertNotEqual(revision(mcp), tool_before)
                self.assertEqual(revision(context), context_before)

    def test_proposals_cannot_grant_access(self):
        item = inventory()["skill", "compare-courses"]
        for patch in ({"status": "Verified"}, {"permissions": ["write"]}, {"command": "run"},
                      {"rules": []}, {"withdrawn": 0}, {"expected": ""}):
            with self.assertRaises(ValueError):
                revision(item | patch)

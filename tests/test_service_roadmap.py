import json
from pathlib import Path
import re
import unittest

DOCS = Path(__file__).resolve().parents[1] / "docs"


class ServiceRoadmap(unittest.TestCase):
    def test_plan_matches_progress_and_snapshot(self):
        folder = DOCS / "roadmap"
        config = json.loads((folder / "plan.json").read_text())
        html = (folder / "index.html").read_text()
        snapshot = json.loads(html.split('<script id="data" type="application/json">')[1].split('</script>')[0])
        for key, value in config.items():
            self.assertEqual(value, snapshot[key])
        progress = (DOCS / "progress.md").read_text().split("## 변경 기록")[0]
        expected = ["P0 A", "P0 B", "P1 C", "P1 D", "P1 E", "P2 F", "P2 G", "P3 H"]
        self.assertEqual(re.findall(r"^\| (P\d [A-H]) \|", progress, re.M), expected)
        stages = config["plan"]
        self.assertEqual([s["title"][:2] + " " + s["id"] for s in stages if len(s["id"]) == 1], expected)
        seen = set()
        for stage in stages:
            self.assertNotIn(stage["id"], seen)
            self.assertTrue(set(stage["deps"]) <= seen)
            seen.add(stage["id"])
        deps = {s["id"]: set(s["deps"]) for s in stages}
        self.assertIn("A", deps["B"])
        for key in "CDE":
            self.assertIn("B", deps[key])
        self.assertTrue(set("CDE") <= deps["F"])

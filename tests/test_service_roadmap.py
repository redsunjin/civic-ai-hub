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
        expected = ["P0 H", "P0 A", "P0 B", "P0 C", "P1 D", "P1 E", "P1 F", "P2 G", "P3 I"]
        self.assertEqual(re.findall(r"^\| (P\d [A-Z]) \|", progress, re.M), expected)
        seen = set()
        current = []
        for stage in config["plan"]:
            key = stage["id"]
            self.assertNotIn(key, seen)
            self.assertTrue(set(stage["deps"]) <= seen)
            seen.add(key)
            if len(key) == 1:
                tier, title = stage["title"].split(" · ")
                current.append(tier + " " + key)
                self.assertIn(title + " | " + stage["desc"], progress)
        self.assertEqual(current, expected)
        deps = {s["id"]: set(s["deps"]) for s in config["plan"]}
        self.assertEqual(deps["H"], {"REVIEW", "PRE_G"})
        self.assertEqual(deps["A"], {"BASE", "H"})
        self.assertEqual(deps["B"], {"A", "PRE_B"})
        self.assertIn("경로·비용·권한", (DOCS.parent / "AGENTS.md").read_text())
        self.assertIn("자동 외부 전환 0건", progress)
        self.assertEqual(deps["C"], {"A", "B", "SWITCH"})
        self.assertEqual(deps["F"], set("CDE"))
        for path in (DOCS.parent / "AGENTS.md", DOCS.parent / "README.md", DOCS / "execution-plan.md"):
            self.assertIn("개별 등록·검증 → 조합 검토·실행 → AI Connector 통합 → 대화·작업·근거 통합", path.read_text())

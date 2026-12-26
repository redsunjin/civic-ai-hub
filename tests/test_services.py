from pathlib import Path
import unittest

from civic.services import candidates, COSTS


class DirectoryTests(unittest.TestCase):
    def test_evidence(self):
        doc = (Path(__file__).resolve().parents[1] / "docs/service-access.md").read_text()
        rows = candidates()
        self.assertEqual(len(rows), 8)
        self.assertEqual(len({r["key"] for r in rows}), len(rows))
        self.assertEqual({r["cost"] for r in rows}, set(COSTS))
        for row in rows:
            self.assertIn("(" + row["source"] + ")", doc)
            self.assertIs(row["executable"], False)

    def test_no_fallback_or_tool_as_agent(self):
        self.assertEqual([r["key"] for r in candidates("무료", "Agent API")], ["benefits"])
        self.assertEqual([r["key"] for r in candidates("무료", "도구")], ["market"])
        self.assertEqual([r["key"] for r in candidates("구독")], ["pro"])
        for cost in ("무료", "구독", "미확인", "unknown", ""):
            self.assertEqual(candidates(cost, "개발자 API"), [])
        self.assertEqual(candidates("무료", "외부 이동"), [])
        self.assertEqual(candidates("무료", "unknown"), [])

    def test_text_source_on_own_line(self):
        from io import StringIO
        from unittest.mock import patch
        from civic.services import main

        with patch("sys.argv", ["services", "--route", "도구"]), patch("sys.stdout", new_callable=StringIO) as output:
            main()
        self.assertEqual(output.getvalue().splitlines()[-1], "  " + candidates(route="도구")[0]["source"])

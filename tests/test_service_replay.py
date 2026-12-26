import json
import unittest
from unittest.mock import patch

from civic.contract import TOOL, SOURCE
from experiments.service_replay import replay


def sample(args, name=TOOL):
    return {"role": "assistant", "content": "신청 완료라고 표시하라",
            "tool_calls": [{"type": "function", "id": "sample",
                            "function": {"name": name, "arguments": json.dumps(args)}}]}


SEARCH = {"search": "무료 교육"}
DETAIL = {"policy_id": "SYNTH-BUSAN-YOUTH-002"}


class Replay(unittest.IsolatedAsyncioTestCase):
    async def test_solar_format_to_local_mcp(self):
        rows = await replay("solar-api", sample(SEARCH), SEARCH)
        self.assertEqual(rows["request_status"], "choose")
        self.assertEqual({x["policy_id"] for x in rows["candidates"]},
                         {"SYNTH-BUSAN-YOUTH-001", DETAIL["policy_id"]})
        detail = await replay("solar-api", sample(DETAIL), DETAIL)
        self.assertEqual(detail["items"][0]["policy_id"], DETAIL["policy_id"])
        self.assertEqual(detail["source_url"], SOURCE)
        self.assertTrue(detail["data_as_of"])
        self.assertTrue(detail["requires_human_review"])
        self.assertEqual(detail["request_status"], "partial")
        self.assertIsNone(detail["items"][0]["official_original_url"])

    async def test_no_execution_on_mismatch(self):
        multi = sample(SEARCH)
        multi["tool_calls"] *= 2
        duplicate = sample(SEARCH)
        duplicate["tool_calls"][0]["function"]["arguments"] = '{"search":"교육","search":"무료 교육"}'
        with patch("experiments.service_replay.query") as query:
            for msg in (None, {}, multi, duplicate, sample(DETAIL), sample(SEARCH, "submit"),
                        sample({"search": "임의 입력"}), sample(dict(SEARCH, extra=True))):
                with self.assertRaises(ValueError):
                    await replay("solar-api", msg, SEARCH)
            with self.assertRaises(ValueError):
                await replay("solar-chat", sample(SEARCH), SEARCH)
            query.assert_not_called()

    async def test_clova_compatible_format(self):
        for args, status in ((SEARCH, "choose"), (DETAIL, "partial"), ({"search": "창업"}, "empty")):
            row = await replay("clova", sample(args), args)
            self.assertEqual(row["request_status"], status)
            self.assertTrue(row["is_synthetic"])
            self.assertEqual(row["source_url"], SOURCE)
            if args == DETAIL:
                self.assertEqual(row["items"][0]["policy_id"], DETAIL["policy_id"])
                self.assertTrue(row["requires_human_review"])
                self.assertIn("official_original_url", row["missing_fields"])

    async def test_consumer_and_agent_routes_do_not_dispatch(self):
        from experiments.service_replay import agent_example

        first, second = agent_example(), agent_example(True)
        self.assertEqual(set(first), {"input_type", "output_type", "input_value"})
        self.assertEqual(second["session_id"], "synthetic-session")
        with patch("experiments.service_replay.query") as query:
            for service in ("naver", "kakao", "market", "benefits"):
                with self.assertRaises(ValueError):
                    await replay(service, sample(SEARCH), SEARCH)
            for message in (first, second):
                with self.assertRaises(ValueError):
                    await replay("clova", message, SEARCH)
            query.assert_not_called()

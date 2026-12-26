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

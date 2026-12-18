"""Use a local model double and the real read-only stdio server."""
import asyncio
import json
import unittest
from unittest.mock import AsyncMock

import httpx2 as httpx

from civic.contract import IDS, TOOL
from experiments.chat import service as chat


def call(topic):
    return {"tool_calls": [{"id": "demo1", "type": "function",
                            "function": {"name": TOOL, "arguments": json.dumps({"topic": topic})}}]}


def gateway(topic, seen, final=None):
    def respond(req):
        if req.method == "GET":
            return httpx.Response(200, json={"data": [{"id": chat.MODEL, "tags": ["tool-use"],
                                                        "pricing": {"input": "0", "output": "0"}}]})
        body = json.loads(req.content)
        seen.append(body)
        if "tools" in body:
            message = call(topic)
        else:
            message = {"content": final or "합성 자료를 확인했어요."}
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": message}]})
    return httpx.MockTransport(respond)


class ChatTests(unittest.TestCase):
    def test_conversation_uses_real_stdio_and_fresh_evidence(self):
        seen = []
        turns = ["무료 교육을 비교해 주세요."]
        for topic in ["무료 교육", "주거"]:
            result = asyncio.run(chat.converse({"consent": True, "turns": turns}, "test",
                                                transport=gateway(topic, seen)))
            self.assertEqual(result["evidence"]["tool"], TOOL)
            tool = seen[-1]["messages"][-1]
            self.assertEqual(tool["role"], "tool")
            self.assertEqual(tool["tool_call_id"], "demo1")
            self.assertNotIn("tools", seen[-1])
            if len(turns) == 1:
                self.assertEqual(len(result["evidence"]["data"]["candidates"]), 2)
                turns += [result["reply"], "그중 주거 교실은요?"]
            else:
                item = result["evidence"]["data"]["items"][0]
                self.assertEqual(item["policy_id"], IDS[1])
                self.assertEqual(item["application_status"], "reported_closed")
                self.assertEqual(seen[-2]["messages"][2]["role"], "assistant")
        self.assertEqual(len(seen), 4)
        self.assertEqual({request["model"] for request in seen}, {chat.MODEL})

    def test_empty_expired_and_unverified_answer(self):
        for topic, expected in [("창업", "empty"), ("만료", "data_expired")]:
            result = asyncio.run(chat.converse({"consent": True, "turns": [topic]}, "test",
                                                transport=gateway(topic, [], "신청 가능합니다.")))
            self.assertEqual(result["evidence"]["data"]["request_status"], expected)
            self.assertIsNone(result["reply"])

    def test_bad_tool_calls_never_reach_mcp(self):
        for topic in ["결제", "임의 URL", ""]:
            read = AsyncMock()
            with self.assertRaisesRegex(chat.Blocked, "tool"):
                asyncio.run(chat.converse({"consent": True, "turns": ["주거"]}, "test",
                                           transport=gateway(topic, []), read=read))
            read.assert_not_called()
        for invalid in [{"tool_calls": call("진로")["tool_calls"] * 2}, {"tool_calls": []}]:
            with self.assertRaises(chat.Blocked):
                chat.requested(invalid)
        bad = call("진로")
        bad["tool_calls"][0]["function"]["name"] = "write"
        with self.assertRaises(chat.Blocked):
            chat.requested(bad)

    def test_preflight_checks(self):
        for price in [{"input": "1", "output": "0"}, {}, {"input": "0", "output": "0", "other": "1"}]:
            with self.assertRaisesRegex(chat.Blocked, "price"):
                chat.check_price({"data": [{"id": chat.MODEL, "pricing": price, "tags": ["tool-use"]}]})
        for body in [{"consent": False, "turns": ["진로"]}, {"consent": True, "turns": ["a@b.example"]},
                     {"consent": True, "turns": ["000-0000-0000"]}, {"consent": True, "turns": ["가"] * 7},
                     {"consent": True, "turns": ["주거"], "model": "other"}]:
            with self.assertRaises(chat.Blocked):
                chat.transcript(body)

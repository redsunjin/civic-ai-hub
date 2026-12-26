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


class SwitchTests(unittest.IsolatedAsyncioTestCase):
    async def test_switch_round_trip(self):
        first = await chat.route({"service": "reference", "topic": "무료 교육", "context": None}, None)
        before = json.dumps(first)
        self.assertEqual(first["context"]["ids"], list(IDS[:2]))
        seen = []
        second = await chat.route({"service": "nemotron", "context": first["context"],
                                   "turns": ["두 번째 강좌는?"], "consent": True}, "test",
                                  transport=gateway("주거", seen))
        self.assertEqual(json.dumps(first), before)
        self.assertEqual(second["context"]["ids"], [IDS[1]])
        self.assertEqual(second["context"]["asOf"], first["context"]["asOf"])
        self.assertEqual([m["role"] for m in seen[0]["messages"]], ["system", "user"])
        self.assertIn("직전 조회 주제는 무료 교육", seen[0]["messages"][0]["content"])
        self.assertEqual(seen[0]["tool_choice"], "required")
        self.assertNotIn("retrieved_at", json.dumps(seen[0]))
        third = await chat.route({"service": "browser", "topic": "주거",
                                  "context": second["context"]}, None)
        self.assertEqual(second["context"], third["context"])
        self.assertEqual(third["evidence"]["data"]["items"][0]["application_status"], "reported_closed")

    async def test_reject_before_network(self):
        seen = []
        body = {"service": "nemotron", "context": None, "consent": True, "turns": ["그거는?"]}
        current = (await chat.route({"service": "reference", "topic": "주거", "context": None}, None))
        data = current["evidence"]["data"]
        read = AsyncMock(return_value=data)
        for patch in ({"ids": [IDS[0]]}, {"asOf": "old"}, {"version": "new"}, {"fixture": "changed"},
                      {"session_id": "other"}, {"status": "empty"}):
            with self.assertRaisesRegex(chat.Blocked, "context"):
                await chat.route(dict(body, context=current["context"] | patch), "test",
                                 read=read, transport=gateway("주거", seen))
        for patch in ({"service": "other"}, {"consent": False}, {"service": "browser"},
                      {"session_id": "other"}):
            with self.assertRaises(chat.Blocked):
                await chat.route(body | patch, "test", transport=gateway("주거", seen))
        self.assertEqual(seen, [])

    async def test_wrong_follow_up_cannot_replace_record(self):
        first = await chat.route({"service": "browser", "topic": "무료 교육", "context": None}, None)
        seen = []
        with self.assertRaisesRegex(chat.Blocked, "context"):
            await chat.route({"service": "nemotron", "context": first["context"],
                              "consent": True, "turns": ["두 번째 강좌는?"]},
                             "test", transport=gateway("진로", seen))
        self.assertEqual(len(seen), 1)
        self.assertEqual(first["context"]["ids"], list(IDS[:2]))

    async def test_new_question_after_switch(self):
        first = await chat.route({"service": "reference", "topic": "진로", "context": None}, None)
        result = await chat.route({"service": "nemotron", "context": first["context"],
                                   "consent": True, "turns": ["살 곳을 찾는 법을 배우고 싶어"]},
                                  "test", transport=gateway("주거", []))
        self.assertEqual(result["context"]["ids"], [IDS[1]])

    def test_follow_up_resolution(self):
        self.assertEqual(chat.follow_up_topic("그럼 그 강좌는 언제 시작하나요?", "주거"), "주거")
        self.assertIsNone(chat.follow_up_topic("그러면 새로운 분야는?", "주거"))
        self.assertEqual(chat.follow_up_topic("집을 구하는 법을 배우고 싶어", "진로"), "주거")
        self.assertIsNone(chat.follow_up_topic("새로 배울 만한 게 있을까?", "진로"))
        self.assertEqual(chat.follow_up_topic("그 자료의 접수 상태는?", "주거"), "주거")
        self.assertEqual(chat.follow_up_topic("두 번째는?", "무료 교육"), "주거")
        self.assertEqual(chat.follow_up_topic("나머지 강좌는?", "주거"), "진로")
        self.assertEqual(chat.follow_up_topic("그럼 수강료는?", "진로"), "진로")
        self.assertEqual(chat.follow_up_topic("창업 교육도 있어?", "진로"), "창업")
        with self.assertRaises(chat.Blocked):
            chat.follow_up_topic("진로 주거 중 하나", "무료 교육")

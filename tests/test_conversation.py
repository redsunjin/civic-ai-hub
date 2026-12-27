import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

from civic.agent import Step, execute
from civic.contract import IDS, TOOL
from civic.conversation import Conversation, Blocked
from civic.server import lookup

FIRST = "취업과 무료 교육을 찾아줘"
SECOND = "두 번째 강좌는?"
AGAIN = "그 강좌는 신청할 수 있어?"


class ConversationTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.chat = Conversation()
        self.model = AsyncMock(return_value=["주거"])
        self.read = AsyncMock(side_effect=lambda **args: lookup(args))
        self.original = await self.send(FIRST)
        self.read.reset_mock()

    async def send(self, question, route="direct"):
        return await self.chat.approve(self.chat.begin(question, route), consent=True,
                                       read=self.read, model=self.model)

    async def test_switch_and_return(self):
        jobs, courses = self.original["steps"]
        self.assertEqual(jobs["arguments"], {"search": "일자리"})
        before = courses["evidence"]
        self.assertEqual([i["policy_id"] for i in before["candidates"]], IDS[:2])
        before["candidates"].reverse()
        self.chat.latest["steps"].clear()
        review = self.chat.begin(SECOND, "local")
        self.assertEqual(review.target, IDS[1])
        self.assertEqual(json.loads(review.prompt), {"tool": TOOL, "searches": ["주거"]})
        self.model.assert_not_called()
        self.read.assert_not_called()
        self.read.side_effect = lambda **args: lookup(args) | {"retrieved_at": "2026-12-29T00:00:00Z"}
        report = await self.chat.approve(review, consent=True, model=self.model, read=self.read)
        self.read.assert_awaited_once_with(policy_id=IDS[1])
        data = report["steps"][0]["evidence"]
        self.assertEqual(data["retrieved_at"], "2026-12-29T00:00:00Z")
        self.assertEqual(data["data_as_of"], before["data_as_of"])
        self.assertEqual(data["items"][0]["application_status"], "reported_closed")
        self.assertIsNone(data["items"][0]["official_original_url"])
        self.assertIn("official_original_url", data["missing_fields"])
        self.assertEqual(await self.send(AGAIN), report)
        self.model.assert_awaited_once_with(review.prompt)
        await self.send("첫 번째 강좌는?")
        self.read.assert_awaited_with(policy_id=IDS[0])

    async def test_cancel_and_clear(self):
        review = self.chat.begin(SECOND, "local")
        self.chat.cancel()
        self.assertEqual(self.chat.latest, self.original)
        with self.assertRaises(Blocked):
            await self.chat.approve(review, consent=True, model=self.model, read=self.read)
        with self.assertRaises(Blocked):
            await self.chat.approve(self.chat.begin(SECOND, "local"), model=self.model, read=self.read)
        self.chat.clear()
        for question in (SECOND, AGAIN, "010-0000-0000 두 번째 강좌는?", "신청해줘"):
            with self.assertRaisesRegex(Blocked, "clarify"):
                await self.send(question, "local")
        self.assertIsNone(self.chat.latest)
        self.model.assert_not_called()
        self.read.assert_not_called()

    async def test_late_response_and_duplicate_approval(self):
        review = self.chat.begin(SECOND)
        async def late(**args):
            with self.assertRaises(Blocked):
                await self.chat.approve(review, consent=True, read=self.read)
            self.chat.clear()
            await asyncio.sleep(0)
            return lookup(args)
        with self.assertRaisesRegex(Blocked, "cancelled"):
            await self.chat.approve(review, consent=True, read=late)
        self.assertIsNone(self.chat.latest)
        self.read.assert_not_called()

    async def test_no_guess_or_stale_reference(self):
        with self.assertRaises(Blocked):
            await self.send(AGAIN)
        await self.send(SECOND)
        for topic in ("창업", "무료 교육과 교육"):
            await self.send(topic)
            for ref in (AGAIN, SECOND):
                with self.assertRaises(Blocked):
                    await self.send(ref)
        self.model.assert_not_called()

    async def test_failures_never_replace_evidence(self):
        with patch("civic.connector.shared_context", return_value={
                "revision": "new", "id": "busan-learning", "version": "0.1.1"}):
            with self.assertRaisesRegex(Blocked, "changed"):
                await self.send(SECOND, "local")
        self.model.assert_not_called()
        self.model.return_value = ["진로"]
        with self.assertRaisesRegex(Blocked, "mismatch"):
            await self.send(SECOND, "local")
        bad = await execute((Step("진로", policy_id=IDS[1]),), read=self.read)
        self.assertEqual(bad["state"], "clarify")
        self.read.assert_not_called()
        self.read.side_effect = lambda **kw: lookup({"policy_id": IDS[0]})
        self.assertEqual((await self.send(SECOND))["state"], "failed")
        self.assertEqual(self.chat.latest, self.original)
        self.read.side_effect = [lookup({"search": "일자리"}), TimeoutError()]
        self.assertEqual((await self.send(FIRST))["state"], "partial_failure")
        self.assertEqual(self.chat.latest, self.original)

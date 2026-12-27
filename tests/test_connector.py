import json
import unittest
from unittest.mock import AsyncMock, patch

from civic.connector import Blocked, Session
from civic.contract import TOOL, catalog
from civic.server import lookup
from civic.services import candidates


class ConnectorTest(unittest.IsolatedAsyncioTestCase):
    def test_no_catalog_or_unknown_route(self):
        for route in [s["key"] for s in candidates()] + ["https://example.org", "api"]:
            with self.assertRaisesRegex(Blocked, "route"):
                Session("교육", route)
        with self.assertRaises(Blocked):
            Session("교육", "direct", include_context=True)
        with self.assertRaisesRegex(Blocked, "clarify"):
            Session("교육 신청해줘", "local")

    async def test_explicit_scope_and_mid_execution_cancellation(self):
        for false_like in ("false", 0, None):
            with self.assertRaises(Blocked):
                Session("교육", "local", include_context=false_like)
        session = Session("취업과 무료 교육")
        self.assertEqual(session.review.cost_won, 0)
        self.assertFalse(session.review.external)
        def first(**args):
            session.cancel()
            return lookup(args)
        read = AsyncMock(side_effect=first)
        with self.assertRaisesRegex(Blocked, "cancelled"):
            await session.approve(session.review, consent=True, read=read)
        read.assert_awaited_once_with(search="일자리")

    async def test_exact_one_shot(self):
        question = "취업과 무료 교육을 찾아줘"
        session = Session(question, "local")
        review = session.review
        self.assertEqual(json.loads(review.prompt), {"searches": ["일자리", "무료 교육"], "tool": TOOL})
        self.assertNotIn(question, review.prompt)
        model = AsyncMock(return_value=["일자리", "무료 교육"])
        read = AsyncMock(side_effect=lambda **args: lookup(args))
        result = await session.approve(review, consent=True, model=model, read=read)
        self.assertEqual(result["state"], "choose")
        self.assertEqual(read.await_count, 2)
        with self.assertRaisesRegex(Blocked, "closed"):
            await session.approve(review, consent=True, model=model, read=read)
        model.assert_awaited_once_with(review.prompt)
        self.assertEqual(read.await_count, 2)

    async def test_direct_and_optional_context(self):
        local = Session("주거", "local", include_context=True)
        self.assertIn("rules", json.loads(local.review.prompt))
        direct = Session("주거")
        self.assertFalse(direct.review.prompt)
        model = AsyncMock(return_value=["주거"])
        read = AsyncMock(return_value=lookup({"search": "주거"}))
        a = await direct.approve(direct.review, consent=True, model=model, read=read)
        model.assert_not_awaited()
        b = await local.approve(local.review, consent=True, model=model, read=read)
        model.assert_awaited_once_with(local.review.prompt)
        self.assertEqual(a, b)

    async def test_no_send_on_cancel_missing_or_swapped_review(self):
        model, read = AsyncMock(), AsyncMock()
        for mode in ("cancel", "missing", "swapped"):
            s = Session("진로", "local")
            if mode == "cancel":
                s.cancel()
            review = Session("진로", "local").review if mode == "swapped" else s.review
            with self.assertRaises(Blocked):
                await s.approve(review, consent=mode != "missing", model=model, read=read)
        model.assert_not_awaited()
        read.assert_not_awaited()

    async def test_stop_on_withdrawal(self):
        s = Session("무료 교육", "local")
        model, read = AsyncMock(), AsyncMock()
        with patch("civic.connector.catalog", return_value=catalog() | {"withdrawn": True}):
            with self.assertRaises(Blocked):
                await s.approve(s.review, consent=True, model=model, read=read)
        model.assert_not_awaited()
        read.assert_not_awaited()

    async def test_late_cancel_or_changed_scope(self):
        for change in ("cancel", "changed"):
            s = Session("주거", "local")
            async def model(prompt):
                if change == "cancel":
                    s.cancel()
                else:
                    s._include = True
                return ["주거"]
            read = AsyncMock()
            with self.assertRaises(Blocked):
                await s.approve(s.review, consent=True, model=model, read=read)
            read.assert_not_awaited()

    async def test_no_retry_or_fallback(self):
        for model in (AsyncMock(return_value=["교육"]), AsyncMock(side_effect=TimeoutError),
                      AsyncMock(side_effect=OSError("no device"))):
            s = Session("주거", "local")
            read = AsyncMock()
            with self.assertRaises(Blocked):
                await s.approve(s.review, consent=True, model=model, read=read)
            self.assertEqual(model.await_count, 1)
            read.assert_not_awaited()

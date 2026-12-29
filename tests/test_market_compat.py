import json
import unittest
from unittest.mock import patch

import httpx2

from civic import server
from civic.contract import IDS, TOOL
from experiments import market_compat as compat


class Transport(unittest.IsolatedAsyncioTestCase):
    discovery = ["initialize", "notifications/initialized", "tools/list"]

    def setUp(self):
        self.posts = []
        send = httpx2.ASGITransport.handle_async_request

        async def observe(transport, request):
            if request.method == "POST":
                self.posts.append(json.loads(request.content))
            return await send(transport, request)

        self.enterContext(patch.object(httpx2.ASGITransport, "handle_async_request", observe))
        self.handler = self.enterContext(patch.object(server, "call_tool", wraps=server.call_tool))
        self.baseline = self.enterContext(patch.object(compat, "query", wraps=compat.query))

    async def test_in_process_http_matches_stdio(self):
        self.assertEqual(await compat.run(), {
            "protocol": "2025-11-25", "policy": IDS[1], "same_evidence": True,
        })
        self.assertEqual([p["method"] for p in self.posts], self.discovery + ["tools/call"])
        self.assertEqual(self.posts[-1]["params"], {
            "name": TOOL, "arguments": {"policy_id": "SYNTH-BUSAN-YOUTH-002"},
        })
        self.handler.assert_awaited_once()
        self.baseline.assert_awaited_once_with(IDS[1])

    async def assert_blocked(self, page):
        with self.assertRaisesRegex(ValueError, "^unexpected contract$") as direct:
            compat.check_tools(page)
        with (patch.object(compat, "listing", return_value=page),
              self.assertRaises((ValueError, ExceptionGroup)) as caught):
            await compat.run()
        # Each SDK task group can wrap the contract error. Reject unrelated failures.
        error = caught.exception
        while isinstance(error, ExceptionGroup):
            error, = error.exceptions
        self.assertIsInstance(error, ValueError)
        self.assertEqual(error.args, direct.exception.args)
        self.assertEqual([p["method"] for p in self.posts], self.discovery)
        self.handler.assert_not_called()
        self.baseline.assert_not_called()

    async def test_missing_annotation_title_blocks_both_reads(self):
        page = await server.list_tools(None, None)
        self.assertIsNone(page.tools[0].annotations.title)
        await self.assert_blocked(page)

    async def test_changed_read_permission_blocks_both_reads(self):
        page = await compat.listing(None, None)
        page.tools[0].annotations.read_only_hint = False
        await self.assert_blocked(page)


class Compatibility(unittest.IsolatedAsyncioTestCase):
    async def test_only_pinned_read(self):
        page = await compat.listing(None, None)
        compat.check_tools(page)
        page.tools.append(page.tools[0])
        with self.assertRaises(ValueError):
            compat.check_tools(page)

    def test_no_partial_or_wrong_record_cannot_pass(self):
        record = server.lookup({"policy_id": IDS[1]})
        wrong = server.lookup({"policy_id": IDS[0]})
        for data in (wrong, {}, {**record, "data_as_of": "2025-01-01T00:00:00Z"}):
            with self.assertRaises(ValueError):
                compat.compare(record, data)
        with self.assertRaises(ValueError):
            compat.compare(wrong, wrong)

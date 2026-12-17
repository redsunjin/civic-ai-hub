"""Synthetic messages only. CI never launches Swift or an AI model."""
import asyncio
import json
import unittest
from unittest.mock import AsyncMock, Mock

from civic.contract import IDS
from civic.server import lookup
from experiments.compare_local import CASES, Stop, compare, exchange


def stream(lines):
    reader = asyncio.StreamReader()
    reader.feed_data(lines.encode())
    reader.feed_eof()
    return reader


def writer():
    return Mock(drain=AsyncMock())


class LocalComparison(unittest.IsolatedAsyncioTestCase):
    async def test_five_statuses_and_minimal_model_input(self):
        for number, (expected, _) in CASES.items():
            with self.subTest(case=number):
                policy = "SYNTH-BUSAN-YOUTH-" + number
                saved = lookup({"policy_id": policy})
                dispatch = AsyncMock(return_value=(saved, "test"))
                sink = writer()
                incoming = stream(f"lookup {number}\nfinding {expected}\n")
                original, _ = await exchange(number, saved, incoming, sink, dispatch)
                dispatch.assert_awaited_once_with(policy)
                self.assertEqual(original, "original_missing" if saved["items"] else "no_record")
                sink.write.assert_called_once()
                self.assertEqual(json.loads(sink.write.call_args.args[0]), {"status": expected})

    async def test_other_cases_or_missing_calls_never_dispatch(self):
        for request in ("lookup 001", "apply 002", "finding reported_closed", ""):
            with self.subTest(request=request):
                dispatch = AsyncMock()
                with self.assertRaisesRegex(Stop, "missing_or_wrong_call"):
                    await exchange("002", {}, stream(request), writer(), dispatch)
                dispatch.assert_not_awaited()

    async def test_expired_is_neither_closed_nor_empty(self):
        saved = lookup({"policy_id": IDS[4]})
        for reply in ("finding reported_closed", "finding empty", "lookup 005", ""):
            with self.subTest(reply=reply):
                dispatch = AsyncMock(return_value=(saved, "test"))
                with self.assertRaisesRegex(Stop, "status_mismatch"):
                    await exchange("005", saved, stream("lookup 005\n" + reply), writer(), dispatch)
                dispatch.assert_awaited_once()

    async def test_changed_data_blocked_before_return_to_model(self):
        saved = lookup({"policy_id": IDS[0]})
        for change in ({"data_as_of": "2026-12-15T00:00:00Z"},
                       {"source_url": "https://example.invalid/"},
                       {"items": [saved["items"][0] | {"policy_id": IDS[1]}]}):
            with self.subTest(change=tuple(change)):
                sink = writer()
                dispatch = AsyncMock(return_value=(saved | change, "test"))
                with self.assertRaises(Stop):
                    await exchange("001", saved, stream("lookup 001\n"), sink, dispatch)
                sink.write.assert_not_called()

    def test_retrieval_time_can_change_but_never_supplies_original(self):
        saved = lookup({"policy_id": IDS[1]})
        later = saved | {"retrieved_at": "2026-12-17T00:00:00+00:00"}
        self.assertEqual(compare(saved, later, IDS[1]), "original_missing")

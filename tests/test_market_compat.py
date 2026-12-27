import unittest

from civic import server
from civic.contract import IDS
from experiments import market_compat as compat


class Compatibility(unittest.IsolatedAsyncioTestCase):
    async def test_in_process_http_matches_stdio(self):
        self.assertEqual(await compat.run(), {
            "protocol": "2025-11-25", "policy": IDS[1], "same_evidence": True,
        })

    async def test_only_pinned_read(self):
        page = await server.list_tools(None, None)
        with self.assertRaises(ValueError):
            compat.check_tools(page)
        page = await compat.listing(None, None)
        compat.check_tools(page)
        page.tools[0].annotations.read_only_hint = False
        with self.assertRaises(ValueError):
            compat.check_tools(page)
        page = await compat.listing(None, None)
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

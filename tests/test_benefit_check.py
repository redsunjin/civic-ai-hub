import asyncio
import unittest
from unittest.mock import Mock
import httpx2 as httpx
from experiments import benefit_check as b
from tests.test_agent_session import reply


class BenefitCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = asyncio.run(b.records())

    def test_separate_sessions(self):
        answer = b.IDS[1] + " reported_closed 2026-12-16T00:00:00Z 원문 없음"
        send = Mock(side_effect=[reply(), reply("부산 29세 1인"), reply(b.summary(self.rows), "second"),
                                 reply(answer, "second")])
        self.assertEqual(b.run(send, self.rows), "markers_present_manual_review_required")
        self.assertNotIn("session_id", send.call_args_list[2].args[0])
        self.assertEqual(send.call_args.args[0]["session_id"], "second")
        self.assertNotIn(b.IDS[1], send.call_args.args[0]["input_value"])

    def test_no_redirect_or_retry(self):
        seen = []
        def respond(req):
            seen.append(str(req.url))
            self.assertEqual(req.headers["x-api-key"], "test")
            return httpx.Response(307, headers={"Location": "https://example.invalid/"})
        with httpx.Client(transport=httpx.MockTransport(respond), follow_redirects=False) as c:
            result = b.run(lambda body: b.exchange(c, "test", body), self.rows)
        self.assertEqual(seen, [b.URL])
        self.assertEqual(result.status, "http_error")

    def test_fabricated_url(self):
        answer = b.summary(self.rows) + " https://example.invalid"
        send = Mock(side_effect=[reply(), reply("부산 29세 1인"), reply(answer, "second")])
        self.assertEqual(b.run(send, self.rows), "missing_markers")
        self.assertEqual(send.call_count, 3)

    def test_reused_session(self):
        send = Mock(side_effect=[reply(), reply("부산 29세 1인"), reply(b.summary(self.rows))])
        self.assertEqual(b.run(send, self.rows), "reused_session")
        self.assertEqual(send.call_count, 3)

    def test_fail_closed(self):
        send = Mock(side_effect=[reply(), reply("지역 정보 없음")])
        self.assertTrue(b.run(send, self.rows).missing)
        self.assertEqual(send.call_count, 2)
        with self.assertRaises(ValueError):
            b.run(send, self.rows[::-1])
        self.assertEqual(send.call_count, 2)

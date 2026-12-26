import unittest
from unittest.mock import Mock

from civic.run import query
from experiments.agent_session import FIRST, NEXT, Report, evidence_gaps, probe


def reply(text="합성 응답", session="mock-only"):
    return 200, {"session_id": session, "outputs": [
        {"outputs": [{"results": {"message": {"text": text}}}]}]}


class SessionTest(unittest.TestCase):
    def test_propagation_without_repeating_context(self):
        send = Mock(side_effect=[reply(), reply("부산, 만 29세, 1인 가구")])
        report = probe(send)
        self.assertEqual(report, Report("review_required", 2))
        a, b = [c.args[0] for c in send.call_args_list]
        self.assertNotIn("session_id", a)
        self.assertEqual(a["input_value"], FIRST)
        self.assertEqual(b["session_id"], "mock-only")
        self.assertEqual(b["input_value"], NEXT)
        for term in ("부산", "29", "1인", "혼자", "합성 응답", "mock-only"):
            self.assertNotIn(term, NEXT)
            self.assertNotIn(term, repr(report))

    def test_stop_before_follow_up(self):
        for value, status in [(reply(session=None), "missing_session"),
                              (reply(session=" "), "missing_session"),
                              (reply(" "), "missing_reply"), ((200, {}), "missing_reply"),
                              ((401, {}), "authentication"), ((403, {}), "permission"),
                              ((429, {}), "limit"), ((307, {}), "http_error"),
                              (TimeoutError(), "timeout"), (OSError(), "connection_error")]:
            with self.subTest(status=status):
                send = Mock(side_effect=[value])
                self.assertEqual(probe(send), Report(status, 1))
                send.assert_called_once()

    def test_partial_failure(self):
        for value, expected in [(reply(session="different"), Report("changed_session", 2)),
                                (reply("부산만 확인"), Report("review_required", 2, ("나이", "가구"))),
                                ((429, {}), Report("limit", 2))]:
            self.assertEqual(probe(Mock(side_effect=[reply(), value])), expected)


class EvidenceTest(unittest.IsolatedAsyncioTestCase):
    async def test_local_mcp_evidence(self):
        ids = ["SYNTH-BUSAN-YOUTH-001", "SYNTH-BUSAN-YOUTH-002"]
        rows = [await query(policy_id=i) for i in ids]
        stamp = rows[0]["data_as_of"]
        self.assertEqual(evidence_gaps(rows, " ".join(ids + [stamp])), ("원문",))
        self.assertEqual(set(evidence_gaps(rows, ids[0])), {"ID", "원문", "기준 시각"})
        self.assertEqual(evidence_gaps([{"request_status": "timeout"}], ""), ("자료 확인 필요",))
        self.assertEqual(evidence_gaps([rows[0], rows[0]], ""), ("ID 불일치",))
        stale = dict(rows[1], data_as_of="2026-12-15T00:00:00Z")
        self.assertEqual(evidence_gaps([rows[0], stale], ""), ("기준 시각 불일치",))
        self.assertEqual(evidence_gaps([rows[0], {}], ""), ("자료 확인 필요",))

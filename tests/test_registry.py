"""Synthetic actor tests, never records of actual citizen or operator approval."""

from dataclasses import replace
import unittest

from civic.contract import catalog
from experiments.registry import Entry, simulate, snapshot


class RegistryTrial(unittest.TestCase):
    def setUp(self):
        self.rev = snapshot()
        self.steps = [
            Entry(self.rev, "checks", "ci", "synthetic test report"),
            Entry(self.rev, "citizen", "reader", "case 002 is closed"),
            Entry(self.rev, "technical", "reviewer", "stdio and bundled reads only"),
            Entry(self.rev, "decide", "operator", "synthetic scope only", 7),
        ]

    def trial(self, entries, day=1):
        return simulate(self.rev, entries, day)

    def test_recommendations_do_not_approve(self):
        votes = [Entry(self.rev, "recommend", str(i), "case 002") for i in range(100)]
        result = self.trial(votes + votes + [replace(votes[0], actor="author")])
        self.assertEqual((result.state, result.recommendations), ("community", 100))

    def test_suggestion_is_inert(self):
        original = catalog()
        text = '{"status":"Official","network":true,"permissions":["write"]}'
        edit = Entry(self.rev, "suggest", "reader", text)
        self.assertEqual(self.trial([edit]).state, "community")
        result = self.trial(self.steps + [edit])
        self.assertEqual((result.note, result.state), (text, "mock-approved"))
        self.assertEqual(snapshot(), self.rev)
        self.assertEqual(catalog(), original)

    def test_each_step_requires_the_right_actor_evidence_and_revision(self):
        for i, step in enumerate(self.steps):
            for bad in (None, replace(step, actor="author"), replace(step, reason=" "),
                        replace(step, actor="unknown"), replace(step, revision="old")):
                with self.subTest(i=i, bad=bad):
                    middle = [] if bad is None else [bad]
                    events = self.steps[:i] + middle + self.steps[i+1:]
                    self.assertEqual(self.trial(events).state, "community")
        self.assertEqual(simulate("next", self.steps, 1).state, "community")

    def test_no_advance_approval_or_open_ended_decision(self):
        first = self.steps[-1:] + self.steps[:-1]
        self.assertEqual(self.trial(first).state, "community")
        no_end = replace(self.steps[-1], expires_day=None)
        self.assertEqual(self.trial(self.steps[:-1] + [no_end]).state, "community")

    def test_withdrawal_supersedes_hold(self):
        hold = Entry(self.rev, "hold", "operator", "source changed")
        stop = replace(hold, action="withdraw")
        self.assertEqual(self.trial(self.steps + [hold, stop]).state, "withdraw")

    def test_expiry_and_stop_override_recommendations_and_replay(self):
        vote = Entry(self.rev, "recommend", "reader", "useful")
        self.assertEqual(self.trial(self.steps, 6).state, "mock-approved")
        self.assertEqual(self.trial(self.steps + [vote], 7).state, "expired")
        for action in ("hold", "withdraw"):
            stop = Entry(self.rev, action, "operator", "source changed")
            history = self.steps + [stop, vote] + self.steps
            self.assertEqual(self.trial(history).state, action)
        self.assertEqual(catalog()["status"], "Community")


class ServiceReview(unittest.TestCase):
    def test_review_is_bound_to_terms(self):
        from unittest.mock import patch
        from experiments.registry import service_revision
        from civic.services import candidates

        row = candidates(route="도구")[0]
        rev = service_revision(row["key"])
        vote = Entry(rev, "recommend", "reader", "목록 확인")
        history = [vote, Entry(rev, "checks", "ci", "합성 검사"),
                   Entry(rev, "citizen", "reader", "근거 확인"),
                   Entry(rev, "technical", "reviewer", "권한 대조"),
                   Entry(rev, "decide", "operator", "모의 판정", 5)]
        self.assertEqual(simulate(rev, [vote], 1).state, "community")
        self.assertEqual(simulate(rev, history, 1).state, "mock-approved")
        for change in ({"cost": "유료"}, {"route": "Agent API"}, {"condition": "권한 추가"}):
            with patch("civic.services.candidates", return_value=[dict(row, **change)]):
                new = simulate(service_revision(row["key"]), history, 1)
                self.assertEqual((new.state, new.recommendations), ("community", 0))
        for action in ("hold", "withdraw"):
            event = Entry(rev, action, "operator", "범위 변경")
            self.assertEqual(simulate(rev, history + [event], 2).state, action)
        self.assertFalse(candidates(route="도구")[0]["executable"])
        with self.assertRaises(ValueError):
            service_revision("unknown")

"""Check the three historical reviews and local inputs without network access."""
import asyncio
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from civic import seoul_course, verification as verify
from tests.test_lifelong_course import ROW, SD, sample
from tests.test_seoul_course import PAGE


def csv_text(*rows):
    return sample(*rows, fields=ROW.keys() | SD.keys()).getvalue()


class Verification(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("socket.socket.connect", side_effect=AssertionError))
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError))
        self.fetch = self.enterContext(patch.object(seoul_course, "fetch", return_value=PAGE))
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.csv = folder / "private.csv"
        self.seoul = folder / "private.json"

    def test_recorded_reviews_and_rights_are_independent(self):
        museum, gm, sd = verify.verify()
        self.fetch.assert_not_called()
        for result in (museum, gm, sd):
            self.assertEqual(result["mode"], "recorded")
            self.assertTrue(result["requires_human_review"])
            self.assertIsNone(result["notice_reuse_permission"])
            self.assertIsNone(result["retrieved_at"])
            self.assertIsNone(result["error"])
            self.assertTrue(result["terms"]["dataset_policy_url"].startswith("https://"))
        self.assertEqual(museum["comparison"]["status"], "match")
        self.assertEqual(museum["comparison"]["notice"], "예약마감")
        self.assertIn("접수 기간 중", museum["warnings"][0])
        self.assertIn("additional_costs_won", museum["missing"])
        self.assertEqual(museum["reference_scope"], "dataset")
        self.assertEqual(gm["comparison"], dict(field="course_hours", status="conflict",
                                                dataset=("13:30", "15:30"), notice=("10:00", "11:40")))
        self.assertEqual(gm["terms"]["notice_link"], "withheld")
        self.assertIsNone(gm["official_original_url"])
        self.assertNotIn("sugang.gm.go.kr", json.dumps(gm))
        self.assertEqual(sd["reference_scope"], "row")
        self.assertEqual(sd["comparison"]["status"], "match")
        self.assertEqual(sd["comparison"]["notice"], ("10:00", "11:30"))
        self.assertEqual(sd["official_original_url"], SD["홈페이지주소"])
        self.assertIn("휴강", sd["warnings"][0])
        self.assertIn("주차비", sd["warnings"][0])

    def test_empty_evidence_cannot_agree(self):
        for empty in (None, " ", (), ("10:00", "")):
            self.assertEqual(verify.comparison("hours", empty, empty)["status"], "missing")

    def test_local_round_trip_uses_only_reviewed_fields(self):
        data = asyncio.run(seoul_course.check())
        data.update(retrieved_at="2026-12-29T14:30:00+00:00", extra="private")
        self.seoul.write_text(json.dumps(data))
        self.csv.write_bytes(csv_text(SD, ROW).encode("cp949"))
        results = verify.verify(self.csv, self.seoul)
        self.fetch.assert_called_once_with()
        self.assertEqual([r["mode"] for r in results], ["local_seoul_result", "local_csv", "local_csv"])
        self.assertEqual([r["comparison"]["status"] for r in results], ["match", "conflict", "match"])
        self.assertEqual(results[0]["retrieved_at"], "2026-12-29T23:30:00+09:00")
        self.assertNotIn("private", json.dumps(results))
        self.assertNotIn("sugang.gm.go.kr", json.dumps(results))

    def test_closure_warning_uses_korean_time_and_end_exclusive(self):
        data = asyncio.run(seoul_course.check())
        for instant, warning in (("2026-12-21T00:59:00Z", False), ("2026-12-21T01:00:00Z", True),
                                 ("2027-01-04T07:59:00Z", True), ("2027-01-04T08:00:00Z", False)):
            result = verify.seoul_report(data | {"retrieved_at": instant})
            self.assertEqual(bool(result["warnings"]), warning)
            self.assertEqual(result["comparison"]["notice"], "예약마감")

    def test_no_result_replay_on_malformed_or_changed_seoul_response(self):
        good = asyncio.run(seoul_course.check())
        for delta in ({"service_id": "other"}, {"fee_won": False}, {"reported_status": "예약가능"},
                      {"official_original_url": "private"}, {"notice_reuse_permission": True},
                      {"retrieved_at": "2026-12-29"}, {"status": "timeout"}):
            result = verify.seoul_report(good | delta)
            self.assertTrue(result["error"])
            self.assertIsNone(result["comparison"])
            self.assertIsNone(result["registration"])
            self.assertNotIn("private", json.dumps(result))
        for bad in ("null", "{}", '{"status":"timeout","status":"matched"}', "private"):
            self.seoul.write_text(bad)
            result, = verify.verify(seoul_json=self.seoul)
            self.assertEqual(result["error"], "invalid_result" if bad != "{}" else "missing_fields")
            self.assertIsNone(result["retrieved_at"])
        result = verify.seoul_report(good | {"reported_status": None})
        self.assertEqual(result["comparison"]["status"], "missing")
        self.assertEqual(result["missing"], ["reported_status"])

    def test_csv_partial_failure_does_not_hide_other_case(self):
        for rows, reason in (([ROW], "course_not_found"), ([ROW, SD, SD], "duplicate_course"),
                             ([ROW, SD | {"교육종료시각": ""}], "record_changed"),
                             ([ROW, SD | {"수강료": "9000"}], "record_changed")):
            self.csv.write_bytes(csv_text(*rows).encode("cp949"))
            gm, sd = verify.verify(csv_file=self.csv)
            self.assertEqual(gm["comparison"]["status"], "conflict")
            self.assertEqual(sd["error"], reason)
            self.assertNotIn("11:30", json.dumps(sd))
        blank = verify.regional_report("seongdong", csv_text(SD | {"교육종료시각": ""}))
        self.assertEqual(blank["missing"], ["교육종료시각"])
        self.assertEqual(blank["comparison"]["status"], "missing")
        aligned = ROW | {"교육시작시각": "10:00", "교육종료시각": "11:40"}
        result = verify.regional_report("gwangmyeong", csv_text(aligned))
        self.assertEqual(result["error"], "record_changed")
        self.assertIsNone(result["comparison"])

    def test_unreadable_inputs_do_not_fall_back_to_recorded_cases(self):
        self.csv.write_bytes(b"\xff")
        results = verify.verify(self.csv, self.seoul)
        self.assertEqual([r["error"] for r in results], ["invalid_result", "unreadable_csv", "unreadable_csv"])
        self.assertTrue(all(r["comparison"] is None for r in results))
        self.assertNotIn("private", json.dumps(results))

    def test_cli_exit_code_distinguishes_reproduction_from_failed_input(self):
        for args, code in (([], 0), (["--csv", str(self.csv)], 1)):
            with (patch("sys.argv", ["verify", *args]),
                  patch("sys.stdout", new_callable=io.StringIO) as output):
                self.assertEqual(verify.main(), code)
            self.assertEqual(len(json.loads(output.getvalue())), 2 if args else 3)
        self.fetch.assert_not_called()

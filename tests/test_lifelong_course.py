"""Local CSV regressions with constructed rows only."""
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import check_lifelong_course as review

HOST = "https://sugang.gm.go.kr"
ROW = {
    **review.FIELDS,
    "교육시작시각": "13:30", "교육종료시각": "15:30",
    "홈페이지주소": HOST + "/ilms/learning/learningDetail.do?lng_id=LEARNING_00091917",
    "강사명": "private,marker", "강좌내용": "ignored\ntext",
}


def sample(*rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=ROW)
    writer.writeheader()
    writer.writerows(rows)
    stream.seek(0)
    return stream


class CourseReview(unittest.TestCase):
    def test_one_record_and_no_title_fallback(self):
        other = ROW | {"홈페이지주소": HOST}
        self.assertEqual(review.compare(sample(other, ROW)), "time_conflict")
        self.assertEqual(review.compare(sample(other)), "course_not_found")
        self.assertEqual(review.compare(sample(ROW, ROW)), "duplicate_course")

    def test_altered_identity(self):
        url = ROW["홈페이지주소"]
        for bad in (url.replace(HOST, HOST + ".invalid"), url + "&other=1", url + "#x"):
            with self.subTest(bad=bad):
                self.assertEqual(review.compare(sample(ROW | {"홈페이지주소": bad})), "unexpected_address")

    def test_changed_fields_require_new_review(self):
        for field in review.REQUIRED - {"홈페이지주소"}:
            with self.subTest(field=field):
                self.assertEqual(review.compare(sample(ROW | {field: ""})), "record_changed")
        for changed in ({"수강료": "10000"}, {"데이터기준일자": "2026-12-28"},
                        {"접수시작일자": "2026-12-16"}, {"교육종료시각": "15:00"}):
            self.assertEqual(review.compare(sample(ROW | changed)), "record_changed")

    def test_bad_csv_even_after_target(self):
        text = sample(ROW).getvalue()
        for bad in (text.replace("강사명", "강좌명", 1), text.replace("수강료", "요금", 1)):
            self.assertEqual(review.compare(io.StringIO(bad)), "invalid_header")
        self.assertEqual(review.compare(io.StringIO(text + "short,row\n")), "invalid_row")

    def test_local_report_never_approves_or_echoes_input(self):
        aligned = ROW | {"교육시작시각": "10:00", "교육종료시각": "11:40"}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "private.csv"
            for raw, reason in ((sample(ROW).getvalue().encode("cp949"), "time_conflict"),
                                (sample(aligned).getvalue().encode("cp949"), "time_matches_prior_notice"),
                                (b"\xff", "unreadable_csv")):
                path.write_bytes(raw)
                with (patch("socket.socket.connect", side_effect=AssertionError),
                      patch("sys.argv", ["check", str(path)]),
                      patch("sys.stdout", new_callable=io.StringIO) as output):
                    code = review.main()
                expected = {"status": "review_required", "reason": reason}
                if reason == "time_conflict":
                    expected.update(csv_hours=["13:30", "15:30"], notice_hours_at_review=["10:00", "11:40"])
                self.assertEqual(json.loads(output.getvalue()), expected)
                self.assertEqual(code, 0 if reason == "time_conflict" else 1)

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
    **review.GWANGMYEONG.fields,
    "교육시작시각": "13:30", "교육종료시각": "15:30",
    "홈페이지주소": HOST + "/ilms/learning/learningDetail.do?lng_id=LEARNING_00091917",
    "강사명": "private,marker", "강좌내용": "ignored\ntext",
}


def sample(*rows, fields=ROW):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields)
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
        for field in (review.REQUIRED | review.GWANGMYEONG.fields.keys()) - {"홈페이지주소"}:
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


SD = {
    "제공기관코드": "3030000", "제공기관명": "서울특별시 성동구",
    "운영기관명": "서울특별시 성동구 평생학습관",
    "강좌명": "내 손안의 AI 비서. 스마트폰으로 쉽게 배우는 생성형 AI（금10시）",
    "접수시작일자": "2026-09-14", "접수종료일자": "2026-09-18",
    "교육시작일자": "2026-10-02", "교육종료일자": "2026-11-06",
    "교육시작시각": "10:00", "교육종료시각": "11:30", "운영요일": "금",
    "강좌정원수": "20", "접수방법구분": "인터넷",
    "교육대상구분": "성인", "수강료": "0", "데이터기준일자": "2026-10-19",
    "홈페이지주소": "https://www.sd.go.kr/booking/webEduDetail.do?key=4916&eduMngNo=934&searchCheck=E2", "강사명": "private,marker",
}


class SeongdongReview(unittest.TestCase):
    def run_csv(self, *rows):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sample.csv"
            path.write_bytes(sample(*rows, fields=SD).getvalue().encode("cp949"))
            with (patch("socket.socket.connect", side_effect=AssertionError),
                  patch("sys.argv", ["check", "--region", "seongdong", str(path)]),
                  patch("sys.stdout", new_callable=io.StringIO) as output):
                code = review.main()
            self.assertNotIn("private", output.getvalue())
            return code, json.loads(output.getvalue())

    def test_distinguishes_sessions_and_preserves_review_boundary(self):
        other = SD | {"홈페이지주소": SD["홈페이지주소"].replace("934", "933"),
                      "교육시작시각": "13:00", "교육종료시각": "14:30"}
        code, result = self.run_csv(other, SD)
        self.assertEqual(code, 0)
        self.assertEqual(result["status"], "review_required")
        self.assertEqual(result["reason"], "time_matches_prior_notice")
        self.assertEqual(result["csv_hours"], ["10:00", "11:30"])
        self.assertEqual(result["notice_hours_at_review"], result["csv_hours"])
        self.assertEqual(result["source_url"], "https://www.data.go.kr/data/15013110/standard.do")
        self.assertEqual(result["official_original_url"], SD["홈페이지주소"])
        self.assertEqual(result["notice_policy_url"], "https://www.sd.go.kr/main/contents.do?key=1826")
        self.assertEqual(result["reviewed_on"], "2026-12-30")
        self.assertEqual(result["reference_date"], "2026-10-19")
        self.assertEqual(self.run_csv(other)[1]["reason"], "course_not_found")

    def test_drift_never_reports_reviewed_hours(self):
        for field, value in (("운영요일", "목"), ("교육시작시각", "13:00"), ("교육종료시각", ""),
                             ("강좌정원수", "10"), ("접수방법구분", "방문접수"),
                             ("수강료", ""), ("교육대상구분", "청소년"), ("데이터기준일자", "2026-12-30"),
                             ("접수종료일자", "2026-09-14"), ("교육종료일자", "2026-11-13")):
            with self.subTest(field=field):
                self.assertEqual(self.run_csv(SD | {field: value}),
                                 (1, {"status": "review_required", "reason": "record_changed"}))

    def test_duplicate_or_changed_address(self):
        self.assertEqual(self.run_csv(SD, SD)[1]["reason"], "duplicate_course")
        url = SD["홈페이지주소"]
        for bad in (url + "&eduMngNo=933", url.replace("sd.go.kr", "sd.go.kr.invalid")):
            self.assertEqual(self.run_csv(SD | {"홈페이지주소": bad})[1]["reason"], "unexpected_address")
        self.assertEqual(self.run_csv(SD, SD | {"홈페이지주소": url.replace("934", "9340")})[0], 0)

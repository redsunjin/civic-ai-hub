"""전국평생학습강좌 CSV 한 행과 수동 검토한 개별 공고의 시간 대조. 외부 접속 없음."""
import argparse
import csv
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class Course:
    marker: str
    address: str
    fields: dict
    csv_hours: tuple
    notice_hours: tuple
    reviewed_on: str
    notice_policy_url: Optional[str] = None


GWANGMYEONG = Course(
    marker="LEARNING_00091917",
    address="https://sugang.gm.go.kr/ilms/learning/learningDetail.do?lng_id=" + "LEARNING_00091917",
    fields={
        "제공기관코드": "3900000",
        "제공기관명": "경기도 광명시",
        "운영기관명": "경기도 광명시 인생플러스센터",
        "강좌명": "[월간 100분 팝업클래스]그림책 명상",
        "접수시작일자": "2026-12-07",
        "접수종료일자": "2026-12-11",
        "교육시작일자": "2026-12-16",
        "교육종료일자": "2026-12-16",
        "교육대상구분": "성인",
        "수강료": "0",
        "데이터기준일자": "2026-10-16",
    },
    csv_hours=("13:30", "15:30"),
    notice_hours=("10:00", "11:40"),
    reviewed_on="2026-12-29",
)

SEONGDONG = Course(
    marker="eduMngNo=934",
    address="https://www.sd.go.kr/booking/webEduDetail.do?key=4916&eduMngNo=934&searchCheck=E2",
    fields={
        "제공기관코드": "3030000",
        "제공기관명": "서울특별시 성동구",
        "운영기관명": "서울특별시 성동구 평생학습관",
        "강좌명": "내 손안의 AI 비서. 스마트폰으로 쉽게 배우는 생성형 AI（금10시）",
        "접수시작일자": "2026-09-14",
        "접수종료일자": "2026-09-18",
        "교육시작일자": "2026-10-02",
        "교육종료일자": "2026-11-06",
        "운영요일": "금",
        "강좌정원수": "20",
        "접수방법구분": "인터넷",
        "교육대상구분": "성인",
        "수강료": "0",
        "데이터기준일자": "2026-10-19",
    },
    csv_hours=("10:00", "11:30"),
    notice_hours=("10:00", "11:30"),
    reviewed_on="2026-12-30",
    notice_policy_url="https://www.sd.go.kr/main/contents.do?key=1826",
)

SOURCE = "https://www.data.go.kr/data/15013110/standard.do"
COURSES = {"gwangmyeong": GWANGMYEONG, "seongdong": SEONGDONG}
REQUIRED = {"홈페이지주소", "교육시작시각", "교육종료시각"}


def inspect_csv(stream, course):
    """Return a reason and missing field names, never unreviewed row values."""
    reader = csv.DictReader(stream, strict=True)
    names = reader.fieldnames or []
    required = REQUIRED | course.fields.keys()
    if not required.issubset(names) or len(names) != len(set(names)) or "" in names:
        return "invalid_header", sorted(required.difference(names))
    marker = re.compile(r"(?<!\w)" + re.escape(course.marker) + r"(?!\w)")
    target = None
    for row in reader:
        if None in row or None in row.values():
            return "invalid_row", []
        address = row["홈페이지주소"]
        if not marker.search(address):
            continue
        # Never navigate to a URL from the file or print the row.
        if address != course.address:
            return "unexpected_address", []
        if target is not None:
            return "duplicate_course", []
        target = row
    if target is None:
        return "course_not_found", []
    missing = sorted(k for k in required if not target[k].strip())
    if missing:
        return "record_changed", missing
    hours = (target["교육시작시각"], target["교육종료시각"])
    if any(target[k] != v for k, v in course.fields.items()):
        return "record_changed", []
    if hours == course.notice_hours:
        return "time_matches_prior_notice", []
    return ("time_conflict" if hours == course.csv_hours else "record_changed"), []


def compare(stream, course=GWANGMYEONG):
    return inspect_csv(stream, course)[0]


def expected_reason(course):
    return "time_conflict" if course.csv_hours != course.notice_hours else "time_matches_prior_notice"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path)
    parser.add_argument("--region", choices=COURSES, default="gwangmyeong")
    args = parser.parse_args()
    course = COURSES[args.region]
    try:
        with args.csv_file.open(encoding="cp949", newline="") as stream:
            reason = compare(stream, course)
    except (OSError, UnicodeError, csv.Error):
        reason = "unreadable_csv"
    report = {"status": "review_required", "reason": reason}
    # Exit success only when the reviewed CSV and its original outcome are reproduced.
    expected = expected_reason(course)
    if reason == expected:
        report.update(csv_hours=course.csv_hours, notice_hours_at_review=course.notice_hours)
        # Only link the notice whose source and usage policy were reviewed for citation.
        if course.notice_policy_url:
            report.update(
                source_url=SOURCE,
                official_original_url=course.address,
                notice_policy_url=course.notice_policy_url,
                reviewed_on=course.reviewed_on,
                reference_date=course.fields["데이터기준일자"],
            )
    print(json.dumps(report))
    return int(reason != expected)


if __name__ == "__main__":
    raise SystemExit(main())

"""전국평생학습강좌 CSV 한 행과 수동 검토한 광명시 공고의 시간 대조. 외부 접속 없음."""
import argparse
import csv
import json
from pathlib import Path

COURSE_ID = "LEARNING_00091917"
NOTICE_HOURS = ("10:00", "11:40")  # 2026-12-29에 공고의 교육시간과 소개에서 확인
CSV_HOURS = ("13:30", "15:30")
FIELDS = {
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
}
REQUIRED = set(FIELDS) | {"홈페이지주소", "교육시작시각", "교육종료시각"}


def compare(stream):
    reader = csv.DictReader(stream, strict=True)
    names = reader.fieldnames or []
    if not REQUIRED.issubset(names) or len(names) != len(set(names)) or "" in names:
        return "invalid_header"
    target = None
    for row in reader:
        if None in row or None in row.values():
            return "invalid_row"
        address = row["홈페이지주소"]
        if COURSE_ID not in address:
            continue
        # Never navigate to a URL from the file or print the row.
        if address != ("https://sugang.gm.go.kr/ilms/learning/learningDetail.do?lng_id=" + COURSE_ID):
            return "unexpected_address"
        if target is not None:
            return "duplicate_course"
        target = row
    if target is None:
        return "course_not_found"
    hours = (target["교육시작시각"], target["교육종료시각"])
    if any(target[k] != v for k, v in FIELDS.items()):
        return "record_changed"
    if hours == NOTICE_HOURS:
        return "time_matches_prior_notice"
    return "time_conflict" if hours == CSV_HOURS else "record_changed"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", type=Path)
    args = parser.parse_args()
    try:
        with args.csv_file.open(encoding="cp949", newline="") as stream:
            reason = compare(stream)
    except (OSError, UnicodeError, csv.Error):
        reason = "unreadable_csv"
    report = {"status": "review_required", "reason": reason}
    if reason == "time_conflict":
        report.update(csv_hours=CSV_HOURS, notice_hours_at_review=NOTICE_HOURS)
    print(json.dumps(report))
    return int(reason != "time_conflict")


if __name__ == "__main__":
    raise SystemExit(main())

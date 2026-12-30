"""세 교육 사례의 기존 검토 기록과 로컬 입력을 대조합니다. 외부 접속 없음."""
import argparse
import csv
from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path

from civic import seoul_course as seoul
from scripts import check_lifelong_course as courses

RECORDED = object()
REVIEW_TIMES = {"gwangmyeong": "23:50", "seongdong": "07:47"}
KST = timezone(timedelta(hours=9))
PORTAL_TERMS = "https://www.data.go.kr/ugs/selectPortalPolicyView.do"
SEOUL_TERMS = "https://www.seoul.go.kr/helper/copyright.do"
ATTRIBUTION = "서울특별시 공공데이터 · 서울시 교육 공공서비스예약 정보 (OA-2268)"


def comparison(field, dataset, notice):
    """Only compare two present observations of the same field."""
    def absent(value):
        if isinstance(value, (tuple, list)):
            return not value or any(absent(v) for v in value)
        return value is None or (isinstance(value, str) and not value.strip())

    if absent(dataset) or absent(notice):
        status = "missing"
    else:
        status = "match" if type(dataset) is type(notice) and dataset == notice else "conflict"
    return dict(field=field, dataset=dataset, notice=notice, status=status)


def report(case, mode, *, title, provider, identifier, source, original, reference_date,
           reference_scope, reviewed_at, terms):
    return dict(case=case, mode=mode, title=title, provider=provider, record_id=identifier,
                timezone="Asia/Seoul",
                source_url=source, official_original_url=original,
                reference_date=reference_date, reference_scope=reference_scope,
                reviewed_at=reviewed_at, retrieved_at=None, terms=terms,
                notice_reuse_permission=None, requires_human_review=True,
                registration=None, comparison=None, missing=[], warnings=[], error=None)


def blocked(result, reason, missing=()):
    # Keep the intended source and review metadata, never substitute old observations.
    if reason == "course_not_found":
        missing = ["course_record"]
    if missing:
        field = "reservation_status" if result["case"] == "seoul" else "course_hours"
        result["comparison"] = comparison(field, None, None)
    result.update(error=reason, missing=list(missing))
    return result


def regional_report(region, csv_text=RECORDED):
    course = courses.COURSES[region]
    # A policy link alone never authorizes publishing a notice URL.
    public = region == "seongdong" and course.notice_policy_url is not None
    result = report(
        region, "recorded" if csv_text is RECORDED else "local_csv",
        title=course.fields["강좌명"], provider=course.fields["제공기관명"], identifier=course.marker,
        source=courses.SOURCE, original=course.address if public else None,
        reference_date=course.fields["데이터기준일자"], reference_scope="row",
        reviewed_at=f"{course.reviewed_on}T{REVIEW_TIMES[region]}+09:00",
        terms=dict(dataset="기관 CSV 이용허락범위 제한 없음", attribution=course.fields["제공기관명"],
                   dataset_policy_url=PORTAL_TERMS,
                   notice_link="public" if public else "withheld",
                   notice=("공공누리 미표시 자료 이용 전 사전 협의" if public else
                           "링크·인용·재배포 전 협의와 허락 필요. 상세 링크 비공개"),
                   notice_policy_url=course.notice_policy_url))
    if csv_text is not RECORDED:
        if not isinstance(csv_text, str):
            return blocked(result, "unreadable_csv")
        try:
            reason, missing = courses.inspect_csv(io.StringIO(csv_text, newline=""), course)
        except csv.Error:
            return blocked(result, "unreadable_csv")
        if reason != courses.expected_reason(course):
            if reason == "time_matches_prior_notice":
                reason = "record_changed"
            return blocked(result, reason, missing)
    result["registration"] = [course.fields["접수시작일자"], course.fields["접수종료일자"]]
    result["comparison"] = comparison("course_hours", course.csv_hours, course.notice_hours)
    result["missing"] = ["notice_updated_at"]
    if region == "seongdong":
        result["warnings"] = ["공고상 10월 9일 휴강, 총 5회. 주차비 별도"]
    else:
        result["warnings"] = ["교육시간 미확정. 공고상 광명시 지역 제한"]
    return result


def seoul_report(data=RECORDED):
    result = report(
        "seoul", "recorded" if data is RECORDED else "local_seoul_result",
        title=seoul.TITLE, provider="서울특별시", identifier=seoul.ID,
        source=seoul.SOURCE, original=seoul.URL,
        reference_date="2026-12-29", reference_scope="dataset",
        reviewed_at="2026-12-29T23:30+09:00",
        terms=dict(dataset="서울특별시 공공데이터 출처 표시", attribution=ATTRIBUTION,
                   dataset_policy_url=seoul.TERMS,
                   notice_link="public",
                   notice="공공누리 미표시 자료 이용 전 사전 협의", notice_policy_url=SEOUL_TERMS))
    # The dataset and the notice both reported closure. Dates alone imply no availability.
    status = "예약마감"
    observed = datetime.fromisoformat(result["reviewed_at"])
    if data is not RECORDED:
        if not isinstance(data, dict):
            return blocked(result, "invalid_result")
        if data.get("status") in ("timeout", "source_error", "review_required"):
            return blocked(result, data["status"])
        expected = dict(status="matched", service_id=seoul.ID, is_synthetic=False,
                        source_url=seoul.SOURCE, official_original_url=seoul.URL,
                        terms_url=seoul.TERMS, attribution=ATTRIBUTION, provider="서울특별시",
                        dataset_updated_on_at_review=result["reference_date"],
                        registration_start=seoul.START, registration_end=seoul.END,
                        course_day=seoul.DAY, timezone="Asia/Seoul", reported_status=status,
                        topic="서울역사박물관 정원용 특별전 연계 특강",
                        fee_won=0, audience="성인", requires_human_review=True,
                        notice_reuse_permission=None, record_updated_at=None, additional_costs_won=None)
        missing = sorted(k for k in expected.keys() | {"retrieved_at"}
                         if k not in data or (expected.get(k, True) is not None
                                              and data[k] in (None, "")))
        if missing:
            return blocked(result, "missing_fields", missing)
        if any(type(data[k]) is not type(v) or data[k] != v for k, v in expected.items()):
            return blocked(result, "record_changed")
        try:
            observed = datetime.fromisoformat(data["retrieved_at"])
            if observed.tzinfo is None:
                return blocked(result, "invalid_timestamp")
            observed = observed.astimezone(KST)
        except (ValueError, TypeError, OverflowError):
            return blocked(result, "invalid_timestamp")
        result["retrieved_at"] = observed.isoformat()
        status = data["reported_status"]
    result["comparison"] = comparison("reservation_status", "예약마감", status)
    result["registration"] = [seoul.START, seoul.END]
    result["missing"] = ["record_updated_at", "additional_costs_won"]
    start, end = (datetime.strptime(t, "%Y.%m.%d %H:%M").replace(tzinfo=KST)
                  for t in result["registration"])
    if start <= observed < end and status == "예약마감":
        result["warnings"].append("접수 기간 중 이미 예약마감")
    return result


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate key")
    return obj


def verify(csv_file=None, seoul_json=None):
    if csv_file is None and seoul_json is None:
        return [seoul_report(), *(regional_report(key) for key in courses.COURSES)]
    results = []
    if seoul_json is not None:
        try:
            data = json.loads(seoul_json.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
        except (OSError, ValueError, RecursionError):
            data = None
        results.append(seoul_report(data))
    if csv_file is not None:
        try:
            text = csv_file.read_bytes().decode("cp949")
        except (OSError, UnicodeError):
            text = None
        results.extend(regional_report(key, text) for key in courses.COURSES)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, help="전국평생학습강좌 CSV (CP949)")
    parser.add_argument("--seoul-json", type=Path, help="서울시 별도 검사에서 저장한 JSON")
    args = parser.parse_args()
    results = verify(args.csv, args.seoul_json)
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return int(any(item["error"] for item in results))


if __name__ == "__main__":
    raise SystemExit(main())

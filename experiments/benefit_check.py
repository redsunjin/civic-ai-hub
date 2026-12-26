"""Opt-in local diagnostic for one free agent. Never return raw provider text."""
import asyncio
import getpass
import re
import sys
import warnings

import httpx2 as httpx

from civic.contract import IDS
from civic.run import query
from experiments.agent_session import evidence_gaps, message, probe

URL = "https://gov-benefit-finder.agent.be-myagent.ai/agent/v1/run"


def exchange(client, key, body):
    try:
        response = client.post(URL, headers={"x-api-key": key}, json=body)
        if response.status_code != 200:
            return response.status_code, {}
        data = response.json()
        return 200, data if isinstance(data, dict) else {}
    except httpx.TimeoutException:
        raise TimeoutError from None
    except httpx.HTTPError:
        raise OSError from None
    except ValueError:
        return 200, {}


def summary(rows):
    # Only project a fixed fixture. Never forward provider or connector free text.
    if set(evidence_gaps(rows, "")) != {"ID", "기준 시각", "원문"}:
        raise ValueError
    parts = []
    for row, expected, status in zip(rows, IDS[:2], ("unknown", "reported_closed"), strict=True):
        item = row["items"][0]
        if (item["policy_id"] != expected or item["application_status"] != status
                or item["official_original_url"] is not None
                or row["data_as_of"] != "2026-12-16T00:00:00Z"):
            raise ValueError
        parts.append(expected + " " + status)
    return ("합성 교육 자료입니다. 기준 2026-12-16T00:00:00Z, 원문 없음. " +
            ", ".join(parts) + ". 두 ID, 각 상태, 기준 시각, 원문 유무만 그대로 요약하세요.")


def run(send, rows):
    prompt = summary(rows)
    initial_session = None

    def benefits(body):
        nonlocal initial_session
        code, data = send(body)
        if "session_id" not in body:
            initial_session = data.get("session_id")
        return code, data

    report = probe(benefits)
    if report.status != "review_required" or report.missing:
        return report
    # Separate evidence test from the benefits session.
    code, data = send({"input_value": prompt})
    answer = message(data)
    if code != 200 or not answer:
        return "evidence_error"
    session = data.get("session_id")
    if not isinstance(session, str) or not session.strip():
        return "missing_session"
    if session == initial_session:
        return "reused_session"
    if (set(evidence_gaps(rows, answer)) != {"원문"} or
            not all(re.search(re.escape(i) + r"[^\n]{0,60}?" + status, answer)
                    for i, status in zip(IDS[:2], ("unknown", "reported_closed"), strict=True))
            or not re.search(r"원문.{0,12}(없|미제공)", answer)
            or re.search(r"https?://", answer, re.I)):
        return "missing_markers"
    code, result = send({"input_value": "두 번째 강좌는? ID, 접수 상태, 기준 시각, 원문 유무만 답하세요.",
                         "session_id": session})
    if code != 200 or not message(result):
        return "follow_up_error"
    if result.get("session_id", session) != session:
        return "changed_session"
    text = message(result)
    markers = (IDS[1], rows[1]["data_as_of"], "reported_closed", "원문")
    if (any(m not in text for m in markers) or IDS[0] in text or
            not re.search(r"원문.{0,12}(없|미제공)", text) or re.search(r"https?://", text, re.I)):
        return "ambiguous_follow_up"
    return "markers_present_manual_review_required"


async def records():
    return [await query(policy_id=i) for i in IDS[:2]]


def main():
    if sys.argv[1:] != ["--confirmed-free"] or not sys.stdin.isatty():
        return "무료 조건 확인 후 대화형 터미널에서만 실행하세요."
    rows = asyncio.run(records())
    summary(rows)
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        key = getpass.getpass("정부 혜택 지원금 찾기 전용 키 (표시 안 됨, 합성 질문 최대 4회) > ")
    if not re.fullmatch(r"pk_prod_[A-Za-z0-9._~-]{8,512}", key):
        return "invalid_key_format"
    with httpx.Client(timeout=60, trust_env=False, follow_redirects=False) as client:
        return run(lambda body: exchange(client, key, body), rows)


if __name__ == "__main__":
    try:
        print(main())
    except (Exception, KeyboardInterrupt):
        print("검사 중단 · 자동 재시도 없음")
        sys.exit(1)

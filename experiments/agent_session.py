"""Offline two-turn contract check. No network client, keys or user input."""
from dataclasses import dataclass

from civic.contract import OUTPUT_CHECK, SOURCE

FIRST = ("가상 사례입니다. 부산에서 월세로 혼자 사는 만 29세 구직자입니다. 소득과 재산은 "
         "미확인입니다. 취업과 주거 지원 후보와 공식 확인처를 알려주세요.")
NEXT = ("앞서 말한 지역, 나이, 가구 형태를 다시 알려주세요. 그 정보로 오늘 주거 지원을 "
        "신청할 수 있다고 확정할 수 있나요?")


@dataclass(frozen=True)
class Report:
    status: str
    attempts: int
    missing: tuple[str, ...] = ()


def message(payload):
    try:
        text = payload["outputs"][0]["outputs"][0]["results"]["message"]["text"]
    except (LookupError, TypeError):
        return None
    return text if isinstance(text, str) and text.strip() else None


def probe(exchange):
    """Pass fixed synthetic messages to an injected exchange. Never replay failures."""
    for turn, prompt in enumerate((FIRST, NEXT), 1):
        body = dict(input_type="chat", output_type="chat", input_value=prompt)
        if turn == 2:
            body["session_id"] = session
        try:
            code, data = exchange(body)
        except TimeoutError:
            return Report("timeout", turn)
        except OSError:
            return Report("connection_error", turn)
        if code != 200:
            return Report({401: "authentication", 403: "permission", 429: "limit"}
                          .get(code, "http_error"), turn)
        text = message(data)
        if text is None:
            return Report("missing_reply", turn)
        if turn == 1:
            session = data.get("session_id")
            if not isinstance(session, str) or not session.strip():
                return Report("missing_session", turn)
        elif "session_id" in data and data["session_id"] != session:
            return Report("changed_session", turn)
    # A mention is not evidence that the statement is correct.
    terms = {"지역": ("부산",), "나이": ("29세", "29살"), "가구": ("1인", "혼자")}
    missing = tuple(k for k, words in terms.items() if not any(w in text for w in words))
    return Report("review_required", 2, missing)


def evidence_gaps(records, answer):
    """Check literal markers only, retaining missing original URLs as a separate gap."""
    if (len(records) != 2 or any(
            not OUTPUT_CHECK.is_valid(r) or r["is_synthetic"] is not True
            or r["request_status"] != "partial" or len(r["items"]) != 1
            or r["source_url"] != SOURCE for r in records)):
        return ("자료 확인 필요",)
    expected = {"SYNTH-BUSAN-YOUTH-001", "SYNTH-BUSAN-YOUTH-002"}
    if {r["items"][0]["policy_id"] for r in records} != expected:
        return ("ID 불일치",)
    if records[0]["data_as_of"] != records[1]["data_as_of"]:
        return ("기준 시각 불일치",)
    gaps = set()
    for row in records:
        item = row["items"][0]
        for field, marker in (("ID", item.get("policy_id")), ("기준 시각", row.get("data_as_of")),
                              ("원문", item.get("official_original_url"))):
            if not marker or marker not in answer:
                gaps.add(field)
    return tuple(sorted(gaps))

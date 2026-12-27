"""Offline task runner. Only the local synthetic MCP profile is enabled."""
import asyncio
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from pathlib import Path
import json
import logging
import re
import sys

from .contract import IDS, INPUT_CHECK, OUTPUT_CHECK, OK, ROOT, TOOL, catalog, read_fixture, result
from .run import APPLICATION, STATUS, query
from .server import lookup
from .community import revision

# One pinned local example. Public proposals have no execution authority.
BUNDLE = ROOT / "combinations/busan-learning.json"
PIN = "592529b7c129fd1e807516272c4ca29f10a1d4f26e9380d11f577e98a6423e1e"


def shared_context(meta):
    raw = BUNDLE.read_bytes()
    if sha256(raw).hexdigest() != PIN:
        raise ValueError("combination_changed")
    bundle = json.loads(raw)
    if bundle["withdrawn"] or bundle["scope"] != "local-synthetic-only":
        raise ValueError("combination_scope")
    selected = {}
    for ref in bundle["members"]:
        path = ROOT / "community" / ref["kind"] / (ref["id"] + ".json")
        if path.is_symlink() or path.parent.is_symlink():
            raise ValueError("unexpected link")
        item = json.loads(path.read_bytes())
        if (item["withdrawn"] or revision(item) != ref["revision"]
                or any(item[k] != ref[k] for k in ("kind", "id", "version"))):
            raise ValueError("member_changed")
        selected[ref["kind"]] = item
    tool = selected["mcp"]
    if any(meta[k] != tool[k] for k in ("id", "version", "permissions")):
        raise ValueError("tool_changed")
    fingerprint = sha256(raw + Path(__file__).read_bytes()
                         + (ROOT / "civic/community.py").read_bytes()).hexdigest()
    return bundle | {"rules": selected["context"]["rules"], "skill": selected["skill"]["id"],
                     "revision": fingerprint}


# Full-match grammar: unsupported clauses never become tool arguments.
TOPICS = {
    "취업": "일자리", "일자리": "일자리", "일자리상담": "상담", "취업상담": "상담",
    "상담": "상담", "무료교육": "무료 교육", "무료강좌": "무료 교육",
    "교육": "교육", "창업": "창업", "진로": "진로", "주거": "주거",
    "진로교육": "진로", "주거교육": "주거",
}
CLAUSE = re.compile(
    r"(?:부산(?:시|에서|에)?)?(?:청년)?"
    r"(" + "|".join(map(re.escape, TOPICS)) + r")"
    r"(?:준비하면서받을수있는)?(?:지원사업|지원|프로그램)?"
    r"(?:은|는|을|를|도)?(?:함께|같이)?(?:찾아|알려|보여|조회해|비교해)?(?:줘|주세요)?"
)
COURSES = {IDS[0]: "진로", IDS[1]: "주거"}
LIMIT = 3
STOP = {"withdrawn", "source_error", "protocol_error", "invalid_input"}


@dataclass(frozen=True)
class Step:
    search: str
    tool: str = TOOL
    policy_id: str | None = None

    def arguments(self):
        if self.policy_id is None:
            return {"search": self.search}
        return {"policy_id": self.policy_id}


def plan(question):
    if not isinstance(question, str) or len(question) > 160:
        return ()
    text = re.sub(r"[ \t]", "", question).rstrip("?.!")
    text = re.sub(r"^(?:부산(?:시)?에사는)?청년인데", "", text)
    searches = []
    for part in re.split("그리고|이랑|하고|및|와|과|랑|,|·", text):
        match = CLAUSE.fullmatch(part)
        if not match:
            return ()
        search = TOPICS[match[1]]
        if search not in searches:
            searches.append(search)
    return tuple(Step(s) for s in searches) if len(searches) <= LIMIT else ()


def checked(args, data):
    if not isinstance(data, dict) or not OUTPUT_CHECK.is_valid(data):
        return result("protocol_error")
    status = data["request_status"]
    if status not in OK | {"data_expired"}:
        return result(status)
    # Bind evidence to the pinned synthetic record, including candidate order.
    expected = lookup(args)
    if expected["request_status"] in STOP:
        return expected
    try:
        if datetime.fromisoformat(data["retrieved_at"]).utcoffset() is None:
            return result("protocol_error")
    except (ValueError, TypeError):
        return result("protocol_error")
    if data != dict(expected, retrieved_at=data["retrieved_at"]):
        return result("protocol_error")
    return expected | {"retrieved_at": data["retrieved_at"]}


async def execute(steps, *, read=query):
    """Validate the entire plan before any call. Never execute response text."""
    if (not isinstance(steps, tuple) or not 1 <= len(steps) <= LIMIT or
            any(type(s) is not Step or s.tool != TOOL or not isinstance(s.search, str)
                or s.search not in TOPICS.values() or not INPUT_CHECK.is_valid(s.arguments())
                or (s.policy_id is not None and
                    (len(steps) != 1 or COURSES.get(s.policy_id) != s.search))
                for s in steps) or len({s.search for s in steps}) != len(steps)):
        return {"state": "clarify", "steps": []}
    trace = []
    stopped = False
    for step in steps:
        args = step.arguments()
        entry = dict(tool=step.tool, arguments=args, status="skipped", evidence=None)
        trace.append(entry)
        if stopped:
            continue
        try:
            meta = catalog()
            blocked, _ = read_fixture(meta)
            if not blocked:
                context = shared_context(meta)
                entry["combination"] = context
        except (OSError, KeyError, TypeError, ValueError):
            blocked = "source_error"
        if blocked:
            data = result(blocked)
        else:
            try:
                data = checked(args, await asyncio.wait_for(read(**args), timeout=12))
            except TimeoutError:
                data = result("timeout")
            except (OSError, EOFError):
                data = result("connector_terminated")
            except (ValueError, TypeError, KeyError):
                data = result("protocol_error")
        if (data["request_status"] == "choose" and step.search == "무료 교육"
                and entry["combination"]["skill"] == "compare-courses"):
            entry["comparison"] = [
                {"policy_id": item["policy_id"], "status": item["application_status"],
                 "fee_won": 0, "materials_fee_won": None}
                for item in sorted(data["candidates"], key=lambda row: row["policy_id"])
            ]
        entry.update(status=data["request_status"], evidence=data)
        stopped = entry["status"] in STOP
    states = {s["status"] for s in trace}
    if states - OK:
        state = "partial_failure" if states & OK else "failed"
    elif "choose" in states:
        state = "choose"
    elif states == {"empty"}:
        state = "empty"
    else:
        state = "review"
    return {"state": state, "steps": trace}


def describe(report):
    yield "부산 청년 · 합성 자료 · 개별 공고 원문 없음"
    if not report["steps"]:
        yield "조회하지 않았습니다. 예시 — 취업과 무료 교육을 찾아줘"
        return
    context = report["steps"][0].get("combination")
    if context:
        yield f'공유 조합 {context["id"]} {context["version"]} · Community · 읽기 전용'
        yield from context["rules"]
    for step in report["steps"]:
        data = step["evidence"]
        label = next(iter(step["arguments"].values()))
        if data is None:
            yield label + " · 앞 단계 이상으로 중단"
            continue
        yield label + " · " + STATUS[step["status"]]
        for index, item in enumerate(data["items"] + data["candidates"], 1):
            yield f'  {index}. {item["title"]} · {APPLICATION[item["application_status"]]}'
        if step.get("comparison"):
            yield "  수강료 0원 · 재료비 확인 필요"
        if data["candidates"]:
            yield f'  상세 조회 — python -m civic.run --search "{label}" --pick 번호'
        yield f'  기준 {data["data_as_of"] or "미확인"} · 조회 {data["retrieved_at"]}'


def main():
    logging.disable(logging.CRITICAL)
    if sys.argv[1:] not in ([], ["--json"]):
        sys.exit("질문은 표준 입력으로 보내세요. 옵션은 --json만 지원합니다.")
    question = sys.stdin.read(161) if not sys.stdin.isatty() else sys.stdin.readline(161)
    report = asyncio.run(execute(plan(question.removesuffix("\n"))))
    print(json.dumps(report, ensure_ascii=False) if sys.argv[1:] else "\n".join(describe(report)))
    if report["state"] in {"failed", "partial_failure", "clarify"}:
        sys.exit(1)


if __name__ == "__main__":
    main()

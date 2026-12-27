"""One-shot local route selection for the pinned Civic AI example."""
import asyncio
from dataclasses import dataclass, replace
from hashlib import sha256
import json
import logging
import os
import sys

from .agent import COURSES, Step, describe, execute, plan, shared_context
from .contract import ROOT, TOOL, catalog, read_fixture
from .run import SafeParser, query

DEVICE = ROOT / "experiments/connector.swift"
ROUTES = {"direct": "AI 없이 직접 조회", "local": "Mac 기기 내장 AI"}


class Blocked(Exception):
    """Only public reason codes, never native model output."""


@dataclass(frozen=True)
class Review:
    route: str
    terms: tuple[str, ...]
    combination: str
    revision: str
    prompt: str
    adapter: str
    target: str | None = None
    cost_won: int = 0
    external: bool = False
    permission: str = "read:bundled-synthetic-fixture"


def prepare(route, terms, include_context):
    if type(include_context) is not bool or type(route) is not str or route not in ROUTES or (include_context and route != "local"):
        raise Blocked("route")
    try:
        meta = catalog()
        if read_fixture(meta)[0]:
            raise Blocked("permission")
        bundle = shared_context(meta)
        adapter = sha256(DEVICE.read_bytes()).hexdigest() if route == "local" else ""
    except (OSError, ValueError, KeyError, TypeError):
        raise Blocked("changed") from None
    payload = {"tool": TOOL, "searches": terms}
    if include_context:
        payload["rules"] = bundle["rules"]
    prompt = json.dumps(payload, ensure_ascii=False) if route == "local" else ""
    return Review(route, terms, bundle["id"] + " " + bundle["version"],
                  bundle["revision"], prompt, adapter)


async def device(prompt):
    if sys.platform != "darwin":
        raise Blocked("unavailable")
    proc = await asyncio.create_subprocess_exec(
        "/usr/bin/swift", str(DEVICE),
        env={"HOME": os.environ["HOME"], "PATH": "/usr/bin:/bin"},
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL)
    try:
        raw, _ = await proc.communicate((prompt + "\n").encode())
        if proc.returncode or len(raw) > 1024:
            raise Blocked("unavailable")
        return json.loads(raw)
    finally:
        if proc.returncode is None:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
            await proc.wait()


class Session:
    def __init__(self, question, route="direct", *, include_context=False, target=None):
        if target is None:
            self._steps = plan(question)
        elif question is None and isinstance(target, str) and target in COURSES:
            self._steps = (Step(COURSES[target], policy_id=target),)
        else:
            raise Blocked("clarify")
        if not self._steps:
            raise Blocked("clarify")
        self._route = route
        self._include = include_context
        self._review = self._current()
        self._closed = False
        self._cancelled = False

    def _current(self):
        review = prepare(self._route, tuple(step.search for step in self._steps), self._include)
        return replace(review, target=self._steps[0].policy_id)

    @property
    def review(self):
        return self._review

    @property
    def closed(self):
        return self._closed

    def cancel(self):
        self._cancelled = True
        self._closed = True

    def _check(self, review):
        if self._cancelled:
            raise Blocked("cancelled")
        if self._current() != review:
            raise Blocked("changed")

    async def approve(self, review, *, consent=False, model=device, read=query):
        if self._closed:
            raise Blocked("closed")
        self._closed = True
        if consent is not True or review is not self.review:
            raise Blocked("consent")
        self._check(review)
        if review.route == "local":
            try:
                choice = await asyncio.wait_for(model(review.prompt), 60)
            except TimeoutError:
                raise Blocked("timeout") from None
            except Exception:
                raise Blocked("unavailable") from None
            if choice != list(review.terms):
                raise Blocked("mismatch")

        async def guarded_read(**args):
            self._check(review)
            return await read(**args)

        report = await execute(self._steps, read=guarded_read)
        self._check(review)
        return report


def main():
    logging.disable(logging.CRITICAL)
    parser = SafeParser(description="한 줄 질문을 입력한 뒤 실행 범위를 확인하세요.")
    parser.add_argument("--route", choices=ROUTES, default="direct")
    parser.add_argument("--context", action="store_true", help="기기 모델에 공개 지침도 전달")
    args = parser.parse_args()
    if not sys.stdin.isatty():
        return "대화형 터미널에서 실행하세요."
    print("합성 질문 한 줄 · 예시 — 취업과 무료 교육을 찾아줘")
    try:
        session = Session(sys.stdin.readline(162).removesuffix("\n"), args.route,
                          include_context=args.context)
        review = session.review
        print(f"{ROUTES[review.route]} · {review.cost_won}원 · 외부 전송 없음")
        print(f"{review.combination} · Community · 합성 자료 읽기만")
        print(f"{TOOL} · " + ", ".join(review.terms))
        print("AI 입력", review.prompt or "없음")
        print("이 내용으로 한 번 실행하려면 '확인'을 입력하세요.", flush=True)
        if sys.stdin.readline(8).rstrip("\n") != "확인":
            session.cancel()
            print("취소했습니다.")
            return 0
        report = asyncio.run(session.approve(review, consent=True))
        print("\n".join(describe(report)))
        return int(report["state"] in {"partial_failure", "failed", "clarify"})
    except Blocked as exc:
        reason = {
            "clarify": "취업, 무료 교육 등 지원하는 주제로 다시 질문하세요.",
            "route": "공개 지침은 기기 AI 경로에서만 선택할 수 있습니다.",
            "unavailable": "기기 AI를 사용할 수 없습니다.",
            "mismatch": "기기 AI가 조회 대상이나 순서를 바꿨습니다.",
            "timeout": "기기 AI가 제한 시간 안에 응답하지 않았습니다.",
        }.get(str(exc), "승인 범위나 실행 조건을 다시 확인하세요.")
        print("실행 중단 ·", reason, "다른 경로로 전환하지 않았습니다.")
        return 1


if __name__ == "__main__":
    sys.exit(main())

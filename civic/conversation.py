"""Bounded, in-memory follow-ups for the local synthetic course list."""
import asyncio
from copy import deepcopy
import logging
import re
import sys

from .agent import describe
from .connector import Blocked, ROUTES, Session

REFERENCE = re.compile(r"(첫번째|두번째|1번|2번|그)강좌(?:는|를)?(?:지금)?(?:신청할수있어|알려줘)?[?.!]*")


class Conversation:
    def __init__(self):
        self._pending = None
        self.clear()

    def cancel(self):
        if self._pending:
            self._pending.cancel()
            self._pending = None

    def clear(self):
        self.cancel()
        self._origin = self._detail = None

    @property
    def latest(self):
        return deepcopy(self._detail or self._origin)

    def _group(self):
        if not self._origin:
            raise Blocked("clarify")
        groups = [step for step in self._origin["steps"]
                  if step["arguments"].get("search") in ("교육", "무료 교육")
                  and step["status"] == "choose"]
        if len(groups) != 1:
            raise Blocked("clarify")
        return groups[0]

    def _resolve(self, reference):
        group = self._group()
        if reference == "그":
            if not self._detail:
                raise Blocked("clarify")
            target = self._detail["steps"][0]["arguments"]["policy_id"]
        else:
            index = 0 if reference in ("첫번째", "1번") else 1
            candidates = group["evidence"]["candidates"]
            if index >= len(candidates):
                raise Blocked("clarify")
            target = candidates[index]["policy_id"]
        return group, target

    def begin(self, question, route="direct"):
        self.cancel()
        if not isinstance(question, str) or len(question) > 160:
            raise Blocked("clarify")
        match = REFERENCE.fullmatch(re.sub(r"[ \t]", "", question))
        if match:
            group, target = self._resolve(match[1])
            session = Session(None, route, target=target)
            if group["combination"]["revision"] != session.review.revision:
                raise Blocked("changed")
        else:
            session = Session(question, route)
        self._pending = session
        return session.review

    async def approve(self, review, *, consent=False, **adapters):
        session = self._pending
        if session is None or session.closed or session.review is not review:
            raise Blocked("closed")
        try:
            report = await session.approve(review, consent=consent, **adapters)
            if report["state"] in {"review", "choose", "empty"}:
                if review.target is None:
                    self._origin, self._detail = deepcopy(report), None
                else:
                    group = self._group()
                    data = report["steps"][0]["evidence"]
                    if (not data["items"] or any(data[k] != group["evidence"][k]
                            for k in ("source_url", "provider", "data_as_of", "connector_version"))):
                        raise Blocked("changed")
                    self._detail = deepcopy(report)
            return report
        finally:
            if self._pending is session:
                self._pending = None


def ask(prompt):
    print(prompt, end="", flush=True)
    line = sys.stdin.readline()
    if not line:
        raise EOFError
    return line.removesuffix("\n")


def main():
    logging.disable(logging.CRITICAL)
    if not sys.stdin.isatty():
        return "대화형 터미널에서 실행하세요."
    chat = Conversation()
    route = "direct"
    print("합성 자료 · 취업과 무료 교육을 찾아줘 → 두 번째 강좌는?")
    print("/direct 직접 조회 · /local 기기 AI · /last 마지막 근거 · /clear 삭제 · /quit 종료")
    try:
        while True:
            line = ask(ROUTES[route] + " > ")
            if line == "/quit":
                break
            if line in ("/direct", "/local"):
                route = line[1:]
                continue
            if line == "/clear":
                chat.clear()
                review = None
                print("대화 상태를 삭제했습니다. 터미널 출력은 남습니다.")
                continue
            if line == "/last":
                latest = chat.latest
                print("\n".join(describe(latest)) if latest else "이전 근거 없음")
                del latest
                continue
            try:
                review = chat.begin(line, route)
                del line
                print(review.combination, "· Community · 합성 읽기 · 0원 · 외부 전송 없음")
                print(ROUTES[route], review.target or ", ".join(review.terms))
                print("AI 입력", review.prompt or "없음")
                if ask("한 번 실행하려면 ‘확인’ > ") != "확인":
                    chat.cancel()
                    print("취소했습니다.")
                    continue
                report = asyncio.run(chat.approve(review, consent=True))
                print("\n".join(describe(report)))
                if report["state"] in {"partial_failure", "failed"}:
                    print("실패한 조회는 저장하지 않았습니다. /last로 이전 근거를 확인하세요.")
                del report
            except Blocked as exc:
                if str(exc) == "clarify":
                    print("무료 교육을 먼저 조회하고 강좌 번호를 알려주세요.")
                else:
                    print("실행 중단 ·", exc, "· 자동 전환 없음")
    except (EOFError, KeyboardInterrupt):
        pass
    finally:
        chat.clear()


if __name__ == "__main__":
    sys.exit(main())

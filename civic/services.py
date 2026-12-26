"""Offline service directory. No credentials, URLs to execute or provider calls."""
import argparse
from dataclasses import asdict, dataclass
import json

COSTS = ("무료", "구독", "유료", "미확인")


@dataclass(frozen=True)
class Service:
    key: str
    name: str
    route: str
    cost: str
    condition: str
    source: str


SERVICES = (
    Service("solar-chat", "Solar Chat", "외부 이동", "미확인", "웹 이용권의 외부 사용 미확인",
            "https://solar-chat.upstage.ai/chat"),
    Service("naver", "네이버 AI탭", "외부 이동", "미확인", "네이버 검색 안에서 사용",
            "https://www.navercorp.com/media/pressReleasesDetail?seq=10034429"),
    Service("kakao", "톡톡박사", "외부 이동", "미확인", "카카오톡 내 상품별 조건 확인",
            "https://www.kakaocorp.com/page/detail/12228"),
    Service("pro", "ChatGPT Pro", "개인 시험", "구독", "포함량·지출 설정 및 권한 확인 필요",
            "https://openai.com/chatgpt/pricing/"),
    Service("market", "마켓플레이스 MCP", "도구", "무료", "목록 조회용 키 필요 · AI 대화 제외",
            "https://www.be-myagent.ai/mcp/marketplace-mcp"),
    Service("benefits", "정부 혜택 지원금 찾기", "Agent API", "무료", "기본 메시지 기준 · Trial 최대 5건 · 전용 권한 필요",
            "https://www.be-myagent.ai/agents/af-agent-c80c2978"),
    Service("solar-api", "Solar API", "개발자 API", "유료", "별도 키와 사용료",
            "https://www.upstage.ai/pricing/api"),
    Service("clova", "CLOVA Studio", "개발자 API", "유료", "별도 키와 사용료",
            "https://guide.ncloud-docs.com/docs/clovastudio-spec"),
)


def candidates(cost=None, route=None):
    return [dict(asdict(s), checked="2026-12-26", executable=False)
            for s in SERVICES if (cost is None or cost == s.cost)
            and (route is None or route == s.route)]


def main():
    parser = argparse.ArgumentParser(description="공식 표기 기준 후보 조회 · 모든 실행 보류")
    parser.add_argument("--cost", choices=COSTS)
    parser.add_argument("--route", choices=sorted({s.route for s in SERVICES}))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    rows = candidates(args.cost, args.route)
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return
    print("2026-12-26 상품 표시 기준 · 실행 보류 · 외부 전송 없음")
    for row in rows:
        print("{cost} | {name} · {route} | {condition}\\n  {source}".format(**row))
    if not rows:
        print("조건에 맞는 후보 없음")


if __name__ == "__main__":
    main()

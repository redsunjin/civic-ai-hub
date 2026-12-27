"""Render reviewed metadata only. No plug-in imports or executable entries."""
from hashlib import sha256
from html import escape
import json
from urllib.parse import quote

BUSAN = "busan-youth-synthetic"
SEOUL = "check_seoul_course"
REPO = "https://github.com/redsunjin/civic-ai-hub"
COMMITS = {43: "6fd5fae073dbf9f27d55a0b8b6e9c4f41abd89e6",
           51: "e33b5398f041af7291be01c9f0f85c56705cc33c"}
FILES = {
    BUSAN: "community/mcp/busan-youth-synthetic.json",
    SEOUL: "civic/seoul_course.py",
    "youth-learning": "community/context/youth-learning.json",
    "compare-courses": "community/skill/compare-courses.json",
}
BUSAN_FILES = {"catalog.json", "civic/server.py", "civic/contract.py", "civic/run.py",
               "fixtures/busan.json", "schemas/input.json", "schemas/output.json"}
FORM = REPO + "/issues/new?template=context-review.yml"
# Titles and summaries are curated independently of untrusted proposal bodies.
CARDS = {
    BUSAN: ("MCP", "부산 청년지원 예시 도구", "합성 자료", "합성 파일 읽기 · 외부 접속 없음",
            "무료 교육과 일자리 상담을 연습합니다.", "부산시 부산광역시 청년지원 프로그램 무료 교육 창업 신청 기간 대상 일자리 상담 stdio", 43),
    SEOUL: ("MCP", "서울역사박물관 무료 특강", "실제 공고", "공고 1건 읽기 · 실행 시 서울시 접속",
            "접수 기간과 예약마감 표시를 대조한 실험입니다.", "서울시 교육 정원용 예약 stdio", 51),
    "youth-learning": ("맥락", "청년 교육 안내 원칙", "합성 자료", "지침만 제공 · 외부 접속 없음",
                       "수강료와 재료비를 구분하고 원문 누락을 알립니다.", "부산 무료 교육 context", 43),
    "compare-courses": ("스킬", "두 강좌 비교", "합성 자료", "결과 비교만 · 외부 접속 없음",
                        "강좌별 비용과 접수 상태를 나란히 확인합니다.", "부산 무료 교육 skill", 43),
}


def state(root, key, pin):
    if pin["withdrawn"] is not False:
        return "철회"
    expected = {FILES[key]} | (BUSAN_FILES if key == BUSAN else set())
    if set(pin["files"]) != expected:
        return "재검토 필요"
    if key == SEOUL and pin["version"] != "0.1.0":
        return "버전 불일치"
    changed = False
    for path, digest in pin["files"].items():
        file = root / path
        if file.is_symlink() or root.resolve() not in file.resolve().parents or not file.is_file():
            return "재검토 필요"
        raw = file.read_bytes()
        if path.startswith("community/") or path == "catalog.json":
            item = json.loads(raw)
            if item["withdrawn"] is not False:
                return "철회"
            if item["id"] != key or item["version"] != pin["version"]:
                return "버전 불일치"
        changed |= sha256(raw).hexdigest() != digest
    return "재검토 필요" if changed else "운영 미승인"


def cards(root):
    pins = json.loads((root / "preview/catalog-pins.json").read_text())
    result = []
    for key, (kind, name, scope, access, purpose, keywords, pr) in CARDS.items():
        pin = pins[key]
        status = state(root, key, pin)
        version = escape(pin["version"])
        path = FILES[key]
        source = f'{REPO}/blob/{COMMITS[pr]}/{quote(path)}'
        evidence = (f'{REPO}/blob/{COMMITS[pr]}/docs/seoul-course.md' if key == SEOUL else source)
        form = FORM + "&amp;revision=" + quote(key + " " + pin["version"])
        review = "개별 실험" if key == SEOUL else "Community"
        info = access if status == "운영 미승인" else "권한 재확인 필요"
        wiki = ('<button id="openWiki" class="btn">시민 위키와 검토 체험</button>'
                if key == BUSAN else "")
        result.append(f"""
<article class="toolCard" data-search="{key} {keywords} 강좌 {name} {kind} {scope} {version} {review} {status} {info} 무료" data-state="{status}">
<small>{kind} · {scope} · {version} · 무료</small>
<h3>{name}</h3>
<div>{info}</div>
<details name="toolEvidence"><summary>{review} · {status} <span>근거 보기</span></summary>
<p>{purpose}</p>
<small>{key} · 기관 인증 없음</small>
<a href="{evidence}" target="_blank" rel="noreferrer">검토 자료 ↗</a>
<a href="{REPO}/pull/{pr}" target="_blank" rel="noreferrer">검토 PR #{pr} ↗</a>
<a href="{REPO}/commits/main/{quote(path)}" target="_blank" rel="noreferrer">변경 이력 ↗</a>
<a href="{form}" target="_blank" rel="noreferrer">추천·수정·철회 요청 ↗</a>
{wiki}</details></article>""")
    return "".join(result)

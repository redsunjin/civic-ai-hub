"""Assemble a static preview from the synthetic demo and reviewed public text."""
from hashlib import sha256
from html import escape
from pathlib import Path
import json
import re
import subprocess
import sys

if __package__:
    from .catalog_cards import cards
else:
    from catalog_cards import cards

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REPO = "https://github.com/redsunjin/civic-ai-hub"
DOCUMENT = "docs/connector-review.md"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, encoding="utf-8").strip()


def replace_once(page, key, value):
    if page.count(key) != 1:
        raise ValueError(f"Expected one preview marker: {key}")
    return page.replace(key, value)


def prose(value):
    # Only plain text crosses from Markdown into the app, never tags or URLs.
    return escape(re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", value).replace("**", ""))


def article(document):
    section = document.split("## 무엇을 읽고 누가 검토했나요?", 1)[1].split("\n## ", 1)[0]
    rows = {}
    for line in section.splitlines():
        if line.startswith("| "):
            key, value = line.strip("|").split("|")
            rows[key.strip()] = prose(value.strip())
    keys = ("자료", "권한", "검토 상태", "추천", "변경")
    return "".join(f"<div><dt>{key}</dt><dd>{rows[key]}</dd></div>" for key in keys)


def timeline(log):
    events = []
    for entry in log.splitlines():
        sha, date, subject = entry.split("\t", 2)
        if not re.fullmatch("[a-f0-9]{40}", sha) or not re.fullmatch(r"\d{4}-\d\d-\d\d", date):
            raise ValueError("Invalid revision")
        change = re.search(r" \(#(\d+)\)$", subject)
        links = f'<a href="{REPO}/commit/{sha}" target="_blank" rel="noreferrer">변경 비교 ↗</a>'
        if change:
            number = change[1]
            subject = subject[:change.start()]
            links += f'<a href="{REPO}/pull/{number}" target="_blank" rel="noreferrer">PR #{number} ↗</a>'
        events.append(f'<li><small>{date} · {sha[:7]}</small><b>{escape(subject)}</b>'
                      f'<div class="paths">{links}</div></li>')
    if not events:
        raise ValueError("Missing document history")
    return '<ol class="commits">' + "".join(events) + "</ol>"


def render(with_ai=False):
    if git("rev-parse", "--is-shallow-repository") != "false":
        raise ValueError("Full Git history required")
    log = git("log", "--first-parent", "-8", "--format=%H%x09%cs%x09%s", "--", DOCUMENT)
    revision = log[:7]
    page = (ROOT / "demo/civic-ai.html").read_text(encoding="utf-8")
    page = replace_once(page, "script-src 'unsafe-inline';",
                        "script-src 'unsafe-inline'; manifest-src 'self'; img-src 'self'; "
                        "worker-src 'self'; connect-src 'self';")
    page = replace_once(page, "</head>", """
<meta name="theme-color" content="#145e52">
<meta name="referrer" content="no-referrer">
<link rel="manifest" href="./app.webmanifest">
<link rel="apple-touch-icon" href="./icon-192.png">
<link rel="icon" href="./icon-192.png">
<style>""" + (HERE / "mobile.css").read_text() + "</style></head>")
    page = replace_once(page, "<main>", """<main>
<p id="connection" role="status" data-saved="no" hidden></p>""")
    page = replace_once(page, '<footer class="bar">', """
<nav class="quick" aria-label="시민 참여">
<button id="wikiShortcut" aria-haspopup="dialog">시민 위키 · 변경 이력 <span aria-hidden="true">→</span></button>
<details><summary>홈 화면에 추가</summary>
<p>iPhone과 iPad는 Safari 공유 메뉴에서, Android는 Chrome 메뉴에서 ‘홈 화면에 추가’를 선택하세요.</p>
<small id="cacheState">처음에는 인터넷 연결이 필요합니다.</small></details></nav>
<footer class="bar">
<a href="./about/">프로젝트 소개</a>
<a href="./support/">지원</a>
<a href="./privacy/">개인정보처리방침</a>""")
    old = page[page.index('<details id="history">'):page.index('<div class="actions">', page.index('<details id="history">'))]
    wiki = (HERE / "wiki.inc").read_text()
    wiki = replace_once(wiki, "{{revision}}", revision)
    wiki = replace_once(wiki, "{{article}}", article(git("show", f"HEAD:{DOCUMENT}")))
    wiki = replace_once(wiki, "{{history}}", timeline(log))
    start = '<section id="wiki" hidden>'
    page = replace_once(page, start, start + "<div>")
    page = replace_once(page, old, "</div><div>" + wiki + "</div>")
    start = page.index('<div id="match">')
    end = page.index('</section>', start)
    page = page[:start] + """
<div id="toolResults">""" + cards(ROOT) + """</div>
<p id="none" hidden>일치하는 항목이 없습니다. ‘교육’으로 찾아보세요.</p>
<small>조회 전용 · 설치와 실행은 지원하지 않습니다.</small>
<a href="https://github.com/redsunjin/civic-ai-hub/issues/new?template=context-review.yml"
 target="_blank" rel="noreferrer">새 맥락·도구·스킬 제안 ↗</a>
""" + page[end:]
    page = replace_once(page, '어떤 도구가 필요한가요?', '맥락·MCP·스킬 찾기')
    page = replace_once(page, 'placeholder="부산, 청년, 무료 교육"', 'placeholder="교육, 서울, 부산, 스킬"')
    page = replace_once(page, '<div id="check" hidden>', (HERE / "follow.inc").read_text()
                        + '<div id="check" hidden>')
    page = replace_once(page, '</body>', '<script>\n' + (HERE / "follow.js").read_text()
                        + '\n</script></body>')
    page = replace_once(page, '<div id="thread"', (HERE / "pair.inc").read_text() + '<div id="thread"')
    pair = (HERE / "pair.js").read_text() + "\n" + (HERE / "pair-panel.js").read_text()
    page = replace_once(page, '</body>', '<script>\n' + pair + '\n</script></body>')
    if with_ai:
        intro = '<div class="bar intro">'
        page = replace_once(page, intro, (HERE / "ai/panel.inc").read_text() + intro)
        page = replace_once(page, "</body>", "<script>\n" + (HERE / "ai/panel.js").read_text() + "\n</script></body>")
    return replace_once(page, "</body>", "<script>\n" + (HERE / "mobile.js").read_text() + "\n</script></body>")


def about_files():
    """Publish the approved four scenes and a read-only roadmap snapshot."""
    design = ROOT / "docs/design/civic-four-scenes"
    html = (design / "web/index.html").read_text()
    styles = html.split("<style>", 1)[1].split("</style>", 1)[0].replace("../art/", "art/")
    body = html.split('<body id="top">', 1)[1].split("<script>", 1)[0]
    body = body.replace("../ci/", "ci/").replace("../film/", "film/")
    body = replace_once(body, "시민의 AI · 비공개 화면 초안", "시민의 AI · 독립 프로젝트")
    body = replace_once(body, "</footer>", """<nav class="wrap" aria-label="관련 자료">
<a href="../">웹 체험판</a><a href="../support/">지원</a>
<a href="../privacy/">개인정보처리방침</a></nav></footer>""")
    template = (HERE / "pages/about.html").read_text()
    public = replace_once(template, "{{body}}", body)
    files = {"about/index.html": public.encode(), "about/about.css": styles.encode(),
             "about/about.js": (HERE / "pages/about.js").read_bytes()}
    for asset in ("art/story-web.jpg", "ci/wordmark-light.svg", "ci/wordmark-small-light.svg",
                  "film/civic-ai.mp4", "film/civic-ai.webm"):
        files["about/" + asset] = (design / asset).read_bytes()
    dashboard = (ROOT / "docs/roadmap/index.html").read_text()
    raw = dashboard.split('<script id="data" type="application/json">', 1)[1].split("</script>", 1)[0]
    data = json.loads(raw)
    snapshot = {key: data[key] for key in ("date", "plan")}
    snapshot["prs"] = [{key: pr.get(key) for key in ("number", "state", "isDraft", "title")}
                       for pr in data["prs"]]
    files["about/roadmap.json"] = json.dumps(snapshot, ensure_ascii=False).encode()
    return files


def build(output, with_ai=False):
    page = render(with_ai)
    files = {name: (HERE / name).read_bytes()
             for name in ("icon-192.png", "icon-512.png", "app.webmanifest")}
    files["index.html"] = page.encode()
    worker = (HERE / "worker.js").read_bytes()
    version = sha256(worker + b"".join(files.values())).hexdigest()[:16]
    files["worker.js"] = worker.replace(b"{{version}}", version.encode())
    pages = HERE / "pages"
    files["wordmark.svg"] = (ROOT / "docs/design/ci-2.0/static/wordmark-light.svg").read_bytes()
    files["project.css"] = (pages / "project.css").read_bytes()
    template = (pages / "base.html").read_text()
    files.update(about_files())
    for slug, title in (("support", "지원"), ("privacy", "개인정보처리방침")):
        html = replace_once(template, "{{title}}", title)
        html = replace_once(html, "{{content}}", (pages / f"{slug}.html").read_text())
        files[f"{slug}/index.html"] = html.encode()
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError("Choose an empty output directory")
    for name, content in files.items():
        (output / name).parent.mkdir(parents=True, exist_ok=True)
        (output / name).write_bytes(content)


if __name__ == "__main__":
    build(Path(sys.argv[1]), with_ai="--ai" in sys.argv[2:])

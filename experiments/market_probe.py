"""Public listing check and offline marketplace rehearsal. No credentials."""
import asyncio
from html.parser import HTMLParser
import json
import sys

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.exceptions import MCPError

PRODUCT = "marketplace-mcp"
PAGE = "https://www.be-myagent.ai/mcp/" + PRODUCT
MOCK_URL = "https://mock.invalid/mcp"
READ = "get_mcp_server"
NAMES = frozenset({"search_agents", "get_agent", "compare_agents", "search_mcp_servers",
                   READ, "list_mcp_server_tools"})
# A local contract, not a claim about the authenticated server's schema.
INPUT = {"type": "object", "properties": {"slug": {"type": "string"}},
         "required": ["slug"], "additionalProperties": False}


class Stop(ValueError):
    """Only fixed, public messages reach the caller."""


class Table(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.cells = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            if self.cells is not None:
                raise Stop("공개 도구 목록 확인 불가")
            self.cells = []
        if tag == "td":
            if self.cells is None or self.cell is not None:
                raise Stop("공개 도구 목록 확인 불가")
            self.cell = ""

    def handle_data(self, data):
        if self.cell is not None:
            self.cell += data

    def handle_endtag(self, tag):
        if tag == "td" and self.cell is not None:
            self.cells.append(self.cell.strip())
            self.cell = None
        if tag == "tr":
            if self.cells is None or self.cell is not None:
                raise Stop("공개 도구 목록 확인 불가")
            if any(self.cells):
                self.rows.append(self.cells)
            self.cells = None


def check_page(html):
    table = Table()
    if not isinstance(html, str):
        raise Stop("공개 도구 목록 확인 불가")
    table.feed(html)
    table.close()
    if table.cells is not None or not table.rows or any(len(row) != 5 for row in table.rows):
        raise Stop("공개 도구 목록 확인 불가")
    names = frozenset(row[0] for row in table.rows)
    if (names != NAMES or len(table.rows) != len(names)
            or any(row[0] != row[1] for row in table.rows)):
        raise Stop("공개 도구 목록 변경")
    for _, _, permission, _, price in table.rows:
        if price != "무료":
            raise Stop("요금 변경" if price in {"유료", "기존 구독"} else "무료 여부 확인 불가")
        if permission != "읽기":
            raise Stop("공개 권한 변경" if permission in {"쓰기", "읽기/쓰기"} else "공개 권한 확인 불가")
    return names


def endpoint(url):
    if url != MOCK_URL:
        raise Stop("모의 주소만 허용")
    return url


def check_contract(result, expected):
    """Inspect wire values before the SDK can coerce strings or numbers to booleans."""
    if (not isinstance(result, dict) or result.get("nextCursor") is not None
            or result.get("resultType", "complete") != "complete"
            or not isinstance(result.get("tools"), list)):
        raise Stop("MCP 도구 목록 확인 불가")
    tools = result["tools"]
    if any(not isinstance(t, dict) or not isinstance(t.get("name"), str) for t in tools):
        raise Stop("MCP 도구 목록 확인 불가")
    if len(tools) != len(expected) or {t["name"] for t in tools} != expected:
        raise Stop("MCP 도구 목록 변경")
    for tool in tools:
        hints = tool.get("annotations")
        if (not isinstance(hints, dict) or type(hints.get("readOnlyHint")) is not bool
                or type(hints.get("destructiveHint")) is not bool):
            raise Stop("MCP 읽기 권한 확인 불가")
        if not hints["readOnlyHint"] or hints["destructiveHint"]:
            raise Stop("MCP 읽기 권한 변경")
    selected = next(t for t in tools if t["name"] == READ)
    schema = selected.get("inputSchema")
    if not isinstance(schema, dict) or not schema:
        raise Stop("선택 도구 스키마 확인 불가")
    if (schema != INPUT or schema.get("additionalProperties") is not False
            or "outputSchema" in selected):
        raise Stop("선택 도구 스키마 변경")


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate JSON field")
    return fields


def confirm(result):
    if result.is_error:
        raise Stop("모의 상품 조회 실패")
    data = result.structured_content
    if result.content:
        if len(result.content) != 1 or result.content[0].type != "text":
            raise Stop("상품 확인 불가")
        try:
            text = json.loads(result.content[0].text, object_pairs_hook=unique_fields)
        except ValueError:
            raise Stop("상품 확인 불가") from None
        if data is not None and data != text:
            raise Stop("상품 응답 불일치")
        data = text
    if not isinstance(data, dict) or not isinstance(data.get("slug"), str):
        raise Stop("상품 확인 불가")
    if data["slug"] != PRODUCT:
        raise Stop("다른 상품 응답")
    return PRODUCT


def mock_reply(request):
    """Small stateless synthetic server for the offline command."""
    body = json.loads(request.content)
    method = body["method"]
    if method == "notifications/initialized":
        return httpx2.Response(202)
    if method == "initialize":
        result = {"protocolVersion": body["params"]["protocolVersion"], "capabilities": {"tools": {}},
                  "serverInfo": {"name": "synthetic", "version": "1"}}
    elif method == "tools/list":
        result = {"tools": [
            {"name": name, "inputSchema": INPUT if name == READ else {"type": "object"},
             "annotations": {"readOnlyHint": True, "destructiveHint": False}}
            for name in sorted(NAMES)]}
    elif (method == "tools/call" and body["params"]["name"] == READ
          and body["params"]["arguments"] == {"slug": PRODUCT}):
        result = {"content": [], "structuredContent": {"slug": PRODUCT}}
    else:
        raise Stop("허용되지 않은 모의 요청")
    return httpx2.Response(200, json={"jsonrpc": "2.0", "id": body["id"], "result": result})


def stop_reason(exc):
    # MCP task groups may wrap the same failure in several layers.
    if isinstance(exc, Stop):
        return exc
    if isinstance(exc, ExceptionGroup):
        for error in exc.exceptions:
            if reason := stop_reason(error):
                return reason


async def probe(html, *, reply=mock_reply, url=MOCK_URL):
    """Always check this listing before opening a mock-only MCP session."""
    endpoint(url)
    names = check_page(html)

    def handle(request):
        endpoint(str(request.url))
        response = reply(request)
        # Even a same-origin 307 must not replay a POST.
        if not response.is_success:
            raise Stop("모의 전송 중단 · HTTP " + str(response.status_code))
        method = json.loads(request.content)["method"]
        if method in {"tools/list", "tools/call"}:
            body = response.json(object_pairs_hook=unique_fields)
            result = body.get("result") if isinstance(body, dict) else None
            if method == "tools/list":
                check_contract(result, names)
            elif (not isinstance(result, dict) or result.get("isError", False) is not False
                  or result.get("resultType", "complete") != "complete"):
                raise Stop("모의 상품 조회 실패")
        return response

    failure = "모의 MCP 초기화 실패"
    try:
        async with (asyncio.timeout(20),
                    httpx2.AsyncClient(transport=httpx2.MockTransport(handle), trust_env=False) as client,
                    streamable_http_client(url, http_client=client, terminate_on_close=False) as streams,
                    ClientSession(*streams) as session):
            await session.initialize()
            failure = "MCP 도구 목록 확인 불가"
            tools = await session.list_tools()
            if tools.next_cursor is not None or {t.name for t in tools.tools} != names:
                raise Stop("MCP 도구 목록 확인 불가")
            failure = "모의 상품 조회 실패"
            result = await session.call_tool(READ, {"slug": PRODUCT})
    except (ExceptionGroup, MCPError, TimeoutError, httpx2.HTTPError, ValueError) as exc:
        raise stop_reason(exc) or Stop(failure) from None
    return confirm(result)


async def listing():
    async with httpx2.AsyncClient(trust_env=False, timeout=12, follow_redirects=False) as client:
        page = await client.get(PAGE)
        page.raise_for_status()
        check_page(page.text)
        return "공개 목록에서 무료 읽기 6종 확인 · 실제 MCP 미호출"


def mock_page():
    return "".join(f"<tr><td>{name}</td><td>{name}</td><td>읽기</td><td>설명</td><td>무료</td></tr>"
                   for name in sorted(NAMES))


async def run(args):
    if args == ["--listing"]:
        return await listing()
    if args != ["--mock"]:
        raise SystemExit("--mock 또는 --listing 중 하나를 선택하세요.")
    product = await probe(mock_page())
    return f"합성 표와 모의 MCP 일치 · {product} 모의 조회 1건 · 실제 인증·호출 없음"


if __name__ == "__main__":
    try:
        print(asyncio.run(run(sys.argv[1:])))
    except Stop as error:
        raise SystemExit(f"검사 중단 · {error} · 실제 MCP 미호출") from None
    except httpx2.HTTPError:
        raise SystemExit("검사 중단 · 공개 목록 확인 불가 · 실제 MCP 미호출") from None

"""One public course. Explicit HTTPS check, no model, no registration."""
import asyncio
from datetime import datetime, timezone
from html.parser import HTMLParser
from http.client import HTTPException
from urllib.error import URLError
import json
import logging
import sys
from urllib.request import build_opener, HTTPRedirectHandler

from mcp import Client
from mcp.client.stdio import StdioServerParameters
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server
import mcp_types as types

ID = "S261217141334982364"
URL = "https://yeyak.seoul.go.kr/web/reservation/selectReservView.do?rsv_svc_id=" + ID
SOURCE = "https://data.seoul.go.kr/dataList/OA-2268/S/1/datasetView.do"
TERMS = "https://data.seoul.go.kr/etc/accessTerms.do"
TOOL = "check_seoul_course"
INPUT = {"type": "object", "properties": {}, "additionalProperties": False}
LIMIT = 512_000
TITLE = "기증유물특별전《사대부본색 정원용》전시 연계 특강"
START, END = "2026.12.21 10:00", "2027.01.04 17:00"
DAY = "2027.01.09"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch():
    with build_opener(NoRedirect()).open(URL, timeout=6) as response:
        if (response.status != 200 or response.url != URL
                or response.headers.get_content_type() != "text/html"):
            raise ValueError
        raw = response.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError
        return raw.decode("utf-8")


class Notice(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.headings = []
        self.fields = []
        self.buttons = []
        self.booking_end = []
        self.tag = None
        self.ignore = False
        self.actions_depth = 0
        self.action_groups = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ("script", "style"):
            self.ignore = True
        if tag == "input" and attrs.get("id") == "rsv_svc_id":
            self.ids.append(attrs.get("value"))
        if tag == "div":
            if self.actions_depth:
                self.actions_depth += 1
            elif "select-reserv-view__actions" in (attrs.get("class") or "").split():
                self.actions_depth = 1
                self.action_groups += 1
        if self.actions_depth and tag == "input" and attrs.get("id") == "booking_end":
            self.booking_end.append(attrs.get("value"))
        if tag in ("h3", "li") or (tag == "button" and self.actions_depth):
            self.disabled = "disabled" in attrs
            self.tag = tag
            self.parts = []

    def handle_data(self, text):
        if self.tag and not self.ignore:
            self.parts.append(text)

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.ignore = False
        if tag == "div" and self.actions_depth:
            self.actions_depth -= 1
        if tag == self.tag:
            value = " ".join(" ".join(self.parts).split())
            if tag == "button":
                self.buttons.append((value, self.disabled))
            else:
                (self.headings if tag == "h3" else self.fields).append(value)
            self.tag = None


def matches(html):
    page = Notice()
    page.feed(html)
    page.close()
    required = {
        "이용 대상": "성인(특강에 관심 있는 성인 누구나)",
        "장소": "서울역사박물관",
        "이용기간": f"{DAY} {DAY}",
        "접수기간": f"{START} {END}",
        "이용요금": "무료",
    }
    # Only these unrelated controls were present alongside the closed booking.
    booking = [b for b in page.buttons if b[0] not in {"공지사항", "문자알림", "목록"}]
    return (page.ids == [ID] and page.headings.count(TITLE) == 1
            and page.action_groups == 1 and page.actions_depth == 0
            and page.booking_end == ["Y"] and booking == [("예약마감", True)]
            and all([v for v in page.fields if v.startswith(label + " ")]
                    == [label + " " + value] for label, value in required.items()))


async def check():
    try:
        html = await asyncio.wait_for(asyncio.to_thread(fetch), timeout=10)
        if not matches(html):
            return {"status": "review_required"}
    except TimeoutError:
        return {"status": "timeout"}
    except URLError as exc:
        return {"status": "timeout" if isinstance(exc.reason, TimeoutError) else "source_error"}
    except (OSError, ValueError, HTTPException):
        return {"status": "source_error"}
    return {
        "status": "matched", "is_synthetic": False, "provider": "서울특별시",
        "source_url": SOURCE, "official_original_url": URL, "service_id": ID,
        "attribution": "서울특별시 공공데이터 · 서울시 교육 공공서비스예약 정보 (OA-2268)",
        "terms_url": TERMS, "notice_reuse_permission": None,
        "dataset_updated_on_at_review": "2026-12-29", "record_updated_at": None,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "topic": "서울역사박물관 정원용 특별전 연계 특강", "audience": "성인",
        "fee_won": 0, "additional_costs_won": None, "course_day": DAY, "timezone": "Asia/Seoul",
        "registration_start": START, "registration_end": END,
        "reported_status": "예약마감", "requires_human_review": True,
    }


async def list_tools(context, params):
    return types.ListToolsResult(tools=[types.Tool(
        name=TOOL, input_schema=INPUT,
        description="서울시 특강 한 건의 공개 공고를 HTTPS로 대조합니다. 신청 및 자격 판단 금지.",
        annotations=types.ToolAnnotations(read_only_hint=True, destructive_hint=False,
                                          idempotent_hint=True, open_world_hint=True))])


async def call_tool(context, params):
    if params.name != TOOL or params.arguments not in (None, {}):
        data = {"status": "invalid_input"}
    else:
        data = await check()
    return types.CallToolResult(
        is_error=data["status"] != "matched", structured_content=data,
        content=[types.TextContent(type="text", text=json.dumps(data, ensure_ascii=False))])


async def serve():
    server = Server("civic-seoul-course", version="0.2.0",
                    on_list_tools=list_tools, on_call_tool=call_tool)
    async with stdio_server() as streams:
        await server.run(*streams, server.create_initialization_options())


async def run():
    transport = StdioServerParameters(command=sys.executable,
                                      args=["-B", "-m", "civic.seoul_course", "--stdio"])
    async with Client(transport, cache=None, read_timeout_seconds=14) as client:
        tools = (await client.list_tools()).tools
        if len(tools) != 1 or tools[0].name != TOOL or tools[0].input_schema != INPUT:
            return 1
        reply = await client.call_tool(TOOL, {})
        print(json.dumps(reply.structured_content, ensure_ascii=False, indent=2))
        return int(reply.is_error)


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    if sys.argv[1:] == ["--stdio"]:
        asyncio.run(serve())
    elif sys.argv[1:] == ["--check"]:
        sys.exit(asyncio.run(run()))
    else:
        sys.exit("서울시 개별 공고에 한 번 접속해 확인하려면 --check 를 지정하세요.")

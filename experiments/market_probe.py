"""Standalone opt-in market check. No AI, installation or shared credentials."""
import asyncio
import json
import sys
from html.parser import HTMLParser

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

PRODUCT = "marketplace-mcp"
PAGE = "https://www.be-myagent.ai/mcp/" + PRODUCT
READ = "get_mcp_server"
NAMES = {"search_agents", "get_agent", "compare_agents", "search_mcp_servers",
         READ, "list_mcp_server_tools"}


class Table(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.cells = []
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.cells = []
        if tag == "td":
            self.cell = ""

    def handle_data(self, data):
        if self.cell is not None:
            self.cell += data

    def handle_endtag(self, tag):
        if tag == "td" and self.cell is not None:
            self.cells.append(self.cell.strip())
            self.cell = None
        if tag == "tr" and any(self.cells):
            self.rows.append(self.cells)


def check_page(html):
    table = Table()
    table.feed(html)
    if (len(table.rows) != len(NAMES) or {r[0] for r in table.rows} != NAMES
            or any(len(r) != 5 or r[0] != r[1] or r[2] != "읽기" or r[4] != "무료"
                   for r in table.rows)):
        raise ValueError("listing changed")


def endpoint(url):
    if url != "https://mock.invalid/mcp":
        raise ValueError("synthetic endpoint only")
    return url


async def probe(client, url):
    async with asyncio.timeout(20), streamable_http_client(
            endpoint(url), http_client=client, terminate_on_close=False) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            tools = await session.list_tools()
            if (tools.next_cursor or len(tools.tools) != len(NAMES) or
                    {t.name for t in tools.tools} != NAMES):
                raise ValueError("tool drift")
            tool = next(t for t in tools.tools if t.name == READ)
            schema = tool.input_schema
            if (schema.get("type") != "object" or set(schema.get("properties", {})) != {"slug"}
                    or schema.get("properties", {}).get("slug", {}).get("type") != "string"
                    or set(schema.get("required", [])) - {"slug"}
                    or (tool.annotations and (tool.annotations.read_only_hint is False
                                               or tool.annotations.destructive_hint is True))):
                raise ValueError("contract drift")
            result = await session.call_tool(READ, {"slug": PRODUCT})
            if result.is_error:
                raise ValueError("tool failed")
            data = result.structured_content
            if data is None and len(result.content) == 1 and result.content[0].type == "text":
                data = json.loads(result.content[0].text)
            if not isinstance(data, dict) or data.get("slug") != PRODUCT:
                raise ValueError("unconfirmed product")
            return PRODUCT


async def listing():
    async with httpx2.AsyncClient(trust_env=False, timeout=12, follow_redirects=False) as client:
        page = await client.get(PAGE)
        page.raise_for_status()
        check_page(page.text)
        print("공개 목록에서 무료 읽기 6종 확인 · 실제 MCP 미호출")


if __name__ == "__main__":
    if sys.argv[1:] != ["--listing"]:
        raise SystemExit("Use --listing only")
    asyncio.run(listing())

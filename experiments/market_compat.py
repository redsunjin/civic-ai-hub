"""Offline transport comparison. No listener or external tool calls."""
import asyncio
import json

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.server.lowlevel import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager

from civic import server
from civic.contract import IDS, INPUT, OUTPUT, OUTPUT_CHECK, TOOL, VERSION
from civic.run import query

TITLE = "부산 합성 청년사업 조회"


async def listing(context, params):
    listing = await server.list_tools(context, params)
    listing.tools[0].annotations.title = TITLE
    return listing


def check_tools(page):
    if len(page.tools) != 1 or page.next_cursor:
        raise ValueError("unexpected inventory")
    tool = page.tools[0]
    hints = tool.annotations
    if (tool.name != TOOL or not tool.description or tool.input_schema != INPUT
            or tool.output_schema != OUTPUT or not hints or hints.title != TITLE
            or hints.read_only_hint is not True or hints.destructive_hint is not False
            or hints.idempotent_hint is not True or hints.open_world_hint is not False):
        raise ValueError("unexpected contract")


def compare(left, right):
    for data in (left, right):
        if (not OUTPUT_CHECK.is_valid(data) or data["request_status"] != "partial"
                or [row["policy_id"] for row in data["items"]] != [IDS[1]]):
            raise ValueError("invalid evidence")
    if {**left, "retrieved_at": None} != {**right, "retrieved_at": None}:
        raise ValueError("different evidence")


async def run():
    app = Server("civic-busan-synthetic", version=VERSION,
                 on_list_tools=listing, on_call_tool=server.call_tool)
    manager = StreamableHTTPSessionManager(app, json_response=True, stateless=True)
    transport = httpx2.ASGITransport(app=manager.handle_request)
    async with (asyncio.timeout(15), manager.run(),
                httpx2.AsyncClient(transport=transport, trust_env=False) as client,
                streamable_http_client("http://127.0.0.1/mcp", http_client=client,
                                       terminate_on_close=False) as streams,
                ClientSession(*streams) as session):
        init = await session.initialize()
        check_tools(await session.list_tools())
        response = await session.call_tool(TOOL, {"policy_id": IDS[1]})
        if response.is_error:
            raise ValueError("tool failed")

    # A rejected HTTP listing must not trigger even the separate stdio read.
    baseline = await query(IDS[1])
    compare(baseline, response.structured_content)
    return {"protocol": init.protocol_version, "policy": IDS[1], "same_evidence": True}


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run())))

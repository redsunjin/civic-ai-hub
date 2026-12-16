"""One read-only MCP tool. No HTTP adapter, API key or model."""

import asyncio
import json
import logging

from jsonschema.exceptions import ValidationError
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server
import mcp_types as types

from .contract import (
    INPUT, INPUT_CHECK, OK, OUTPUT, TOOL, VERSION, catalog, matches, read_fixture, result,
)


def lookup(arguments):
    if not INPUT_CHECK.is_valid(arguments):
        return result("invalid_input")
    policy_id = arguments.get("policy_id")
    try:
        blocked, fixture = read_fixture(catalog())
        if blocked:
            return result(blocked)
        as_of = fixture["data_as_of"]
        if policy_id in fixture["expired_ids"]:
            return result("data_expired", as_of=as_of)
        records = fixture["records"]
        if len({r["policy_id"] for r in records}) != len(records):
            return result("source_error")
        if policy_id is not None:
            found = [r for r in records if r["policy_id"] == policy_id]
        else:
            found = [r for r in records if matches(r, arguments["search"])]
        if not found:
            return result("empty", as_of=as_of)
        if any(r["policy_id"] in fixture["expired_ids"] for r in found):
            return result("data_expired", as_of=as_of)
        if len(found) > 1:
            fields = ("policy_id", "title", "application_period", "application_status")
            options = [{k: r[k] for k in fields} for r in found]
            return result("choose", candidates=options, as_of=as_of)
        return result("partial", item=found[0], as_of=as_of)
    except (OSError, KeyError, TypeError, ValueError, ValidationError):
        return result("source_error")


async def list_tools(context, params):
    return types.ListToolsResult(tools=[types.Tool(
        name=TOOL,
        description="합성 사업 검색 또는 ID 조회. 여러 건이면 사용자의 선택을 기다리세요. 자격과 마감을 판정하지 마세요.",
        input_schema=INPUT,
        output_schema=OUTPUT,
        annotations=types.ToolAnnotations(
            read_only_hint=True, destructive_hint=False,
            idempotent_hint=True, open_world_hint=False,
        ),
    )])


async def call_tool(context, params):
    if params.name != TOOL:
        return types.CallToolResult(
            is_error=True, content=[types.TextContent(type="text", text="unknown_tool")]
        )
    data = lookup(params.arguments)
    return types.CallToolResult(
        is_error=data["request_status"] not in OK,
        structured_content=data,
        content=[types.TextContent(type="text", text=json.dumps(data, ensure_ascii=False))],
    )


async def serve():
    server = Server("civic-busan-synthetic", version=VERSION,
                    on_list_tools=list_tools, on_call_tool=call_tool)
    async with stdio_server() as streams:
        await server.run(*streams, server.create_initialization_options())


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    asyncio.run(serve())

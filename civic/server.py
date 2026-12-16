"""One read-only MCP tool. No HTTP adapter, API key or model."""

import asyncio
import json
import logging

from jsonschema.exceptions import ValidationError
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server
import mcp_types as types

from .contract import (
    FIXTURE, INPUT, INPUT_CHECK, OUTPUT, TOOL, VERSION, catalog, check_catalog, result,
)


def lookup(arguments):
    if not INPUT_CHECK.is_valid(arguments):
        return result("invalid_input")
    policy_id = arguments["policy_id"]
    try:
        blocked = check_catalog(catalog())
        if blocked:
            return result(blocked)
        fixture = json.loads(FIXTURE.read_bytes())
        as_of = fixture["data_as_of"]
        if policy_id in fixture["expired_ids"]:
            return result("data_expired", as_of=as_of)
        matches = [row for row in fixture["records"] if row["policy_id"] == policy_id]
        if not matches:
            return result("empty", as_of=as_of)
        if len(matches) != 1:
            return result("source_error")
        # Synthetic records never claim an official program URL.
        return result("partial", item=matches[0], as_of=as_of)
    except (OSError, KeyError, TypeError, ValueError, ValidationError):
        return result("source_error")


async def list_tools(context, params):
    return types.ListToolsResult(tools=[types.Tool(
        name=TOOL,
        description="합성 사업 한 건만 조회합니다. 결과는 예시이며 개인 자격과 실제 마감을 판정하지 않습니다.",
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
        is_error=data["request_status"] not in {"partial", "empty"},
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

"""Model-free stdio client and offline evidence card renderer."""

import argparse
import asyncio
from html import escape
import json
import logging
import sys

from mcp import Client
from mcp.client.stdio import StdioServerParameters
from mcp.shared.exceptions import MCPError
from mcp_types import CONNECTION_CLOSED, REQUEST_TIMEOUT

from .contract import (
    IDS, INPUT, INPUT_CHECK, OK, OUTPUT, OUTPUT_CHECK, ROOT, SEARCHES, SOURCE,
    TOOL, matches, result,
)


def server_parameters():
    return StdioServerParameters(
        command=sys.executable, args=["-B", "-m", "civic.server"], cwd=ROOT,
    )


def transport_status(exc):
    # The SDK's nested task groups can carry both a timeout and teardown errors.
    if isinstance(exc, ExceptionGroup):
        statuses = {transport_status(err) for err in exc.exceptions}
        for status in ("timeout", "connector_terminated"):
            if status in statuses:
                return status
    if isinstance(exc, MCPError):
        return {REQUEST_TIMEOUT: "timeout", CONNECTION_CLOSED: "connector_terminated"}.get(
            exc.code, "protocol_error"
        )
    if isinstance(exc, TimeoutError):
        return "timeout"
    if isinstance(exc, (OSError, EOFError)):
        return "connector_terminated"
    return "protocol_error"


async def query(policy_id=None, *, search=None, transport=None, timeout=10):
    arguments = {}
    if policy_id is not None:
        arguments["policy_id"] = policy_id
    if search is not None:
        arguments["search"] = search
    if not INPUT_CHECK.is_valid(arguments):
        return result("invalid_input")
    try:
        async with Client(transport or server_parameters(), cache=None,
                          read_timeout_seconds=timeout) as client:
            tools = (await client.list_tools()).tools
            if (len(tools) != 1 or tools[0].name != TOOL or
                    tools[0].input_schema != INPUT or tools[0].output_schema != OUTPUT):
                return result("protocol_error")
            reply = await client.call_tool(TOOL, arguments)
            data = reply.structured_content
            if not OUTPUT_CHECK.is_valid(data):
                return result("protocol_error")
            options = data["candidates"]
            if options and (not search or len({r["policy_id"] for r in options}) != len(options)):
                return result("protocol_error")
            for row in data["items"]:
                if (policy_id and row["policy_id"] != policy_id) or (search and not matches(row, search)):
                    return result("protocol_error")
            if reply.is_error != (data["request_status"] not in OK):
                return result("protocol_error")
            return data
    except (ExceptionGroup, MCPError, OSError, EOFError) as exc:
        return result(transport_status(exc))


STATUS = {
    "choose": "여러 건입니다. 접수가 끝난 사업도 포함될 수 있습니다.",
    "partial": "일부 정보 확인 필요", "empty": "이 합성 자료에서 조건에 맞는 결과는 0건입니다. 다른 분야나 사업명을 선택해 보세요.",
    "data_expired": "자료가 만료되어 결과를 표시할 수 없습니다. 최신 공고를 확인하세요.", "invalid_input": "검색 선택지나 합성 ID를 확인하세요",
    "source_error": "자료를 읽지 못했습니다. 검색 결과 수를 알 수 없습니다.", "withdrawn": "철회된 버전",
    "timeout": "응답 지연", "connector_terminated": "커넥터 연결 종료",
    "protocol_error": "응답 계약 불일치",
}


APPLICATION = {"reported_closed": "자료에 접수 종료로 표기", "reported_open": "모집 중으로 표기",
               "unknown": "접수 여부 확인 필요"}


def rows(data):
    yield "조회 상태", STATUS[data["request_status"]]
    for number, option in enumerate(data["candidates"], 1):
        period = option["application_period"]
        yield f"후보 {number}", (
            f'{option["title"]} · 신청 기간 {period["start_date"]} ~ {period["end_date"]}'
            f' · {APPLICATION[option["application_status"]]}'
        )
    if data["candidates"]:
        yield "후보 선택", "같은 검색 명령 뒤에 --pick과 후보 번호를 붙이세요. 예시 — --pick 1"
    for item in data["items"]:
        period = item["application_period"]
        yield "사업", item["title"]
        yield "정책 ID", item["policy_id"]
        yield "신청 기간", f'{period["start_date"]} ~ {period["end_date"]} (한국 시간)'
        yield "마감 시각", "확인 필요"
        yield "접수 상태", APPLICATION[item["application_status"]]
        fee = item["fee_won"]
        yield "수강료", "확인 필요" if fee is None else ("0원 · 재료비 등은 별도 확인" if fee == 0 else f"{fee:,}원")
        yield "대상 설명", item["target_description"] or "설명 누락 · 이 자료만으로는 신청 대상을 알 수 없습니다."
        yield "주관기관", item["operator"] or "확인 필요"
        yield "사업 원문", "가상 사업이므로 개별 공고나 신청 링크가 없습니다."
    yield "데이터 출처", "로컬 합성 샘플"
    yield "후보 제공기관", data["provider"]
    yield "참고 자료", "공공데이터 목록만 연결됩니다. 개별 공고는 제공하지 않습니다."
    yield "후보 데이터 목록", SOURCE
    yield "자료 기준 시각", data["data_as_of"] or "미확인"
    yield "조회 시각", data["retrieved_at"]
    yield "실제 원천 마지막 확인", "미실시"
    yield "커넥터", data["connector_version"] + " · Community · 캐시 꺼짐"
    if data["failure_case_id"]:
        yield "사례", data["failure_case_id"]


def render(data, fmt):
    if fmt == "json":
        return json.dumps(data, ensure_ascii=False, indent=2)
    heading = "합성 데이터 · 부산 청년지원사업 조회 예시"
    notice = "실제 공고가 아닙니다. 신청 기간과 개인 자격은 해당 기관의 공고에서 직접 확인하세요."
    if fmt == "text":
        return "\n".join([heading, notice, *(f"{k}  {v}" for k, v in rows(data))])
    entries = []
    for key, value in rows(data):
        text = escape(value)
        if key == "후보 데이터 목록":
            text = f'<a href="{SOURCE}" rel="noreferrer">공공데이터포털에서 데이터 설명 보기</a>'
        entries.append(f"<dt>{escape(key)}</dt><dd>{text}</dd>")
    return f"""<!doctype html>
<html lang="ko"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>{heading}</title>
<style>
body {{ font: 1rem/1.65 system-ui,sans-serif; color:#162c36; margin:2rem auto; max-width:44rem; padding:0 1rem }}
h1 {{ font-size:1.5rem }} p {{ padding:1rem; background:#fff1c2 }}
dt {{ font-weight:700; border-top:1px solid #ccd6da; padding-top:.6rem }}
dd {{ margin:0 0 .6rem; overflow-wrap:anywhere }} a {{ color:#064e81 }}
</style>
<main><h1>{heading}</h1><p>{notice}</p><dl>{''.join(entries)}</dl></main></html>"""


class SafeParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "검색어·선택 번호·합성 ID·출력 형식을 --help에서 확인하세요.\n")


def main():
    logging.disable(logging.CRITICAL)
    parser = SafeParser(description="부산 청년지원사업 합성 예시만 조회합니다.", allow_abbrev=False)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("policy_id", choices=IDS, nargs="?")
    group.add_argument("--search", choices=SEARCHES, help="허용된 제목 일부나 분야로 검색")
    parser.add_argument("--pick", choices=("1", "2", "3"), help="같은 검색 결과에서 고른 번호")
    parser.add_argument("--format", choices=("text", "json", "html"), default="text")
    args = parser.parse_args()
    if args.pick and not args.search:
        parser.error("search required")
    if args.search:
        data = asyncio.run(query(search=args.search))
        if args.pick and data["request_status"] in OK:
            index = int(args.pick) - 1
            if index >= len(data["candidates"]):
                parser.error("unavailable selection")
            selected = data["candidates"][index]
            data = asyncio.run(query(selected["policy_id"]))
            if data["items"]:
                row = data["items"][0]
                if any(row[k] != v for k, v in selected.items()) or not matches(row, args.search):
                    data = result("protocol_error")
    else:
        data = asyncio.run(query(args.policy_id or IDS[0]))
    print(render(data, args.format))
    return 0 if data["request_status"] in OK else 1


if __name__ == "__main__":
    sys.exit(main())

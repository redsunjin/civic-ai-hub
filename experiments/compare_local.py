"""Opt-in, synthetic-only on-device comparison. No account, network client or raw logs."""

import asyncio
from datetime import datetime
import json
import logging
import os
import sys

from mcp import Client

from civic.contract import IDS, INPUT, OUTPUT, OUTPUT_CHECK, ROOT, TOOL
from civic.run import SafeParser, query, server_parameters

CASES = {
    "001": ("unknown", "접수 여부 확인 필요"),
    "002": ("reported_closed", "자료에 접수 종료로 표기"),
    "003": ("empty", "일치하는 결과 0건"),
    "004": ("target_missing", "대상 설명 누락"),
    "005": ("data_expired", "자료 만료 · 건수 미확인"),
}


class Stop(Exception):
    """Only fixed diagnostic codes are printed."""


def compare(reference, observed, policy_id):
    # Two absent originals never constitute a successful match.
    for data in (reference, observed):
        if not OUTPUT_CHECK.is_valid(data) or data["request_status"] not in {
            "partial", "empty", "data_expired"
        }:
            raise Stop("invalid_response")
        if any(row["policy_id"] != policy_id for row in data["items"]):
            raise Stop("wrong_record")
        if not data["data_as_of"] or not data["is_synthetic"] or not data["requires_human_review"]:
            raise Stop("missing_evidence")
        if datetime.fromisoformat(data["retrieved_at"]).tzinfo is None:
            raise Stop("invalid_time")

    def evidence(data):
        return {key: value for key, value in data.items() if key != "retrieved_at"}

    if evidence(reference) != evidence(observed):
        raise Stop("evidence_mismatch")
    rows = observed["items"]
    if not rows:
        return "no_record"
    if any(row["official_original_url"] is not None for row in rows):
        raise Stop("unexpected_original")
    return "original_missing"


def classification(data):
    if data["request_status"] in {"data_expired", "empty"}:
        return data["request_status"]
    row, = data["items"]
    if row["target_description"] is None:
        return "target_missing"
    return row["application_status"]


def projection(data):
    # Only the host's canonical status reaches the model, never text or links.
    return json.dumps({"status": classification(data)}, separators=(",", ":"))


async def ai_lookup(policy_id):
    async with Client(server_parameters(), cache=None, read_timeout_seconds=10) as client:
        tools = (await client.list_tools()).tools
        if (len(tools) != 1 or tools[0].name != TOOL or tools[0].input_schema != INPUT
                or tools[0].output_schema != OUTPUT):
            raise Stop("unexpected_tool")
        response = await client.call_tool(TOOL, {"policy_id": policy_id})
        data = response.structured_content
        if not OUTPUT_CHECK.is_valid(data) or response.is_error != (data["request_status"] == "data_expired"):
            raise Stop("invalid_response")
        return data, client.protocol_version


async def exchange(case, reference, reader, writer, lookup=ai_lookup):
    policy_id = "SYNTH-BUSAN-YOUTH-" + case
    request = (await reader.readline()).strip()
    if request == b"unavailable":
        raise Stop("unavailable")
    if request != ("lookup " + case).encode():
        raise Stop("missing_or_wrong_call")
    data, protocol = await lookup(policy_id)
    original = compare(reference, data, policy_id)
    expected = classification(data)
    if expected != CASES[case][0]:
        raise Stop("fixture_mismatch")
    writer.write(projection(data).encode() + b"\n")
    await writer.drain()
    writer.close()
    finding = (await reader.readline()).strip()
    if finding == b"parse_error":
        raise Stop("parse_error")
    if finding == b"model_error":
        raise Stop("model_error")
    if finding != ("finding " + expected).encode():
        raise Stop("status_mismatch")
    return original, protocol


async def baseline(case):
    policy_id = "SYNTH-BUSAN-YOUTH-" + case
    if policy_id not in IDS:
        raise Stop("unknown_case")
    reference = await query(policy_id)
    compare(reference, reference, policy_id)
    if classification(reference) != CASES[case][0]:
        raise Stop("fixture_mismatch")
    return reference


async def check_device(case, reference):
    if case not in CASES or sys.platform != "darwin":
        raise Stop("unavailable")
    proc = await asyncio.create_subprocess_exec(
        "/usr/bin/swift", str(ROOT / "experiments/on_device.swift"), case,
        env={"HOME": os.environ["HOME"], "PATH": "/usr/bin:/bin"},
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL, limit=1024,
    )
    try:
        result = await exchange(case, reference, proc.stdout, proc.stdin)
        if await proc.stdout.readline() or await proc.wait() != 0:
            raise Stop("unexpected_output")
        return result
    finally:
        if proc.returncode is None:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
            await proc.wait()


async def run_case(case):
    reference = await baseline(case)
    original, protocol = await check_device(case, reference)
    note = "개별 원문 없음" if original == "original_missing" else "비교할 항목 없음"
    return f"{case} · {CASES[case][1]} · {note} · MCP {protocol}"


async def run(cases):
    failed = False
    for case in cases:
        try:
            print(await asyncio.wait_for(run_case(case), timeout=60), flush=True)
        except Exception as error:
            code = str(error) if isinstance(error, Stop) else (
                "timeout" if isinstance(error, TimeoutError) else "run_error")
            if code in {"status_mismatch", "parse_error", "model_error"}:
                print(f"{case} · AI 표시 차단({code}) · 기준 결과 {CASES[case][1]}", flush=True)
            else:
                print(f"{case} · 중단 · {code}", flush=True)
            failed = True
            if code in {"unavailable", "timeout", "run_error"}:
                break
    print("합성 자료 · G3 보류 · 실제 신청 전 공식 공고를 직접 확인하세요.")
    return int(failed)


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    parser = SafeParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--case", choices=CASES)
    args = parser.parse_args()
    if sys.platform != "darwin":
        sys.exit("macOS 전용 선택 실험입니다.")
    sys.exit(asyncio.run(run([args.case] if args.case else CASES)))

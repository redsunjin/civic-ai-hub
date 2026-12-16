"""Shared wire contract. All paths are fixed relative to the checkout."""

from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
SOURCE = "https://www.data.go.kr/data/15163604/openapi.do"
TOOL = "lookup_youth_program"
VERSION = "0.2.0.dev0"
FIXTURE = ROOT / "fixtures/busan.json"
SCHEMA_FILES = {
    name: (ROOT / name).read_bytes() for name in ("schemas/input.json", "schemas/output.json")
}
INPUT = json.loads(SCHEMA_FILES["schemas/input.json"])
OUTPUT = json.loads(SCHEMA_FILES["schemas/output.json"])
INPUT_CHECK = Draft202012Validator(INPUT)
OUTPUT_CHECK = Draft202012Validator(OUTPUT)
IDS = INPUT["properties"]["policy_id"]["enum"]
SEARCHES = INPUT["properties"]["search"]["enum"]
OK = {"partial", "empty", "choose"}


def matches(row, term):
    if term == "무료 교육":
        return row["category"] == "교육" and row["fee_won"] == 0
    return term == row["category"] or term in row["title"]


def catalog():
    return json.loads((ROOT / "catalog.json").read_bytes())


def read_fixture(metadata):
    if metadata["withdrawn"] is not False:
        return "withdrawn", None
    # This preview supports exactly one unverified, local profile.
    expected = {
        "id": "busan-youth-synthetic", "version": VERSION, "tools": [TOOL],
        "source_url": SOURCE, "provider": "부산광역시",
        "transport": "stdio", "permissions": ["read:bundled-synthetic-fixture"],
        "status": "Community",
        "verification": {"verified_version": None, "expires_at": None, "review": None},
        "withdrawn_at": None, "withdrawal_reason": None,
    }
    if metadata["network"] is not False or any(metadata[k] != v for k, v in expected.items()):
        return "source_error", None
    for name, loaded in SCHEMA_FILES.items():
        if (sha256(loaded).hexdigest() != metadata["sha256"][name]
                or (ROOT / name).read_bytes() != loaded):
            return "source_error", None
    raw = FIXTURE.read_bytes()
    if sha256(raw).hexdigest() != metadata["sha256"]["fixtures/busan.json"]:
        return "source_error", None
    return None, json.loads(raw)


def result(status, *, item=None, as_of=None, candidates=None):
    missing = []
    if item is not None:
        missing = [key for key in ("operator", "official_original_url", "target_description", "fee_won")
                   if item[key] is None]
        if item["application_period"]["deadline_time"] is None:
            missing.append("deadline_time")
    data = {
        "schema_version": "0.2",
        "connector_version": VERSION,
        "is_synthetic": True,
        "request_status": status,
        "data_as_of": as_of,
        "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "last_successful_source_check_at": None,
        "source_url": SOURCE,
        "provider": "부산광역시",
        "rights": OUTPUT["properties"]["rights"]["const"],
        "cache": {"used": False, "expires_at": None, "stale": False},
        "missing_fields": missing,
        "candidates": candidates or [],
        "items": [item] if item is not None else [],
        "requires_human_review": True,
        "failure_case_id": None if status in {"empty", "choose"} else "CASE-" + status.upper(),
    }
    OUTPUT_CHECK.validate(data)
    return data

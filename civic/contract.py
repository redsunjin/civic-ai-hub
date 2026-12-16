"""Shared wire contract. All paths are fixed relative to the checkout."""

from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
SOURCE = "https://www.data.go.kr/data/15163604/openapi.do"
TOOL = "lookup_youth_program"
VERSION = "0.1.0.dev0"
FIXTURE = ROOT / "fixtures/busan.json"
INPUT = json.loads((ROOT / "schemas/input.json").read_bytes())
OUTPUT = json.loads((ROOT / "schemas/output.json").read_bytes())
INPUT_CHECK = Draft202012Validator(INPUT)
OUTPUT_CHECK = Draft202012Validator(OUTPUT)
IDS = INPUT["properties"]["policy_id"]["enum"]


def catalog():
    return json.loads((ROOT / "catalog.json").read_bytes())


def check_catalog(metadata):
    if metadata["withdrawn"] is not False:
        return "withdrawn"
    if (metadata["version"] != VERSION or metadata["tools"] != [TOOL]
            or metadata["source_url"] != SOURCE or metadata["network"] is not False):
        return "source_error"
    for name in ("fixtures/busan.json", "schemas/input.json", "schemas/output.json"):
        if sha256((ROOT / name).read_bytes()).hexdigest() != metadata["sha256"][name]:
            return "source_error"
    return None


def result(status, *, item=None, as_of=None):
    missing = []
    if item is not None:
        missing = [key for key in ("operator", "official_original_url", "target_description")
                   if item[key] is None]
        if item["application_period"]["deadline_time"] is None:
            missing.append("deadline_time")
    data = {
        "schema_version": "0.1",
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
        "items": [item] if item is not None else [],
        "requires_human_review": True,
        "failure_case_id": None if status == "empty" else "CASE-" + status.upper(),
    }
    OUTPUT_CHECK.validate(data)
    return data

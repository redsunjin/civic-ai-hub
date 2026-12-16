"""Invariants for the single, offline reference connector (G2 only)."""

import json
import tomllib
import unittest
from unittest.mock import patch

from civic.contract import (
    FIXTURE, IDS, OUTPUT, ROOT, SEARCHES, SOURCE, TOOL, VERSION, catalog, read_fixture,
)
from civic.server import lookup


class PreviewBoundaries(unittest.TestCase):
    def test_catalog_and_distribution_identify_the_same_connector(self):
        project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
        packages = tomllib.loads((ROOT / "uv.lock").read_text())["package"]
        locked = [p["version"] for p in packages if p["name"] == project["name"]]
        self.assertEqual(locked, [project["version"]])
        self.assertEqual(project["version"], VERSION)
        self.assertEqual(OUTPUT["properties"]["connector_version"]["const"], VERSION)
        self.assertEqual(catalog()["version"], VERSION)

    def test_preview_grants_only_bundled_reads(self):
        meta = catalog()
        self.assertEqual(meta["tools"], [TOOL])
        self.assertEqual(TOOL, "lookup_youth_program")
        self.assertEqual(meta["transport"], "stdio")
        self.assertEqual(meta["permissions"], ["read:bundled-synthetic-fixture"])
        self.assertIs(meta["network"], False)
        self.assertEqual(meta["source_url"], SOURCE)
        self.assertEqual(set(meta["sha256"]),
                         {"fixtures/busan.json", "schemas/input.json", "schemas/output.json"})
        self.assertEqual(read_fixture(meta), (None, json.loads(FIXTURE.read_bytes())))

    def test_runtime_rejects_inconsistent_preview_declarations(self):
        changes = [
            {"permissions": []}, {"permissions": ["read:bundled-synthetic-fixture", "write"]},
            {"provider": "other"}, {"id": "other"}, {"transport": "https"},
            {"network": True}, {"version": "next"}, {"tools": ["apply"]},
            {"status": "Verified"}, {"status": "Official"},
            {"verification": {"verified_version": VERSION, "review": None, "expires_at": None}},
            {"withdrawn_at": "2026-01-01"}, {"withdrawal_reason": "review"},
        ]
        for change in changes:
            with self.subTest(change=change), patch("civic.server.catalog", return_value=catalog() | change):
                response = lookup({"search": "무료 교육"})
                self.assertEqual(response["request_status"], "source_error")
                self.assertEqual((response["items"], response["candidates"]), ([], []))

    def test_all_supported_queries_keep_synthetic_provenance(self):
        meta = catalog()
        fixture = json.loads(FIXTURE.read_bytes())
        requests = [{"policy_id": value} for value in IDS] + [
            {"search": value} for value in SEARCHES
        ]
        for request in requests:
            with self.subTest(request=request):
                result = lookup(request)
                self.assertIn(result["request_status"], {"partial", "empty", "choose", "data_expired"})
                self.assertIs(result["is_synthetic"], True)
                self.assertIs(result["requires_human_review"], True)
                self.assertIsNone(result["last_successful_source_check_at"])
                self.assertEqual(result["source_url"], meta["source_url"])
                self.assertEqual(result["provider"], meta["provider"])
                self.assertEqual(result["data_as_of"], fixture["data_as_of"])
                for item in result["items"]:
                    self.assertIsNone(item["official_original_url"])
                    self.assertIn("official_original_url", result["missing_fields"])

    def test_search_candidates_match_their_detail_records(self):
        for term in SEARCHES:
            for option in lookup({"search": term})["candidates"]:
                with self.subTest(term=term, policy_id=option["policy_id"]):
                    details = lookup({"policy_id": option["policy_id"]})
                    self.assertEqual(details["request_status"], "partial")
                    item, = details["items"]
                    self.assertEqual(option, {field: item[field] for field in option})

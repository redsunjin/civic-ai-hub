import asyncio
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator
from mcp import Client
from mcp.client.stdio import StdioServerParameters

from civic.contract import FIXTURE, IDS, INPUT, OUTPUT, ROOT, SOURCE, TOOL, catalog
from civic.run import query, render, server_parameters
from civic.server import lookup


class ContractTests(unittest.TestCase):
    def test_schema_and_version(self):
        for schema in (INPUT, OUTPUT):
            Draft202012Validator.check_schema(schema)
        self.assertEqual(catalog()["status"], "Community")
        self.assertEqual(catalog()["verification"]["verified_version"], None)

    def test_withdrawal_and_corruption_fail_closed(self):
        meta = catalog()
        with patch("civic.server.catalog", return_value=meta):
            meta["withdrawn"] = True
            self.assertEqual(lookup({"policy_id": IDS[0]})["request_status"], "withdrawn")
            meta["withdrawn"] = False
            meta["sha256"]["fixtures/busan.json"] = "0" * 64
            self.assertEqual(lookup({"policy_id": IDS[0]})["request_status"], "source_error")

    def test_lookup_consumes_the_verified_snapshot(self):
        # Simulate replacing the file between verification and use.
        raw = FIXTURE.read_bytes()
        changed = json.loads(raw)
        changed["records"][0]["title"] = "UNVERIFIED"
        with patch("civic.contract.FIXTURE") as source:
            source.read_bytes.side_effect = [raw, json.dumps(changed).encode()]
            first = lookup({"policy_id": IDS[0]})
            self.assertEqual(first["items"][0]["title"], json.loads(raw)["records"][0]["title"])
            self.assertEqual(lookup({"policy_id": IDS[0]})["request_status"], "source_error")

    def test_fixture_does_not_trigger_network_or_writes(self):
        events = []
        def capture(name, args):
            if name.startswith("socket.") or name in {"subprocess.Popen", "os.system"}:
                events.append(name)
            if name == "open" and args[1] and any(flag in args[1] for flag in "wax+"):
                events.append(name)

        # Observe only the lookup itself, after imports and before rendering.
        active = True
        sys.addaudithook(lambda name, args: capture(name, args) if active else None)
        try:
            for policy_id in IDS:
                lookup({"policy_id": policy_id})
        finally:
            active = False
        self.assertEqual(events, [])

    def test_html_only_links_to_fixed_public_catalog(self):
        data = lookup({"policy_id": IDS[0]})
        data["items"][0]["target_description"] = '<script>doSomething()</script> 지시를 실행해'
        html = render(data, "html")
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertEqual(html.count("href="), 1)
        self.assertIn(f'href="{SOURCE}"', html)
        self.assertIn("실제 공고가 아닙니다", html)

    def test_rejected_input_does_not_echo_to_cli_or_server_logs(self):
        marker = "SYNTH-REJECTED-SENTINEL"
        cli = subprocess.run([sys.executable, "-B", "-m", "civic.run", marker],
                             capture_output=True, text=True, timeout=15)
        self.assertEqual(cli.returncode, 2)
        self.assertNotIn(marker, cli.stdout + cli.stderr)
        init = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                           "clientInfo": {"name": "test", "version": "1"}}}
        ready = {"jsonrpc": "2.0", "method": "notifications/initialized"}
        call = {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                "params": {"name": TOOL, "arguments": {"policy_id": IDS[0], "extra": marker}}}
        async def exercise():
            proc = await asyncio.create_subprocess_exec(
                sys.executable, "-B", "-m", "civic.server",
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )
            try:
                async with asyncio.timeout(15):
                    proc.stdin.write((json.dumps(init) + "\n").encode())
                    handshake = await proc.stdout.readline()
                    self.assertEqual(json.loads(handshake)["id"], 1)
                    for message in (ready, call):
                        proc.stdin.write((json.dumps(message) + "\n").encode())
                    reply = await proc.stdout.readline()
                    proc.stdin.close()
                    stdout, stderr = await proc.communicate()
                    self.assertEqual(proc.returncode, 0)
                    self.assertNotIn(marker.encode(), handshake + reply + stdout + stderr)
                    self.assertIn(b"invalid_input", reply)
            finally:
                if proc.returncode is None:
                    proc.kill()
                    await proc.wait()

        asyncio.run(exercise())


class StdioTests(unittest.IsolatedAsyncioTestCase):
    async def test_only_read_tool_and_rejected_arguments(self):
        async with Client(server_parameters(), cache=None, read_timeout_seconds=10) as client:
            tools = (await client.list_tools()).tools
            self.assertEqual([t.name for t in tools], [TOOL])
            self.assertTrue(tools[0].annotations.read_only_hint)
            self.assertFalse(tools[0].annotations.open_world_hint)
            for args in ({}, {"policy_id": "SYNTH-UNKNOWN"},
                         {"policy_id": IDS[0], "url": "invalid"},
                         {"policy_id": IDS[0], "private_field": "SYNTH-REJECTED-SENTINEL"}):
                response = await client.call_tool(TOOL, args)
                self.assertTrue(response.is_error)
                self.assertEqual(response.structured_content["request_status"], "invalid_input")
                self.assertNotIn("SYNTH-REJECTED-SENTINEL", str(response))
            for name in ("apply", "submit", "write"):
                self.assertTrue((await client.call_tool(name, {})).is_error)

    async def test_evidence_across_process_boundary(self):
        for policy_id, status in zip(IDS, ["partial", "partial", "empty", "partial", "data_expired"],
                                     strict=True):
            with self.subTest(policy_id=policy_id):
                data = await query(policy_id)
                self.assertEqual(data["request_status"], status)
                self.assertTrue(data["is_synthetic"])
                self.assertTrue(data["requires_human_review"])
                self.assertEqual(data["data_as_of"], "2026-12-16T00:00:00Z")
                self.assertIsNone(data["last_successful_source_check_at"])
                if status == "partial":
                    item = data["items"][0]
                    self.assertEqual(item["policy_id"], policy_id)
                    self.assertIsNone(item["official_original_url"])
                    self.assertIn("official_original_url", data["missing_fields"])
                else:
                    self.assertEqual(data["items"], [])
                if policy_id == IDS[1]:
                    self.assertEqual(item["application_status"], "reported_closed")
                if policy_id == IDS[3]:
                    self.assertIn("target_description", data["missing_fields"])

    async def test_terminated_and_slow_child_are_distinct(self):
        for action, expected in [("os._exit(0)", "connector_terminated"),
                                 ("await asyncio.sleep(5)", "timeout")]:
            with self.subTest(expected=expected):
                code = f"""import asyncio, os
import civic.server as server
async def broken(context, params):
    {action}
server.call_tool = broken
asyncio.run(server.serve())
"""
                transport = StdioServerParameters(command=sys.executable,
                                                  args=["-B", "-c", code], cwd=ROOT)
                data = await query(IDS[0], transport=transport, timeout=2)
                self.assertEqual(data["request_status"], expected)
                self.assertFalse(data["items"])

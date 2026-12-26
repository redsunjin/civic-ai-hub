import json
import unittest
import httpx2
from experiments.market_probe import NAMES, PRODUCT, READ, check_page, endpoint, probe

URL = "https://mock.invalid/mcp"


class Market(unittest.IsolatedAsyncioTestCase):
    def test_listing(self):
        rows = "<tr><td></td></tr>" + "".join(
            f"<tr><td>{t}</td><td>{t}</td><td>읽기</td><td>설명</td><td>무료</td></tr>"
            for t in NAMES)
        check_page(rows)
        for term in ("무료", "읽기", READ):
            with self.assertRaises(ValueError):
                check_page(rows.replace(term, "변경", 1))

    def test_origin(self):
        for value in ("https://www.be-myagent.ai/mcp", "http://mock.be-myagent.ai/mcp", URL+"?key=fake", URL+"#x",
                      "https://mock.be-myagent.ai.evil.example/mcp", URL+"/../admin"):
            with self.assertRaises(ValueError):
                endpoint(value)

    async def exercise(self, drift=False, wrong=False, status=200):
        self.calls = []
        def handle(req):
            self.assertEqual(req.headers["x-api-key"], "synthetic")
            self.assertEqual(str(req.url), URL)
            self.assertEqual(req.method, "POST")
            body = json.loads(req.content)
            name = body["method"]
            self.calls.append(name)
            if status != 200:
                return httpx2.Response(status, headers={"location":"https://example.org/"})
            if name == "notifications/initialized":
                return httpx2.Response(202)
            if name == "initialize":
                result = dict(protocolVersion=body["params"]["protocolVersion"],
                              capabilities={"tools": {}}, serverInfo={"name":"fake","version":"1"})
            elif name == "tools/list":
                schema = {"type":"object","properties":{"slug":{"type":"string"}}}
                result = {"tools":[{"name":t,"inputSchema":schema}
                                   for t in NAMES | ({"write"} if drift else set())]}
            else:
                self.assertEqual(name, "tools/call")
                self.assertEqual(body["params"]["name"], READ)
                self.assertEqual(body["params"]["arguments"], {"slug":PRODUCT})
                result = {"content":[],"structuredContent":{"slug":"other" if wrong else PRODUCT}}
            return httpx2.Response(200,json={"jsonrpc":"2.0","id":body["id"],"result":result})
        async with httpx2.AsyncClient(transport=httpx2.MockTransport(handle),
                                      headers={"x-api-key":"synthetic"}) as client:
            return await probe(client, URL)

    async def test_one_read(self):
        self.assertEqual(await self.exercise(), PRODUCT)
        self.assertEqual(self.calls, ["initialize","notifications/initialized","tools/list","tools/call"])

    async def test_drift(self):
        with self.assertRaises((ExceptionGroup, ValueError)):
            await self.exercise(drift=True)
        self.assertEqual(self.calls[-1], "tools/list")

    async def test_mismatch(self):
        with self.assertRaises((ExceptionGroup, ValueError)):
            await self.exercise(wrong=True)
        self.assertEqual(self.calls.count("tools/call"), 1)

    async def test_no_replay(self):
        for status in (401, 307, 429):
            with self.assertRaises(Exception):
                await self.exercise(status=status)
            self.assertEqual(self.calls, ["initialize"])

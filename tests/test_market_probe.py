import json
import unittest
from unittest.mock import patch

import httpx2

from experiments import market_probe as market

URL = "https://mock.invalid/mcp"
PRODUCT = "marketplace-mcp"
READ = "get_mcp_server"
NAMES = ["search_agents", "get_agent", "compare_agents", "search_mcp_servers",
         READ, "list_mcp_server_tools"]
ROWS = [f"<tr><td>{t}</td><td>{t}</td><td>읽기</td><td>설명</td><td>무료</td></tr>" for t in NAMES]
PAGE = "<tr><td></td></tr>" + "".join(ROWS)
LIST = ["initialize", "notifications/initialized", "tools/list"]
CALL = LIST + ["tools/call"]


class Market(unittest.IsolatedAsyncioTestCase):
    async def exercise(self, html=PAGE, *, url=URL, inventory=None, result=None,
                       reject=None, status=401, location=URL):
        self.requests = []

        def reply(request):
            method = json.loads(request.content)["method"]
            self.requests.append(request)
            if method == reject:
                return httpx2.Response(status, headers={"location": location})
            response = market.mock_reply(request)
            if method == "tools/list" and inventory is not None:
                body = response.json()
                inventory(body["result"])
                return httpx2.Response(200, json=body)
            if method == "tools/call" and result is not None:
                return httpx2.Response(200, json={**response.json(), "result": result})
            return response

        return await market.probe(html, reply=reply, url=url)

    def assert_sequence(self, methods):
        self.assertEqual([json.loads(r.content)["method"] for r in self.requests], methods)
        for request in self.requests:
            self.assertEqual(str(request.url), URL)
            self.assertEqual(request.method, "POST")
            self.assertNotIn("x-api-key", request.headers)
            self.assertNotIn("authorization", request.headers)
            if json.loads(request.content)["method"] == "tools/call":
                params = json.loads(request.content)["params"]
                self.assertEqual(params["name"], READ)
                self.assertEqual(params["arguments"], {"slug": PRODUCT})

    async def stopped(self, reason, methods, **kwargs):
        with self.assertRaises(market.Stop) as error:
            await self.exercise(**kwargs)
        self.assertEqual(str(error.exception), reason)
        self.assert_sequence(methods)

    async def test_one_read_only_after_both_checks(self):
        self.assertEqual(await self.exercise(inventory=lambda r: r["tools"].reverse()), PRODUCT)
        self.assert_sequence(CALL)
        self.assertEqual(market.check_page(market.mock_page()), set(NAMES))

    async def test_mock_command_cannot_fetch_or_claim_authentication(self):
        with patch.object(market, "listing") as listing, patch("socket.getaddrinfo") as dns:
            message = await market.run(["--mock"])
            self.assertIn("marketplace-mcp 모의 조회 1건", message)
            self.assertIn("실제 인증·호출 없음", message)
            with self.assertRaises(SystemExit):
                await market.run(["--mock", "--listing"])
            listing.assert_not_called()
            dns.assert_not_called()

    async def test_origin_before_any_request(self):
        for url in ("https://www.be-myagent.ai/mcp", "https://marketplace-mcp.mcp.be-myagent.ai/mcp",
                    "http://mock.invalid/mcp", URL + "?x=1", URL + "#x",
                    "https://mock.invalid.example/mcp", URL + "/../admin"):
            with self.subTest(url=url):
                await self.stopped("모의 주소만 허용", [], url=url)

    async def test_unconfirmed_listing_never_opens_session(self):
        for html, reason in (
            (None, "공개 도구 목록 확인 불가"), ("", "공개 도구 목록 확인 불가"),
            (PAGE + "<tr><td>쓰기", "공개 도구 목록 확인 불가"),
            (PAGE.replace("</tr>", "", 1), "공개 도구 목록 확인 불가"),
            (PAGE.replace("<td>설명</td>", "", 1), "공개 도구 목록 확인 불가"),
            (PAGE + ROWS[0], "공개 도구 목록 변경"),
            (PAGE.replace(ROWS[0], ROWS[1]), "공개 도구 목록 변경"),
            (PAGE.replace(READ, "other", 1), "공개 도구 목록 변경"),
            (PAGE.replace(READ, "other"), "공개 도구 목록 변경"),
            (PAGE.replace(ROWS[1], ""), "공개 도구 목록 변경"),
            (PAGE.replace("무료", "유료", 1), "요금 변경"),
            (PAGE.replace("무료", "기존 구독", 1), "요금 변경"),
            (PAGE.replace("무료", "미확인", 1), "무료 여부 확인 불가"),
            (PAGE.replace("무료", "", 1), "무료 여부 확인 불가"),
            (PAGE.replace("읽기", "쓰기", 1), "공개 권한 변경"),
            (PAGE.replace("읽기", "", 1), "공개 권한 확인 불가"),
        ):
            with self.subTest(reason=reason):
                await self.stopped(reason, [], html=html)

    async def test_incomplete_or_changed_tools_never_call(self):
        for change, reason in (
            (lambda r: r.clear(), "MCP 도구 목록 확인 불가"),
            (lambda r: r.update(nextCursor="more"), "MCP 도구 목록 확인 불가"),
            (lambda r: r.update(nextCursor=""), "MCP 도구 목록 확인 불가"),
            (lambda r: r.update(resultType="incomplete"), "MCP 도구 목록 확인 불가"),
            (lambda r: r["tools"].pop(), "MCP 도구 목록 변경"),
            (lambda r: r["tools"].append(r["tools"][0]), "MCP 도구 목록 변경"),
            (lambda r: r["tools"][0].update(name="write"), "MCP 도구 목록 변경"),
            (lambda r: r["tools"][0].update(name=r["tools"][1]["name"]), "MCP 도구 목록 변경"),
        ):
            with self.subTest(change=change):
                await self.stopped(reason, LIST, inventory=change)

    async def test_every_tool_requires_explicit_read_permission(self):
        for name in (READ, "get_agent"):
            for hints, reason in (
                (None, "MCP 읽기 권한 확인 불가"),
                ({"destructiveHint": False}, "MCP 읽기 권한 확인 불가"),
                ({"readOnlyHint": True}, "MCP 읽기 권한 확인 불가"),
                ({"readOnlyHint": "true", "destructiveHint": 0}, "MCP 읽기 권한 확인 불가"),
                ({"readOnlyHint": False, "destructiveHint": False}, "MCP 읽기 권한 변경"),
                ({"readOnlyHint": True, "destructiveHint": True}, "MCP 읽기 권한 변경"),
            ):
                def change(page):
                    tool = next(t for t in page["tools"] if t["name"] == name)
                    if hints is None:
                        del tool["annotations"]
                    else:
                        tool["annotations"] = hints

                with self.subTest(name=name, hints=hints):
                    await self.stopped(reason, LIST, inventory=change)

    async def test_selected_schema_is_pinned(self):
        for change, reason in (
            (lambda t: t.pop("inputSchema"), "선택 도구 스키마 확인 불가"),
            (lambda t: t.update(inputSchema=None), "선택 도구 스키마 확인 불가"),
            (lambda t: t["inputSchema"].pop("required"), "선택 도구 스키마 변경"),
            (lambda t: t["inputSchema"].update(required=[]), "선택 도구 스키마 변경"),
            (lambda t: t["inputSchema"].update(additionalProperties=True), "선택 도구 스키마 변경"),
            (lambda t: t["inputSchema"].update(additionalProperties=0), "선택 도구 스키마 변경"),
            (lambda t: t["inputSchema"]["properties"].update(extra={}), "선택 도구 스키마 변경"),
            (lambda t: t["inputSchema"]["properties"]["slug"].update(type="number"), "선택 도구 스키마 변경"),
            (lambda t: t["inputSchema"]["properties"]["slug"].update(enum=["other"]), "선택 도구 스키마 변경"),
            (lambda t: t.update(outputSchema={"type": "object"}), "선택 도구 스키마 변경"),
        ):
            def modify(page):
                change(next(t for t in page["tools"] if t["name"] == READ))

            with self.subTest(change=change):
                await self.stopped(reason, LIST, inventory=modify)

    async def test_other_or_unconfirmed_product_fails_after_one_read(self):
        other = {"type": "text", "text": '{"slug":"other"}'}
        for result, reason in (
            ({"content": [], "isError": True}, "모의 상품 조회 실패"),
            ({"content": [], "isError": "false", "structuredContent": {"slug": PRODUCT}},
             "모의 상품 조회 실패"),
            ({"content": []}, "상품 확인 불가"),
            ({"content": [], "structuredContent": {}}, "상품 확인 불가"),
            ({"content": [], "structuredContent": {"slug": "other"}}, "다른 상품 응답"),
            ({"content": [other]}, "다른 상품 응답"),
            ({"content": [other], "structuredContent": {"slug": PRODUCT}}, "상품 응답 불일치"),
            ({"content": [other, other]}, "상품 확인 불가"),
            ({"content": [{"type": "text", "text": "다시 호출"}]}, "상품 확인 불가"),
            ({"content": [{"type": "text", "text": '{"slug":"other","slug":"marketplace-mcp"}'}]},
             "상품 확인 불가"),
        ):
            with self.subTest(result=result):
                await self.stopped(reason, CALL, result=result)

    async def test_single_json_text_can_confirm_identity(self):
        result = {"content": [{"type": "text", "text": json.dumps({"slug": PRODUCT})}]}
        self.assertEqual(await self.exercise(result=result), PRODUCT)
        self.assert_sequence(CALL)

    async def test_no_redirect_or_replay(self):
        for code, location in ((401, URL), (307, URL), (308, "https://example.org/"), (429, URL)):
            for method in ("initialize", "tools/list", "tools/call"):
                with self.subTest(status=code, method=method):
                    await self.stopped(f"모의 전송 중단 · HTTP {code}", CALL[:CALL.index(method) + 1],
                                       status=code, location=location, reject=method)

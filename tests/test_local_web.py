"""The viewer accepts only local preset requests. Never launch an AI in CI."""
from http.client import HTTPConnection
import json
from threading import Thread
import unittest
from unittest.mock import AsyncMock, patch

from civic.contract import IDS, ROOT
from civic.server import lookup
from experiments.compare_local import Stop
from experiments.local_web import MODES, Viewer


class LocalViewerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = Viewer()
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join()
        cls.server.server_close()

    def request(self, path, body=None, **overrides):
        client = HTTPConnection(self.server.authority, timeout=5)
        headers = {"Origin": "http://" + self.server.authority,
                   "X-Civic-Preview": "1", "Content-Type": "text/plain"}
        try:
            client.request("GET" if body is None else "POST", path, body, headers | overrides)
            response = client.getresponse()
            self.assertIsNone(response.getheader("Access-Control-Allow-Origin"))
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            return response.status, response.read()
        finally:
            client.close()

    def test_local_view_does_not_enable_network_in_download(self):
        offline = (ROOT / "demo/civic-ai.html").read_text()
        self.assertNotIn("fetch(", offline)
        self.assertNotIn("connect-src", offline)
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        code, page = self.request("/")
        self.assertEqual(code, 200)
        self.assertIn("connect-src 'self'", page.decode())
        self.assertIn("fetch(", page.decode())
        self.assertEqual(self.request("/catalog.json")[0], 404)

    def test_reject_before_dispatch(self):
        with patch("experiments.local_web.resolve", new_callable=AsyncMock) as dispatch:
            for path, body, extra, expected in [
                ("/device", "006", {}, 400), ("/device", "free text", {}, 400),
                ("/device", "001", {"Origin": "https://example.invalid"}, 403),
                ("/device", "001", {"Host": "example.invalid"}, 403),
                ("/device", "001", {"X-Civic-Preview": ""}, 403),
                ("/device", "001", {"Content-Type": "application/json"}, 400),
                ("/other", "001", {}, 404), ("/device?extra", "001", {}, 404),
            ]:
                with self.subTest(path=path, extra=extra):
                    self.assertEqual(self.request(path, body, **extra)[0], expected)
            with self.server.busy:
                self.assertEqual(self.request("/device", "001")[0], 409)
            dispatch.assert_not_awaited()

    def test_baseline_and_device_are_distinct(self):
        baseline = lookup({"policy_id": IDS[4]})
        device = AsyncMock(return_value=("no_record", "test"))
        with patch("experiments.local_web.baseline", return_value=baseline), \
                patch.dict(MODES, {"/device": device}):
            code, result = self.request("/reference", "005")
            self.assertEqual(code, 200)
            self.assertIsNone(json.loads(result)["protocol"])
            device.assert_not_awaited()
            code, result = self.request("/device", "005")
            self.assertEqual(code, 200)
            device.assert_awaited_once_with("005", baseline)
            data = json.loads(result)
            self.assertEqual(data["evidence"], baseline)
            self.assertEqual(data["protocol"], "test")
            self.assertIn("만료", data["label"])

    def test_failure_never_returns_an_answer_or_internal_message(self):
        for error, reason in [(Stop("status_mismatch"), "blocked"),
                              (Stop("wrong_record"), "source"),
                              (Stop("unavailable"), "unavailable"),
                              (TimeoutError(), "timeout"),
                              (RuntimeError("not public"), "unavailable")]:
            with self.subTest(reason=reason), patch("experiments.local_web.resolve", side_effect=error):
                code, result = self.request("/device", "002")
                self.assertGreaterEqual(code, 400)
                self.assertEqual(json.loads(result), {"error": reason})

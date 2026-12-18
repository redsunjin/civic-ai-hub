"""Preview-only Vercel Python function. Same-origin JSON POST, no application logs."""
import asyncio
from http.server import BaseHTTPRequestHandler
import json
import logging
import os

import httpx2 as httpx

from experiments.chat.service import Blocked, converse


class handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send_json(self, status, data):
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode())

    def do_POST(self):
        host = self.headers.get("host", "")
        if (os.environ.get("VERCEL_ENV") != "preview" or not host.endswith(".vercel.app")
                or self.headers.get("origin") != "https://" + host
                or self.headers.get("content-type") != "application/json"
                or self.headers.get("x-civic-chat") != "1"):
            return self.send_json(403, {"error": "origin"})
        try:
            n = int(self.headers.get("content-length", "0"))
            if not 1 <= n <= 8192:
                raise Blocked("input")
            body = json.loads(self.rfile.read(n))
            logging.disable(logging.CRITICAL)
            result = asyncio.run(asyncio.wait_for(
                converse(body, self.headers.get("x-vercel-oidc-token")), timeout=70))
        except Blocked as exc:
            return self.send_json(400, {"error": str(exc)})
        except (TimeoutError, httpx.TimeoutException):
            return self.send_json(504, {"error": "timeout"})
        except Exception:
            return self.send_json(502, {"error": "unavailable"})
        self.send_json(200, result)

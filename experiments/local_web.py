"""Loopback-only viewer. No files, arbitrary prompts or model URLs accepted."""
import asyncio
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from threading import Lock
import time
import webbrowser

from civic.contract import ROOT
from civic.run import SafeParser
from .compare_local import CASES, Stop, baseline, check_device

# The browser selects a fixed route, never a command or a provider URL.
MODES = {"/reference": None, "/device": check_device}


def page():
    html = (ROOT / "demo/civic-ai.html").read_text(encoding="utf-8")
    script = (ROOT / "experiments/local_view.js").read_text(encoding="utf-8")
    if html.count("/* LOCAL_VIEW */") != 1 or "</script" in script.lower():
        raise ValueError("local_view")
    return html.replace("/* LOCAL_VIEW */", script).replace(
        "default-src 'none';", "default-src 'none'; connect-src 'self';", 1
    ).encode()


async def resolve(case, adapter):
    data = await baseline(case)
    protocol = None
    if adapter is not None:
        _, protocol = await adapter(case, data)
    return {"case": case, "evidence": data, "protocol": protocol, "label": CASES[case][1]}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Do not log paths, bodies or client addresses.

    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def respond(self, code, body=b"", content="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", content + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(body)

    def send_error(self, code, message=None, explain=None):
        self.close_connection = True
        self.respond(code)

    def do_GET(self):
        if self.headers.get_all("Host") != [self.server.authority]:
            return self.respond(403)
        if self.path == "/favicon.ico":
            return self.respond(204)
        if self.path != "/":
            return self.respond(404)
        self.server.touch()
        self.respond(200, self.server.html, "text/html")

    def do_POST(self):
        if (self.headers.get_all("Host") != [self.server.authority]
                or self.headers.get_all("Origin") != ["http://" + self.server.authority]
                or self.headers.get_all("X-Civic-Preview") != ["1"]):
            return self.respond(403)
        if self.path not in MODES:
            return self.respond(404)
        if ("Transfer-Encoding" in self.headers
                or self.headers.get_all("Content-Length") != ["3"]
                or self.headers.get_all("Content-Type") != ["text/plain"]):
            return self.respond(400)
        case = self.rfile.read(3).decode("ascii", errors="replace")
        if case not in CASES:
            return self.respond(400)
        if not self.server.busy.acquire(blocking=False):
            return self.respond(409, b'{"error":"busy"}')
        try:
            self.server.touch()
            result = asyncio.run(asyncio.wait_for(resolve(case, MODES[self.path]), timeout=60))
        except Stop as error:
            reason = str(error)
            if reason == "unavailable":
                return self.respond(503, b'{"error":"unavailable"}')
            if reason in {"invalid_response", "missing_evidence", "wrong_record", "invalid_time"}:
                return self.respond(503, b'{"error":"source"}')
            return self.respond(422, b'{"error":"blocked"}')
        except TimeoutError:
            return self.respond(504, b'{"error":"timeout"}')
        except Exception:
            return self.respond(503, b'{"error":"unavailable"}')
        finally:
            self.server.busy.release()
        self.respond(200, json.dumps(result, ensure_ascii=False).encode())


class Viewer(ThreadingHTTPServer):
    def __init__(self):
        self.html = page()
        self.busy = Lock()
        super().__init__(("127.0.0.1", 0), Handler)
        self.authority = f"127.0.0.1:{self.server_port}"
        self.touch()

    def touch(self):
        self.last_activity = time.monotonic()

    def handle_error(self, request, client_address):
        pass  # Never write connection details to stderr.


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    parser = SafeParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    with Viewer() as server:
        url = "http://" + server.authority + "/"
        print(url, flush=True)
        if args.open:
            webbrowser.open_new_tab(url)
        server.timeout = 1
        try:
            while time.monotonic() - server.last_activity < 1800:
                server.handle_request()
        except KeyboardInterrupt:
            pass

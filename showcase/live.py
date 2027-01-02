"""Local demonstration. Requires --fictional and an explicit --budget-cents."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse
import json
import mimetypes
import re
import threading
import time
from .reader import Reader
from .allowance import MAX_CAP, RESERVE
from .public import Busy, Closed, Desk, Limit

DOCS = Path(__file__).resolve().parents[1] / "docs"
ASSETS = {"decision.html", "decision.js", "decision.css", "moon.svg", "voice/lines.json",
          "decision.json", "style.css", "ease.js"}


def make_server(read, port=0):
    lock = threading.Lock()
    desk = Desk(read, float("inf"))

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, status, raw=b"", mime="text/plain"):
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; "
                             "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            try:
                self.wfile.write(raw)
            except ConnectionError:
                pass  # Ending playback can close a media request early.

        def do_GET(self):
            if self.headers.get("Host") != host:
                return self.send(403)
            path = self.path.split("?")[0].removeprefix("/")
            if path == "":
                self.send_response(302)
                self.send_header("Location", "/decision.html#live")
                self.end_headers()
                return
            if path not in ASSETS and not re.fullmatch(r"voice/[a-f0-9]{64}\.mp3", path):
                return self.send(404)
            try:
                raw = (DOCS / path).read_bytes()
            except OSError:
                return self.send(404)
            mime = mimetypes.guess_type(path)[0] or "application/octet-stream"
            if path.endswith(".js"):
                mime = "application/javascript"
            self.send(200, raw, mime)

        def do_POST(self):
            if (self.path != "/turn" or self.headers.get("Host") != host or
                    self.headers.get("Origin") != "http://" + host or
                    self.headers.get_content_type() != "application/json"):
                return self.send(403)
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 1800:
                    return self.send(400)
                body = json.loads(self.rfile.read(size))
                if not isinstance(body, dict):
                    return self.send(400)
            except (ValueError, UnicodeError):
                return self.send(400)
            if not lock.acquire(blocking=False):
                return self.send(409)
            try:
                row = desk.run(body)
                if row is None:
                    return self.send(204)
            except Busy as busy:
                return self.send(429, json.dumps(busy.args[0]).encode(), "application/json")
            except Closed:
                return self.send(410)
            except Limit:
                return self.send(429)
            except ValueError:
                return self.send(400)
            except Exception:
                return self.send(503)
            finally:
                lock.release()
            self.send(200, json.dumps(row).encode(), "application/json")

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    host = "127.0.0.1:" + str(server.server_port)
    return server


def serve(reader, duration=600, port=0):
    with make_server(reader, port) as server:
        print(f"http://127.0.0.1:{server.server_port}/decision.html#live", flush=True)
        server.timeout = 1
        until = time.monotonic() + duration
        # A halted reader rejects further paid work. Let existing calls use
        # the remaining buttons, including End & clear, until timeout.
        while time.monotonic() < until:
            server.handle_request()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Local only. Sends fictional turns to Anthropic. "
                                     "Uses a paid API key for Claude Opus 5.6.")
    parser.add_argument("--fictional", action="store_true", required=True,
                        help="Use fictional English only. Starts the ten-minute rehearsal.")
    parser.add_argument("--budget-cents", type=int, required=True,
                        help="Explicit per-launch cap in US cents (1-200). Each read must first "
                             f"reserve US${RESERVE / 10_000_000:.3f}. A turn can need two reads.")
    args = parser.parse_args(argv)
    if not 1 <= args.budget_cents <= MAX_CAP // 100_000:
        parser.error("--budget-cents must be between 1 and 200")
    serve(Reader(limit=args.budget_cents * 100_000))


if __name__ == "__main__":
    main()

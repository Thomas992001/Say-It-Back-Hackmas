"""Dedicated public text demo. No account, file editor, admin or family API."""
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import os
import re
import threading
import time
from .allowance import Allowance, Closed, Limit
from .door import Call
from .reader import Reader

DOCS = Path(__file__).resolve().parents[1] / "docs"
LIFE, QUESTIONS, MAX_CALLS = 480, 12, 40
FILES = {"decision.html": "text/html; charset=utf-8", "decision.css": "text/css",
         "style.css": "text/css", "ease.js": "application/javascript",
         "decision.js": "application/javascript", "moon.svg": "image/svg+xml",
         "voice/lines.json": "application/json"}
FIELDS = {"ask": {"op","token","text"}, "start": {"op"}, "reveal": {"op","token","item"},
          "end": {"op","token"}, "confirm": {"op","token"}, "night": {"op","token"},
          "decline": {"op","token"}, "resolvePause": {"op","token","item"},
          "resolveKeep": {"op","token","item"}}


class Busy(Limit):
    """This question never reached the model. The previous buttons are void."""


class Desk:
    """Opaque, one-use turn handles. Never store an IP, name, cookie or transcript on disk."""
    def __init__(self, read, until, clock=time.time):
        self.read, self.until, self.clock = read, until, clock
        self.lock = threading.Lock()
        self.work = threading.BoundedSemaphore(3)
        self.current = {}
        self.starts, self.asks = deque(), deque()

    def sweep(self):
        with self.lock:
            now = self.clock()
            self.current = {k:v for k,v in self.current.items() if now < min(v[0], self.until)}

    def admit(self, queue, count):
        now = self.clock()
        while queue and queue[0] <= now-60:
            queue.popleft()
        if len(queue) >= count:
            raise Limit()
        queue.append(now)

    def read_turn(self, session, text, role):
        try:
            return self.read(session, text, role)
        except Limit:
            # No extra inference. Let an existing protection survive a refused
            # reservation in exactly the same way as an interrupted reading.
            raise RuntimeError("Reading unavailable.") from None

    def run(self, body):
        if not isinstance(body, dict) or type(body.get("op")) is not str:
            raise ValueError()
        op = body["op"]
        if set(body) != FIELDS.get(op):
            raise ValueError()
        if op == "ask":
            text = body["text"]
            if not isinstance(text, str) or not 1 <= len(text) <= 140 or not text.isprintable() or not text.strip():
                raise ValueError()
        if op in ("reveal","resolvePause","resolveKeep") and body["item"] not in ("glasses","scarf"):
            raise ValueError()
        self.sweep()
        with self.lock:
            now = self.clock()
            if now >= self.until:
                raise Closed()
            if op == "start":
                self.admit(self.starts, 24)
                if len(self.current) >= MAX_CALLS:
                    raise Limit()
                end, left, call = now + LIFE, QUESTIONS, Call()
            else:
                token = body["token"]
                if not isinstance(token, str) or token not in self.current:
                    raise Closed()
                end, left, call = self.current.pop(token)
                if op == "end":
                    return None
                if op == "ask":
                    if left <= 0:
                        raise Limit()
                    wait = 2
                    try:
                        self.admit(self.asks, 30)
                        if not self.work.acquire(blocking=False):
                            self.asks.pop()
                            raise Limit()
                    except Limit:
                        # Rotate even on a refused turn so an old reveal or
                        # restoration can never be replayed after editing.
                        call.preview = call.s.offer = call.s.turn = None
                        self.current[call.rotate()] = (end, left, call)
                        if len(self.asks) >= 30:
                            wait = max(1, min(60, int(61 - (now - self.asks[0]))))
                        row = call.s.row(text, "busy", "none", False,
                                         "The phone is busy. Your settings are unchanged.")
                        raise Busy(dict(row, token=call.token, remaining=left,
                                        retry=wait)) from None
                    left -= 1
        if op == "start":
            row = call.s.opening
        else:
            try:
                row, _, _ = call.dispatch(body, self.read_turn)
            finally:
                if op == "ask":
                    self.work.release()
        with self.lock:
            if self.clock() >= min(end, self.until):
                raise Closed()
            self.current[call.token] = (end, left, call)
            return dict(row, token=call.token, remaining=left)


def serve(host, port, desk):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def setup(self):
            super().setup()
            self.connection.settimeout(8)

        def respond(self, code, data=b"", mime="application/json"):
            self.send_response(code)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Permissions-Policy", "microphone=(), camera=(), geolocation=()")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; "
                             "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def do_GET(self):
            path = self.path.partition("?")[0].removeprefix("/") or "decision.html"
            mime = FILES.get(path)
            if re.fullmatch(r"voice/[a-f0-9]{64}\.mp3", path):
                mime = "audio/mpeg"
            if not mime or not (DOCS / path).is_file():
                return self.respond(404)
            data = (DOCS / path).read_bytes()
            if path == "decision.html":
                data = data.replace(b"__SPRITE_DEMO__", b"live")
            self.respond(200, data, mime)

        do_HEAD = do_GET

        def do_POST(self):
            if (self.path != "/turn" or self.headers.get("Origin") != "https://" + host
                    or self.headers.get_content_type() != "application/json"):
                return self.respond(403)
            try:
                n = int(self.headers.get("Content-Length","0"))
                if not 0 < n <= 1800:
                    return self.respond(400)
                body = json.loads(self.rfile.read(n))
            except (ValueError, OSError):
                return self.respond(400)
            try:
                row = desk.run(body)
            except Closed:
                return self.respond(410)
            except Busy as busy:
                return self.respond(429, json.dumps(busy.args[0]).encode())
            except Limit:
                return self.respond(429)
            except Exception:
                return self.respond(503)
            if row is None:
                return self.respond(204)
            return self.respond(200, json.dumps(row).encode())

    class Server(ThreadingHTTPServer):
        def handle_error(self, request, client_address):
            pass  # Do not log client metadata or model errors.

        def service_actions(self):
            desk.sweep()

    return Server(("0.0.0.0", port), Handler)


def main():
    budget = Allowance(os.environ["DEMO_ALLOWANCE"])
    host = os.environ["DEMO_HOST"]
    if not re.fullmatch(r"[a-z0-9-]+\.sprites\.app", host):
        raise ValueError("Missing public service host")
    read = Reader(sprite=True, budget=budget)
    desk = Desk(read, budget.totals()["end"])
    with serve(host, 8181, desk) as server:
        server.serve_forever(poll_interval=3)


if __name__ == "__main__":
    main()

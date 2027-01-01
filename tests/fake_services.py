"""Stand-ins for Deepgram and Claude, so the whole call can be tested with no key and no cost.

    python tests/fake_services.py 8799
"""
import io
import json
import math
import struct
import sys
import threading
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

state = {"transcript": "friday at ten", "confidence": 0.98, "notes": None, "down": False, "cut": False, "doors": [], "seen": [], "no_pinecone": False, "box": {}, "elsewhere": "", "role": "helper", "signed_in": True}
NOTHING = {"flag": "none", "question": "none", "days": [], "let_go": [], "times": [], "pickups": [], "loose": [],
           "drivers": [], "cancelled": False}


def beep(seconds: float = 0.6) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(16000)
        w.writeframes(b"".join(struct.pack("<h", int(2500 * math.sin(i / 8))) for i in range(int(16000 * seconds))))
    return out.getvalue()


class Fake(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path
        if "/gateway/box/" in path:
            path, files = "/" + path.split("/", 5)[5], state["box"]
            if state["down"]:
                return self.send(503, b"{}")
            if path.startswith("/2.0/folders/77/items"):
                rows = [{"type": "file", "id": f["id"], "etag": f["etag"], "name": name} for name, f in files.items()]
                return self.send(200, json.dumps({"entries": rows}).encode())
            file = next(f for f in files.values() if path == f"/2.0/files/{f['id']}/content")
            if state["elsewhere"]:
                self.send_response(302), self.send_header("Location", state["elsewhere"]), self.send_header("Content-Length", "0"), self.end_headers()
                return None
            return self.send(200, file["text"].encode(), "text/plain")
        if path.startswith("/organizations?"):
            return self.send(200 if self.headers.get("Authorization") == "Bearer good" else 401, b"{}")
        if path.startswith("/user_management/users/user_1/sessions"):
            return self.send(200, json.dumps({"data": [{"id": "session_1", "status": "active" if state["signed_in"] else "revoked"}]}).encode())
        if path.startswith("/user_management/organization_memberships"):
            return self.send(200, json.dumps({"data": [{"user_id": "user_1", "organization_id": "org_1", "status": "active", "role": {"slug": state["role"]}}]}).encode())
        # Fly's list of connectors, as a Sprite sees it
        doors = [{"provider": p, "gateway_base_url": f"http://{self.headers['Host']}/v1/gateway/{p}/{c}"} for p, c in state["doors"]]
        self.send(200, json.dumps({"connections": doors, "restricted": [], "available": []}).encode())

    def do_POST(self):
        through = self.path.startswith("/v1/gateway/")
        if through:                        # /v1/gateway/deepgram/conn_1/v2/speak becomes /v2/speak
            self.path = "/" + self.path.split("/", 5)[5]
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        key = "good" if through else (self.headers.get("Authorization") or "").removeprefix("Token ") or self.headers.get("x-api-key") or ""
        state["seen"].append({"path": self.path, "key": key, "kind": self.headers.get("Content-Type"), "body": body,
                              "sent": self.headers.get("Authorization") or self.headers.get("x-api-key") or ""})
        if state["down"]:
            return self.send(503, b"{}")
        if key == "bad":
            return self.send(401, b'{"type":"error","error":{"type":"authentication_error","message":"no"}}')
        if self.path.startswith("/v2/speak") and state["cut"]:      # promises more than it sends
            self.send_response(200)
            self.send_header("Content-Length", "99999")
            self.end_headers()
            return self.wfile.write(beep())
        if self.path.startswith("/v2/speak"):
            return self.send(402 if key == "broke" else 200, beep(), "audio/mpeg")
        if self.path.startswith("/v1/listen"):
            words = [{"word": w, "confidence": state["confidence"]} for w in state["transcript"].split()]
            return self.send(200, json.dumps({"results": {"channels": [{"alternatives": [
                {"transcript": state["transcript"], "confidence": state["confidence"], "words": words}]}]}}).encode())
        if self.path.startswith("/upload/files/"):                  # Box: a new file, or a new version
            about = json.loads(body.split(b"\r\n\r\n", 2)[1].split(b"\r\n")[0])
            text, number = body.split(b"text/plain\r\n\r\n", 1)[1].rsplit(b"\r\n--", 1)[0].decode(), self.path.split("/")[3]
            old = state["box"].get(about["name"])
            if (number == "content") == bool(old):
                return self.send(409, b"{}")
            if old and self.headers.get("If-Match") != old["etag"]:
                return self.send(412, b"{}")
            new = {"id": old["id"], "etag": str(int(old["etag"]) + 1), "text": text} if old else {"id": str(100 + len(state["box"])), "etag": "0", "text": text}
            state["box"][about["name"]] = new
            return self.send(201, json.dumps({"entries": [{"id": new["id"], "etag": new["etag"]}]}).encode())
        if self.path == "/user_management/authenticate":
            return self.send(200, json.dumps({"organization_id": "org_1", "access_token": "x.eyJzaWQiOiJzZXNzaW9uXzEifQ.x",
                                              "user": {"id": "user_1", "first_name": "Tom", "email_verified": True}}).encode())
        if self.path == "/user_management/sessions/revoke":
            return self.send(200, b"{}")
        if self.path == "/embed":                                  # words in common stand in for meaning
            if state["no_pinecone"]:
                return self.send(503, b"{}")
            rows = [{"values": [1.0 if w in i["text"].lower() else 0.01 for w in ("man", "photo", "fella", "picture", "arthur", "bed")]} for i in json.loads(body)["inputs"]]
            return self.send(200, json.dumps({"model": "multilingual-e5-large", "data": rows}).encode())
        if self.path.startswith("/v1/messages"):
            if key == "broke":
                return self.send(400, b'{"type":"error","error":{"type":"invalid_request_error","message":"Your credit balance is too low to access the Anthropic API."}}')
            said = json.loads(body)["messages"][0]["content"].rsplit("\n", 1)[-1].split(": ", 1)[1].lower()
            guess = {"days": [d.capitalize() for d in ("thursday", "friday") if d in said], "loose": ["10:00"] if "ten" in said else []}
            notes = NOTHING | (state["notes"] or guess)
            return self.send(200, json.dumps({"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-haiku-5-5",
                "stop_reason": "end_turn", "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1},
                "content": [{"type": "thinking", "thinking": "", "signature": "x"}, {"type": "text", "text": json.dumps(notes)}]}).encode())
        self.send(404, b"{}")

    def send(self, code, body, kind="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def run(port: int = 0) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", port), Fake)
    threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
    return server


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Fake).serve_forever()

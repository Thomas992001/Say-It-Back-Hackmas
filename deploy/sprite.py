"""Puts the phone on one private Sprite.

    deploy/with_fly.ps1 check            what the token may do, and which Sprites there are
    deploy/with_fly.ps1 create           makes the Sprite (one creation), then installs
    deploy/with_fly.ps1 install          sends this version again
    deploy/with_fly.ps1 status           is it up, private, and connected?
    deploy/with_fly.ps1 lock             no way out to the internet, except through the connectors
    deploy/with_fly.ps1 test             runs the project's tests on the Sprite
    deploy/with_fly.ps1 log              the phone's own output

It never makes the address public, and never deletes anything. The Fly token stays on this computer.
"""
from __future__ import annotations

import http.client
import io
import json
import os
import pathlib
import sys
import time
import urllib.parse
import zipfile

NAME = "say-it-back"
HOME = "/home/sprite/phone"
PROJECT = pathlib.Path(__file__).resolve().parent.parent
TOKEN = os.environ.get("SPRITES_TOKEN", "")
# Optional, and read from this computer when installing: the family's Box folder, and who may sign in with WorkOS.
# The WorkOS key itself is never sent from here. Put it on the Sprite with: python -m sayitback.keys WORKOS_API_KEY
MORE = {name: os.environ[name] for name in ("SAYITBACK_BOX_FOLDER", "SAYITBACK_PINECONE_INDEX", "WORKOS_CLIENT_ID", "WORKOS_ORG_ID") if os.environ.get(name)}
# Everything goes through Fly's connectors, except a Box download and WorkOS, which are only opened if they are used.
SHUT = {"rules": [{"domain": d, "action": "allow"} for d, used in (("*.boxcloud.com", "SAYITBACK_BOX_FOLDER"), ("api.workos.com", "WORKOS_CLIENT_ID")) if used in MORE]
        + [{"domain": "*", "action": "deny"}]}


class Refused(RuntimeError):
    def __init__(self, status: int, text: str):
        self.status = status
        super().__init__(f"Fly answered {status}: {text[:300]}")


def api(method: str, path: str, data=None, wait: int = 120, every: bool = False):
    raw = isinstance(data, bytes)
    c = http.client.HTTPSConnection("api.sprites.dev", timeout=wait)
    try:
        c.request(method, "/v1" + path, data if raw or data is None else json.dumps(data).encode(),
                  {"Authorization": f"Bearer {TOKEN}", "Sprites-Api-Version": "2026-12-01",
                   "Content-Type": "application/octet-stream" if raw else "application/json"})
        answer = c.getresponse()
        text = answer.read().decode("utf8", "replace").replace(TOKEN, "<token>")
    finally:
        c.close()
    if not 200 <= answer.status < 300:
        raise Refused(answer.status, text)
    lines = [json.loads(line) for line in text.splitlines() if line.strip()] if "\n{" in text.strip() else [json.loads(text or "{}")]
    for line in lines:                        # a 200 can still end in an error
        if line.get("type") == "error" or line.get("error"):
            raise Refused(answer.status, json.dumps(line))
    return lines if every else lines[-1]


def run(argv: list[str], seconds: int = 60, ok=(0,), user: str = "sprite", folder: str = "/home/sprite") -> str:
    done = api("POST", f"/sprites/{NAME}/exec", {"argv": argv, "user": user, "dir": folder, "stream": False,
                                                 "timeout_ms": seconds * 1000, "max_output_bytes": 200000}, seconds + 30)
    out = (done.get("stdout") or "") + (done.get("stderr") or "")
    if done.get("exit_status") not in ok:
        raise RuntimeError(f"{argv[0]} failed ({done.get('exit_status')}): {out[-1500:]}")
    return out


def sprite() -> dict:
    """The Sprite's own record, after checking that only the owner can open it."""
    info = api("GET", f"/sprites/{NAME}")
    door = info.get("url_settings") or {}
    if info.get("name") != NAME or door.get("auth") != "sprite" or door.get("private_access", "admins") != "admins":
        raise RuntimeError("The Sprite isn't private to its owner. Stopped before doing anything.")
    if any(s.get("exposure") == "public" for s in (info.get("services") or {}).values()):
        raise RuntimeError("One of the Sprite's services is public. Stopped before doing anything.")
    return info


def bundle() -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for folder, kinds in (("sayitback", (".py", ".md")), ("web", (".html", ".css", ".js", ".svg")), ("tests", (".py", ".json"))):
            for file in sorted((PROJECT / folder).glob("*")):
                if file.is_file() and file.suffix in kinds and not file.name.startswith(("live_", "spoken_", "keys.json")):
                    z.write(file, f"{folder}/{file.name}")
        z.write(PROJECT / "requirements.txt", "requirements.txt")
    data = out.getvalue()
    if TOKEN and TOKEN.encode() in data:
        raise RuntimeError("The token got into the bundle. Nothing sent.")
    return data


def install() -> None:
    host = urllib.parse.urlsplit(sprite()["url"]).hostname
    data = bundle()
    api("PUT", f"/sprites/{NAME}/fs/write?" + urllib.parse.urlencode({"path": "/home/sprite/phone.zip", "mode": "0644"}), data)
    print(f"Sent {len(data) // 1024} KB.")
    run(["sh", "-c", f"rm -rf {HOME}.new && mkdir -p {HOME}.new && python3 -m zipfile -e phone.zip {HOME}.new && "
                     f"rm -rf {HOME}.old && if [ -d {HOME} ]; then mv {HOME} {HOME}.old; fi && mv {HOME}.new {HOME} && rm phone.zip"])
    if "ready" not in run(["sh", "-c", "test -x venv/bin/python && venv/bin/python -c 'import anthropic; print(\"ready\")' || true"]):
        # Keep any existing egress restrictions, including on failed installs.
        run(["python3", "-m", "venv", "venv"], 90)
        run(["venv/bin/pip", "install", "-q", "-r", f"{HOME}/requirements.txt"], 180)
    print(run(["venv/bin/python", "-c", "import sys, anthropic; print('Python', sys.version.split()[0], 'anthropic', anthropic.__version__)"]).strip())
    api("PUT", f"/sprites/{NAME}/services/http", {
        "description": "Joan's phone. A private rehearsal with an invented family.",
        "endpoint": {"port": 8080, "protocol": "http"}, "restart": "always",
        "process": {"argv": ["/home/sprite/venv/bin/python", "-m", "sayitback.server"], "cwd": HOME, "env": {
            "PORT": "8080", "SAYITBACK_BIND": "0.0.0.0", "SAYITBACK_SKIP_PREWARM": "1", "SAYITBACK_HOST": host, "PYTHONUTF8": "1",
            "SAYITBACK_GATEWAY": "http://sprite.internal/v1/gateway/list", "SAYITBACK_CALLS": "/home/sprite/calls", **MORE}}})
    api("POST", f"/sprites/{NAME}/services/http/restart")
    for _ in range(20):
        time.sleep(1.5)
        service = api("GET", f"/sprites/{NAME}/services/http")
        if ((service.get("data") or service).get("runtime") or {}).get("ready"):
            break
    else:
        print("The phone hasn't started yet. See: deploy/with_fly.ps1 log")
    status()


def status() -> None:
    info = sprite()
    print("Address:", info["url"], "| private to:", info["url_settings"], "| state:", info.get("status"))
    print("Phone:", run(["curl", "-s", "-m", "10", "http://127.0.0.1:8080/api/status"], ok=(0, 7, 28)).strip())
    print("Ways out:", json.dumps(api("GET", f"/sprites/{NAME}/policy/network").get("rules")))


def check() -> None:
    me = api("GET", "/tokens/self")
    print("Token ends:", me.get("expires_at"), "| limits:", json.dumps(me.get("caveats")), "| created so far:", me.get("sprites_created"))
    for s in api("GET", "/sprites").get("sprites", []):
        print("Sprite:", s["name"], s.get("status"))


def create() -> None:
    made = api("POST", "/sprites", {"name": NAME, "config": {"max_cpus": 2, "max_ram_gb": 2, "auto_idle": "suspend"},
                                    "url_settings": {"auth": "sprite", "private_access": "admins"}}, 300)
    print("Made:", made.get("name"))
    install()


def lock() -> None:
    sprite()
    try:
        api("POST", f"/sprites/{NAME}/policy/network", SHUT)
    except Refused as error:                  # the first rules restart the Sprite, which can look like a failure
        if error.status != 503:
            raise
    for _ in range(10):
        time.sleep(2)
        try:
            if api("GET", f"/sprites/{NAME}/policy/network").get("rules") == SHUT["rules"]:
                break
        except Refused:
            pass
    print("Internet:", run(["sh", "-c", "curl -sS -m 8 -o /dev/null -w '%{http_code}' https://example.org 2>&1 || true"]).strip()[:120])
    status()


def test() -> None:
    print(run(["/home/sprite/venv/bin/python", "-m", "unittest", "discover", "-s", "tests"], 150, folder=HOME)[-400:])


def log() -> None:
    for line in api("GET", f"/sprites/{NAME}/services/http/logs?follow=false", every=True)[-40:]:
        print(json.dumps(line)[:300])


if __name__ == "__main__":
    commands = {f.__name__: f for f in (check, create, install, status, lock, test, log)}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        sys.exit(__doc__)
    if not TOKEN:
        sys.exit("No Fly token. Run deploy/save_fly_token.ps1 first.")
    try:
        commands[sys.argv[1]]()
    except (Refused, RuntimeError) as error:
        sys.exit(str(error))

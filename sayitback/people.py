"""Who may change what Joan hears.

It is asked again at the moment of saving, never remembered from when the page was opened.
Somebody can lose the right while they are still writing, and then nothing is saved.
In the rehearsal the family keeps its own list. With WorkOS, WorkOS says who you are and what you may do.
"""
from __future__ import annotations

import base64
import json
import os
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from . import keys

RIGHTS = ("keeper", "helper", "reader")      # everything and who else may; words and the week; nothing
ROLES = {"owner": "keeper", "admin": "keeper", "helper": "helper"}     # a WorkOS role that isn't here may only read
BASE = "https://api.workos.com"
CLIENT, ORG = os.environ.get("WORKOS_CLIENT_ID", ""), os.environ.get("WORKOS_ORG_ID", "")
HOME = os.environ.get("SAYITBACK_HOST", "").split(" ")[0]
STAY = 3600
_lock = threading.Lock()
_waiting: dict[str, float] = {}              # sign-ins that were started here
_inside: dict[str, dict] = {}


class NotAllowed(PermissionError):
    pass


def need(plan: dict, name: str, right: str, keeper: bool = False) -> None:
    plan["people"][name] = right
    if right == "reader" or keeper and right != "keeper":
        raise NotAllowed(f"{name} can't change {'who may write here' if keeper else 'what Joan hears'}. Nothing was saved.")


def check(plan: dict, body: dict, pass_: str = "", keeper: bool = False) -> str:
    """The name of the person saving, if they may, at this moment."""
    if on():
        name, right = look(pass_)
    else:
        name = str(body.get("as") or plan["family"][0])
        right = plan["people"].get(name, "reader")
        if name not in plan["people"]:
            raise NotAllowed("I don't know who is writing. Nothing was saved.")
    need(plan, name, right, keeper)
    return name


def allow(plan: dict, name: str, right: str) -> None:
    if on():
        raise ValueError("Change this in WorkOS. It counts from the next time someone saves.")
    if name not in plan["people"] or right not in ("helper", "reader") or name == plan["family"][0]:
        raise ValueError("That can't be changed here.")
    plan["people"][name] = right


# --- WorkOS --------------------------------------------------------------------
def on() -> bool:
    return bool(CLIENT and ORG and HOME and keys.get("WORKOS_API_KEY"))


def _ask(path: str, data: dict | None = None) -> dict:
    request = urllib.request.Request(BASE + path, json.dumps(data).encode() if data else None,
                                     {"Authorization": "Bearer " + keys.get("WORKOS_API_KEY"), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=8) as answer:
            return json.loads(answer.read() or b"{}")
    except (OSError, ValueError):
        raise NotAllowed("WorkOS didn't answer, so I can't tell who is writing. Nothing was saved.") from None


def attempt(key: str) -> None:
    """Asks for one organisation with a new key, before it is kept."""
    try:
        urllib.request.urlopen(urllib.request.Request(BASE + "/organizations?limit=1", headers={"Authorization": "Bearer " + key}), timeout=8).close()
    except urllib.error.HTTPError as error:
        if error.code in (401, 403):
            raise keys.KeyRefused from None
        raise


def door() -> tuple[str, str]:
    """Where to sign in, and the word this browser must bring back."""
    state = secrets.token_urlsafe(24)
    with _lock:
        now = time.time()
        for old in [s for s, until in _waiting.items() if until < now] + list(_waiting)[:-200]:
            _waiting.pop(old, None)
        _waiting[state] = now + 600
    return BASE + "/user_management/authorize?" + urllib.parse.urlencode({
        "client_id": CLIENT, "redirect_uri": f"https://{HOME}/auth/callback", "provider": "authkit",
        "organization_id": ORG, "response_type": "code", "state": state}), state


def enter(code: str, state: str, brought: str) -> str:
    """Ends a sign-in. Gives the pass this browser keeps."""
    with _lock:
        known = _waiting.pop(state, 0)
    if not state or state != brought or known < time.time() or not 0 < len(code) < 4096:
        raise NotAllowed("That sign-in wasn't started here. Try again.")
    answer = _ask("/user_management/authenticate", {"client_id": CLIENT, "client_secret": keys.get("WORKOS_API_KEY"),
                                                    "grant_type": "authorization_code", "code": code})
    user = answer.get("user") or {}
    if answer.get("organization_id") != ORG or user.get("email_verified") is not True or answer.get("impersonator") \
            or not re.fullmatch(r"user_\w+", str(user.get("id"))):
        raise NotAllowed("This isn't someone in Joan's family.")
    try:                                     # straight from WorkOS over its own connection, so only the session's name is read
        part = answer["access_token"].split(".")[1]
        session = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))["sid"]
    except (KeyError, IndexError, ValueError):
        raise NotAllowed("WorkOS didn't say which sign-in this is.") from None
    pass_ = secrets.token_urlsafe(32)
    with _lock:
        for old in [p for p, who in _inside.items() if who["until"] < time.time()]:
            _inside.pop(old)
        _inside[pass_] = {"user": user["id"], "session": session, "until": time.time() + STAY,
                          "name": re.sub(r"[^\w' -]", "", str(user.get("first_name") or ""))[:30] or "Someone in the family"}
    return pass_


def leave(pass_: str) -> None:
    with _lock:
        who = _inside.pop(pass_, None)
    if who:
        try:
            _ask("/user_management/sessions/revoke", {"session_id": who["session"]})
        except NotAllowed:
            pass                             # already out of here, whatever WorkOS says


def look(pass_: str) -> tuple[str, str]:
    """Who this is, and what they may do now. Both are asked of WorkOS each time."""
    with _lock:
        who = _inside.get(pass_)
    if not who or who["until"] < time.time():
        raise NotAllowed("Sign in first. Nothing was saved.")
    sessions = _ask(f"/user_management/users/{who['user']}/sessions?limit=100").get("data") or []
    if not any(s.get("id") == who["session"] and s.get("status") == "active" for s in sessions):
        raise NotAllowed("You have been signed out. Nothing was saved.")
    found = _ask(f"/user_management/organization_memberships?organization_id={ORG}&user_id={who['user']}").get("data") or []
    roles = [(m.get("role") or {}).get("slug") for m in found
             if m.get("status") == "active" and m.get("user_id") == who["user"] and m.get("organization_id") == ORG]
    return who["name"], ROLES.get(roles[0], "reader") if len(roles) == 1 else "reader"

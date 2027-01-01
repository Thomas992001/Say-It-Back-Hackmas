"""On a Sprite, Fly keeps the keys.

A connector lets this one Sprite use Deepgram and Claude through an address
inside Fly, which adds the key on the way out. So there is no key here to steal,
and turning the connector off in Fly cuts the phone off at once.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.request

LIST = os.environ.get("SAYITBACK_GATEWAY", "")      # on a Sprite: http://sprite.internal/v1/gateway/list
FRESH_FOR = 20                                      # seconds, so a connector that is switched off is noticed
_lock = threading.Lock()
_seen: dict = {"at": -FRESH_FOR, "doors": {}}


def on() -> bool:
    return bool(LIST)


def _look() -> dict[str, str]:
    root = LIST.rsplit("/", 1)[0]                   # only addresses under the gateway itself are believed
    with urllib.request.urlopen(LIST, timeout=5) as answer:
        connections = json.loads(answer.read()).get("connections") or []
    doors: dict[str, str] = {}
    twice = set()
    for item in connections:
        address = str(item.get("gateway_base_url") or "").rstrip("/")
        match = re.fullmatch(re.escape(root) + r"/([a-z0-9_-]+)(/[A-Za-z0-9_.~-]+)?", address)
        if match and ".." not in address:
            twice |= {match[1]} & set(doors)
            doors[match[1]] = address
    return {name: address for name, address in doors.items() if name not in twice}   # two accounts: don't guess


def door(name: str) -> str:
    """The address for "deepgram" or "anthropic", or nothing if this Sprite may not use it."""
    with _lock:
        if time.monotonic() - _seen["at"] >= FRESH_FOR:
            try:
                _seen["doors"] = _look()
            except (OSError, ValueError, AttributeError, TypeError):
                _seen["doors"] = {}
            _seen["at"] = time.monotonic()
        return _seen["doors"].get(name, "")

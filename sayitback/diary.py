"""Keeps each call on disk, so a call outlives the program that was running it.

A Sprite sleeps when nobody is talking, and can start again from cold. What is kept is
only what was said and what the listener noted; the call itself is worked out again
from that by the same code. Off unless SAYITBACK_CALLS names a folder.
"""
from __future__ import annotations

import json
import os
import pathlib
import re

from .call import Call
from .listen import Heard

# Each independent demo has its own series. A related tab must also stop on its next turn.
_stops = {}


def sync(call, publish=False):
    if not call.series:
        return
    file = _file(call.series)
    if file is not None:
        file = file.with_suffix(".stops")
        known = set(json.loads(file.read_text("utf8"))) if file.is_file() else set()
    else:
        known = _stops.get(call.series, set())
    call.stop(known)
    if publish and call.stopped - known:
        if file is not None:
            file.parent.mkdir(parents=True, exist_ok=True)
            part = file.with_suffix(".staging")
            part.write_text(json.dumps(sorted(call.stopped)), "utf8")
            part.replace(file)
        else:
            _stops[call.series] = call.stopped.copy()


FOLDER = os.environ.get("SAYITBACK_CALLS", "")
KEEP = 200


def _file(call_id: str) -> pathlib.Path | None:
    return pathlib.Path(FOLDER) / f"{call_id}.json" if FOLDER and re.fullmatch(r"[\w-]{16}", call_id) else None


def write(call_id: str, call: Call) -> None:
    file = _file(call_id)
    if file is None:
        return
    file.parent.mkdir(parents=True, exist_ok=True)
    part = file.with_suffix(".part")
    part.write_text(json.dumps({"kind": call.kind, "events": call.events, "plan": call.plan, "next": call.next_plan, "nights": call.nights,
                                 "series": call.series, "stopped": sorted(call.stopped),
                                 "taught": {i: [t["taught"], t.get("taught_id")] for i,t in enumerate(call.turns) if "taught" in t}}), "utf8")
    part.replace(file)
    for old in sorted(file.parent.glob("*.json"), key=lambda f: f.stat().st_mtime)[:-KEEP]:
        old.unlink(missing_ok=True)


def read(call_id: str) -> Call | None:
    file = _file(call_id)
    if file is None or not file.is_file():
        return None
    try:
        kept = json.loads(file.read_text("utf8"))
        call = Call(kept["plan"], kept["kind"], kept["next"], kept["nights"])
        call.series = kept.get("series", call_id)
        for event in kept["events"]:
            call.stopped = set(event.get("stopped", []))
            if event["said"] is None:
                call.silence()
            else:
                call.hear(event["said"], Heard(**event["notes"]) if event["notes"] else None, event["unsure"])
        call.next_plan = kept["next"]
        for i, (words, edition) in kept.get("taught", {}).items():
            call.turns[int(i)].update(taught=words, taught_id=edition)
        call.stop(kept.get("stopped", []))
        sync(call)
        return call
    except (ValueError, KeyError, TypeError, RuntimeError):
        return None

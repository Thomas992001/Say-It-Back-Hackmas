"""Keeps each call on disk, so a call outlives the program that was running it.

A Sprite sleeps when nobody is talking, and can start again from cold. What is kept is
only what was said and what the listener noted; the call itself is worked out again
from that by the same code. Off unless SAYITBACK_CALLS names a folder.
"""
from __future__ import annotations

import copy
import json
import os
import pathlib
import re
import weakref

from .call import Call
from .listen import Heard


class _Book(dict):
    """The in-memory book lives only as long as at least one related call."""


_stops = weakref.WeakValueDictionary()


def sync(call):
    """Read the latest family decisions under the series lock, leaving the live call's plan frozen."""
    if not call.series:
        return
    file = _file(call.series)
    if file is not None:
        file = file.with_suffix(".stops")
        if not file.is_file():
            return
        index = json.loads(file.read_text("utf8"))
        if isinstance(index, list):  # older diaries only shared the withdrawn editions
            call.stop(index)
            return
        latest = _file(index["latest"])
        if latest is None or not latest.is_file():
            raise ValueError("The latest family book is missing. Start a fresh rehearsal.")
        state = json.loads(latest.read_text("utf8"))
        if state.get("series") != call.series:
            raise ValueError("The family book doesn't belong to this rehearsal.")
    else:
        call._book = _stops.setdefault(call.series, _Book())
        if not call._book:
            return
        state = copy.deepcopy(call._book)
    call.next_plan = state["next"]
    call.pending = state.get("pending", {})
    call.stop(state["stopped"])


FOLDER = os.environ.get("SAYITBACK_CALLS", "")
KEEP = 200


def _file(call_id: str) -> pathlib.Path | None:
    return pathlib.Path(FOLDER) / f"{call_id}.json" if FOLDER and re.fullmatch(r"[\w-]{16}", call_id) else None


def write(call_id: str, call: Call) -> None:
    file = _file(call_id)
    state = {"next": call.next_plan, "pending": call.pending, "stopped": sorted(call.stopped)}
    if file is None:
        if call.series:
            call._book = _stops.setdefault(call.series, _Book())
            call._book.update(copy.deepcopy(state))
        return
    file.parent.mkdir(parents=True, exist_ok=True)
    part = file.with_suffix(".part")
    part.write_text(json.dumps({**state, "kind": call.kind, "events": call.events, "plan": call.plan, "nights": call.nights,
                                 "series": call.series,
                                 "reviews": {i: t["review"] for i,t in enumerate(call.turns) if "review" in t},
                                 "taught": {i: [t["taught"], t.get("taught_id")] for i,t in enumerate(call.turns) if "taught" in t}}), "utf8")
    part.replace(file)
    # Only an opaque pointer outside the existing, bounded call records. No words in the index.
    index = _file(call.series).with_suffix(".stops")
    part = index.with_suffix(".staging")
    part.write_text(json.dumps({"latest": call_id}), "utf8")
    part.replace(index)
    for old in sorted(file.parent.glob("*.json"), key=lambda f: f.stat().st_mtime)[:-KEEP]:
        old.unlink(missing_ok=True)


def read(call_id: str) -> Call | None:
    file = _file(call_id)
    if file is None or not file.is_file():
        return None
    try:
        kept = json.loads(file.read_text("utf8"))
        # Reconstruct the conversation before loading any later approval. A new
        # edition may deliberately use the very same words as the paused one.
        call = Call(kept["plan"], kept["kind"], copy.deepcopy(kept["plan"]), kept["nights"])
        call.series = kept.get("series", call_id)
        for event in kept["events"]:
            call.stopped = set(event.get("stopped", []))
            if event["said"] is None:
                call.silence()
            else:
                call.hear(event["said"], Heard(**event["notes"]) if event["notes"] else None, event["unsure"],
                          replay_closed=event.get("closed_review"))
        call.next_plan = kept["next"]
        for i, review in kept.get("reviews", {}).items():
            call.turns[int(i)]["review"] = review
        for i, (words, edition) in kept.get("taught", {}).items():
            call.turns[int(i)].update(taught=words, taught_id=edition)
            call.pending.pop(call.turns[int(i)].get("review"), None)
        call.pending = kept.get("pending", call.pending)
        call.stop(kept.get("stopped", []))
        sync(call)
        return call
    except (ValueError, KeyError, TypeError, RuntimeError):
        return None

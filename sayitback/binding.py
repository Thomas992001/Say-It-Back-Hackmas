"""Resolve a listener's event reference against the call, never against model prose."""
from __future__ import annotations
from .listen import Heard

# Properties that the plan is able to answer. A ride belongs only to the clinic.
_GROUP = {"day": "visit", "time": "visit", "place": "visit", "previous_day": "visit",
          "ready": "visit", "missed": "visit", "pickup": "ride", "driver": "ride",
          "lunch": "lunch", "cat": "cat", "carer": "carer"}
_FACT = {
    "visit": {"day": "day", "time": "time", "place": "place", "previous": "previous_day"},
    "ride": {"person": "driver", "time": "pickup", "day": "pickup"},
    "lunch": dict.fromkeys(("day", "time", "person", "place"), "lunch"),
    "carer": dict.fromkeys(("day", "time", "person", "place"), "carer"),
    "cat": dict.fromkeys(("day", "person"), "cat"),
}


def _subjects(turn):
    if turn.get("by") or turn.get("unknown") or turn.get("woke") or turn.get("disputed"):
        return set()
    topic = turn.get("topic", "")
    if topic.startswith("order:"):
        return set(topic.split(":")[1:]) & _FACT.keys()
    return {_GROUP[topic]} if topic in _GROUP else set()


def bind(heard: Heard, turns: list[dict], explicit: set[str]) -> str:
    """Narrowly accept a subject plus supported property, or decline an unsafe inference."""
    if not heard.detail or heard.same or heard.flag or heard.relation in ("reject","repeat"):
        return ""
    if heard.detail in ("absent", "ambiguous"):
        return "other" if heard.question in _GROUP or heard.question == "unsupported" else ""
    target = _GROUP.get(heard.question)
    if not target or not turns:
        return ""
    if heard.anchor:
        if not 1 <= heard.anchor <= min(3, len(turns)):
            return "other"
        prior = _subjects(turns[-heard.anchor])
        if not prior:
            return ""
        if target not in prior:
            # A question about the same hospital trip may switch between pickup and check-in.
            if target not in {"ride","visit"} or not prior <= {"ride","visit"}:
                return ""
        if explicit and explicit != {target}:
            return ""
    elif not (heard.repair and explicit == {target}):
        return ""
    return _FACT[target].get(heard.detail, "other")

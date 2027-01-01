"""One-turn clarification for incomplete self-corrections on a night call."""
from __future__ import annotations

import re

from .family import DAYS
from .listen import DAY, find_days

_PICKUP = "clarify:pickup"
_VISITOR = "clarify:visitor:"
_PLAN_TOPICS = {"day", "time", "place", "pickup", "driver", "interval", "carer", "cat", "lunch"}
_DATE = rf"(?:{DAY}|today|tomorrow|(?:the )?day after tomorrow)"
_REPAIR = r"(?:no )?(?:sorry(?: i meant?)?|i meant?|or rather|actually)"

# Match the whole turn. In particular, never rewrite 'left' in a direction,
# a symptom, or a statement about something the caller left behind.
_LIFT_FRAGMENT = re.compile(
    r"(?:(?:and |so )?(?P<when>(?:what time|when)(?:'s| is| was)? "
    r"(?:(?:my|the) )?(?:(?:hospital|eye|clinic) )?(?:appointment|clinic|eye test|hospital visit)) )?"
    rf"{_REPAIR} my left(?: please)?")

# A pronoun and an ordinary announcement of a visit are not a question.
# Require an incomplete first-person date, a repair and an unresolved place.
_ARRIVAL = re.compile(
    rf"(?:and |so )?(?:i'm|i am|i'll|i) {_DATE} {_REPAIR} "
    r"(?:(?:he|she)(?:'s| is)|they(?:'re| are)) (?:coming|calling) (?:round|around|over)"
    r"(?: to(?: my(?: (?P<tail>[a-z]{1,4}))?)?)?(?: then)?")
_CLEAR_NOUN = set("""
home flat room door gate bed shop work club ward farm hall car van yard road lane
mum mom mam dad papa gran nan aunt son sons kid kids girl boy sis wife mate pal
arm arms leg legs back hand head eye eyes face ear ears jaw side foot feet knee
neck hip pain aid bank card cash pin no not help
""".split())
_TIMING_FOLLOWUP = re.compile(
    r"(?:and |so )?(?:what time|when|which day)"
    r"(?: (?:would|will|does|did|was|is|she|he|they|it|that|do|doing|be|then|again)){0,6}")

_YES = r"(?:yes|yeah|yep|aye)"
_RIGHT = r"(?:that(?:'s| is) (?:right|correct|it|what i meant)|exactly)"
_POLITE = r"(?: please| thanks| thank you)?"
# A Scottish "aye" may arrive as "I". The pronoun alone never counts.
# Accept a hesitation only when followed by an entire, explicit confirmation.
_ACCEPT = re.compile(rf"(?:{_YES}(?: {_RIGHT})?|(?:(?:ah|oh|uh|um|i) )?{_RIGHT}){_POLITE}")
_DECLINE = re.compile(
    rf"(?:(?:oh |actually )?(?:no|nope|nah)|(?:no )?(?:not that|not (?:my|the) lift|"
    rf"that(?:'s| is) (?:wrong|not right|not what i meant)|i (?:didn't|don't) mean (?:that|my lift))"
    rf"|maybe|i don't know|(?:i'm )?not sure){_POLITE}")


def prompt(topic: str) -> str:
    """Only a fixed question and a validated weekday may be spoken."""
    if topic == _PICKUP:
        return "Do you mean what time you're being picked up?"
    day = topic.removeprefix(_VISITOR)
    if topic.startswith(_VISITOR) and day in DAYS:
        return f"Are you asking who's coming to your home on {day}?"
    return ""


def _available(topic, plan):
    if topic == _PICKUP:
        visit = plan.get("visit", {})
        return visit.get("day") in DAYS and bool(visit.get("driver") and visit.get("pickup"))
    day = topic.removeprefix(_VISITOR)
    carer = plan.get("carer", {})
    return (day in DAYS and carer.get("day") == day and bool(carer.get("who") and carer.get("time"))
            and all(plan.get(k, {}).get("day") in DAYS and plan[k]["day"] != day
                    for k in ("visit", "cat", "lunch")))


def _words(text):
    return re.sub(r"[\s,.?!…–—]+", " ", text.lower().replace("’", "'")).strip()


def _recent_plan(turns):
    # An unanswered timing follow-up can preserve the conversation's subject
    # area for one turn. It cannot supply the date, person or answer.
    last = turns[-1] if turns else {}
    if last.get("unknown") and len(turns) > 1 and not (last.get("woke") or last.get("by") or last.get("unsure")):
        words = re.sub(r"'(?:d|ll|s)\b", "", _words(last.get("said", "")))
        if _TIMING_FOLLOWUP.fullmatch(words):
            last = turns[-2]
    if any(last.get(k) for k in ("by", "unknown", "unsure", "woke")):
        return ""
    return last.get("topic", "")


def _unclear_destination(tail, plan):
    if not tail:
        return True
    people = [*plan.get("family", ()), *plan.get("people", ()), plan.get("visit", {}).get("driver", "")]
    people.extend(plan.get(k, {}).get("who", "") for k in ("carer", "lunch", "cat"))
    people.extend(a.get("about", "") for a in plan.get("answers", ()))
    return tail not in _CLEAR_NOUN and not any(tail in name.lower().split() for name in people if name)


def route(text: str, turns: list[dict], plan: dict, now) -> str:
    """Return a prompt, a confirmed topic, 'other' on refusal, or '' to pass through.

    The caller handles alarms and verified family answers first. This function
    stores no state and accepts an answer only to the immediately preceding prompt.
    """
    words = _words(text)
    previous = turns[-1] if turns else {}
    pending = previous.get("topic", "")
    if prompt(pending) and not previous.get("by"):
        if _DECLINE.fullmatch(words):
            return "other"
        dated = re.fullmatch(rf"(?P<answer>{_YES}|no) (?:on )?{_DATE}{_POLITE}", words)
        if dated:
            day = find_days(words, now)[0][2]
            target = plan.get("visit", {}).get("day") if pending == _PICKUP else pending.removeprefix(_VISITOR)
            if dated["answer"] == "no" or day != target:
                return "other"
        if dated or _ACCEPT.fullmatch(words):
            if any(previous.get(k) for k in ("unknown", "unsure", "woke")) or not _available(pending, plan):
                return "other"
            return "pickup" if pending == _PICKUP else "carer"
        return ""  # A new question belongs to the usual listener.

    lift = _LIFT_FRAGMENT.fullmatch(words)
    timed_visit = _recent_plan(turns) == "day" and re.search(
        r"\b(?:what time|when|which time)\b", previous.get("said", "").lower())
    if lift and (lift["when"] or _recent_plan(turns) == "time" or timed_visit):
        return _PICKUP if _available(_PICKUP, plan) else ""
    arrival = _ARRIVAL.fullmatch(words)
    if arrival and _recent_plan(turns) in _PLAN_TOPICS and _unclear_destination(arrival["tail"], plan):
        dates = find_days(words, now)
        if len(dates) == 1:
            topic = _VISITOR + dates[0][2]
            return topic if _available(topic, plan) else ""
    return ""

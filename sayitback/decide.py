"""Compares what someone seems to believe with the plan, in plain code."""
from __future__ import annotations

from dataclasses import dataclass, field, replace

from .listen import AT_VISIT, Heard


@dataclass
class Verdict:
    label: str                 # right, partial, wrong, unclear, question, urgent, scam, medical, wont_go
    wrong_about: str = ""      # day, time, driver, cancelled
    their_word: str = ""       # the wrong thing, as they gave it
    got: list[str] = field(default_factory=list)   # what they had right: day, time
    pickup_only: bool = False  # knows the ride time, still needs to give the visit time


def objects(rules: Heard, visit: dict, already: set[str] | None = None) -> bool:
    """Whether the word rules heard a mistake that a model's notes left out.

    The rules can't always tell whose Wednesday it is in a long answer. So once they
    have heard the right day too, only a wrong time, driver or cancellation counts.
    """
    if visit["day"] in rules.days:
        rules = replace(rules, days=[visit["day"]])
    return judge(rules, visit, already).label == "wrong"


def settle_times(notes: Heard, rules: Heard) -> Heard:
    """A bare "Friday, quarter past nine" doesn't say what happens then. Models like to guess; the word rules don't."""
    named = AT_VISIT.search(rules.said.lower())      # "quarter past nine, that's when I'm to be at the clinic" does say
    unsaid = [] if named else [t for t in notes.times if t in rules.loose and t not in rules.times]
    collected = [t for t in notes.times if t in notes.pickups]
    return replace(notes, times=[t for t in notes.times if t not in unsaid + collected],
                   loose=list(dict.fromkeys(notes.loose + unsaid)))


def judge(heard: Heard, visit: dict, already: set[str] | None = None) -> Verdict:
    """`already` holds what they said back correctly earlier in the same call."""
    already = already or set()
    if heard.flag:
        return Verdict(heard.flag)

    got = []
    if visit["day"] in heard.days:
        got.append("day")
    # Only a visit time can fill the appointment slot. A bare pickup is
    # worth clarifying, even if an earlier turn supplied a different time.
    if visit["time"] in heard.times or (visit["time"] != visit["pickup"] and visit["time"] in heard.loose):
        got.append("time")

    wrong_days = [d for d in heard.days if d != visit["day"]]
    if visit["day"] in heard.let_go and not heard.days:
        wrong_days = [visit["old_day"]]
    if wrong_days and not heard.question:
        return Verdict("wrong", "day", wrong_days[-1], got)
    if heard.question:
        return Verdict("question", their_word=wrong_days[-1] if wrong_days else "")
    called_off = visit["day"] in heard.off_days or (
        heard.cancelled and not (got and (heard.let_go or heard.off_days)))
    if called_off:
        return Verdict("wrong", "cancelled", got=[])
    wrong_drivers = [d for d in heard.drivers if d != visit["driver"]]
    if wrong_drivers and visit["driver"] not in heard.drivers:
        return Verdict("wrong", "driver", wrong_drivers[-1], got)
    wrong_times = ([t for t in heard.times if t not in (visit["time"], visit.get("part"))]
                   + [t for t in heard.loose if t not in (visit["time"], visit["pickup"], visit.get("part"))]
                   + [t for t in heard.pickups if t != visit["pickup"]])
    if wrong_times:
        return Verdict("wrong", "time", wrong_times[-1], [g for g in got if g != "time"])

    have = already | set(got)
    if "time" not in got and visit["pickup"] in heard.pickups + heard.loose:
        return Verdict("partial" if "day" in have else "unclear", got=got, pickup_only=True)
    if {"day", "time"} <= have:
        return Verdict("right", got=got)
    if "day" in have and got:
        return Verdict("partial", got=got)
    return Verdict("unclear", got=got)

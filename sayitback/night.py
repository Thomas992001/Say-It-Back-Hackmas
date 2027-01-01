"""The night: what she hears when she presses the button, and what is worth waking her family for.

Every answer is short, true, and the same however often she asks. None of them tests her,
and none says she has asked before. Two people wake up for three things only: she is hurt or
in danger, she is about to go out, or she asks for them.
"""
from __future__ import annotations

import datetime as dt
import re

from . import clarify
from .family import DAYS, NIGHT_AT, spoken_time
from .match import choose

REST = "It's still the middle of the night. There's nothing to do now."
STEPS = [0, 15, 30, 55, *range(60, 110, 5)]      # minutes after the first press, for the rehearsal's own clock
FACTS = {"clarify:declined", "clarify:pickup", *("clarify:visitor:" + day for day in DAYS), "previous_day", "interval", "day", "missed", "ready", "time", "driver", "pickup", "place", "now"}      # the plan, or the clock, always answers these
WEEKLY = {"carer", "lunch", "cat", "thanks", "bother"}      # and these, unless Claude picks an answer the family wrote for just that
ABOUT = {"day": "about the hospital", "time": "about the hospital", "place": "about the hospital", "missed": "about the hospital",
         "ready": "about the hospital", "driver": "about her lift", "pickup": "about her lift", "home": "about her lift",
         "now": "what day or time it was", "where": "where she was", "go_home": "to go home", "ring": "for you",
         "carer": "about Priya", "lunch": "about the lunch", "cat": "about the cat"}


def clock_at(presses: int, nights: int = 0) -> dt.datetime:
    return NIGHT_AT + dt.timedelta(days=nights, minutes=STEPS[min(presses, len(STEPS) - 1)])


def spoken_now(now: dt.datetime) -> str:
    return spoken_time(f"{now.hour}:{now.minute:02d}")


def written(plan: dict, said: str, same: int = 0, alone: bool = True) -> dict | None:
    """Use the same checks with and without the model. Its suggestion is one-based."""
    return choose(plan.get("answers", ()), said, same)


def unsure(call, said: str) -> list[str]:
    """Claude didn't answer and the word rules don't know. She is told how to get help, not something that may not fit."""
    call.tell("soon", f"{call.plan['person']} said something I couldn't make out, at {spoken_now(call.now)}: {said}")
    return [f"I didn't catch all of that, {call.plan['person']}.", f"If something is wrong, contact {call.first_contact} directly."]


def for_another(call, said: str) -> bool:
    """She wants someone rung, but not one of her own family who could come."""
    near = [n.lower() for n in call.plan["family"]] + ["daughter", "grandson", "someone", "somebody", "family"]
    return not any(re.search(rf"\b{n}\b", said.lower()) for n in near)


def alarm(call, flag: str, said: str) -> list[str]:
    """The two reasons, besides being hurt, to wake someone."""
    name, contact, at = call.plan["person"], call.first_contact, spoken_now(call.now)
    if flag == "ring":
        call.tell("now", f"{name} is asking for you, at {at}. She said: {said} Ring her now.")
        return [f"All right, {name}.", f"This practice phone can’t call {contact}."]
    if re.search(r"\b(?:halfway (?:down|along|across|up|to)|on (?:the |my )?(?:street|pavement|road)|"
                 r"(?:already |just )?left (?:the |my )?(?:house|flat|building|home)|walking (?:down|along|across) (?:the |my )?(?:street|road)|"
                 r"stepping (?:out )?onto|i(?:'m| am) (?:already )?outside)\b", said.lower().replace("’", "'")):
        call.tell("now", f"{name} may already be outside, at {at}. She said: {said} Ring her now.")
        return [f"Thank you for telling me, {name}.", f"This practice phone can’t call {contact}."]
    call.tell("now", f"{name} may be about to go out, at {at}. She said: {said} Ring her now.")
    return [f"Not now, {name}. It's the middle of the night, and it's dark outside.",
            f"{call.visit['driver']} is coming {'later, at ' + spoken_time(call.visit['pickup']) + ' in the ' + call.visit.get('pickup_part', 'morning') if call.is_today(call.visit['day']) else 'on ' + call.visit['day'] + ', not tonight'}.",
            f"Please stay indoors. This practice phone can’t call {contact}."]


def answer(call, topic: str) -> list[str] | None:
    """The reply to one kind of night question, or nothing if the plan answers it the usual way."""
    name, contact = call.plan["person"], call.first_contact
    visit = f"The hospital is {call.on_when}."
    ask = f"You can practise asking for {contact}. This phone can’t call her."
    if topic == "clarify:declined":
        return ["All right. What would you like to ask?"]
    if topic.startswith("clarify:"):
        return [clarify.prompt(topic)]
    if topic == "now":
        return [f"It's {DAYS[call.now.weekday()]}.", f"It's {spoken_now(call.now)} in the morning.", visit]
    if topic == "ready":
        return [f"Not now, {name}.", visit, REST]
    if topic == "missed":
        return [f"You haven't missed it, {name}.", visit, REST]
    if topic == "where":
        call.tell("soon", f"{name} asked where she was, at {spoken_now(call.now)}. If she isn't usually confused, ring her when you see this.")
        return [f"You're at home, {name}.", REST, ask]
    if topic == "go_home":
        return [f"You don't have to go anywhere tonight, {name}.", REST, ask]
    if topic == "worry":
        return [f"You're at home, {name}.", "You can press this button any time.", ask]
    if topic == "bother":
        return [f"You can ask me as often as you like, {name}.", visit, REST]
    if topic == "thanks":
        return [f"Good night, {name}.", "Ask me again any time."]
    if topic == "who":
        return ["I'm the family's computer helper.", f"{contact} set me up, so you can ask me things in the night."]
    return None


def note(call) -> str:
    """One paragraph for the morning."""
    turns, name = call.turns, call.plan["person"]
    if not turns:
        return ""
    times = "once" if len(turns) == 1 else "twice" if len(turns) == 2 else f"{len(turns)} times"
    first, last = (spoken_now(clock_at(n)) for n in (0, len(turns) - 1))
    text = f"{name} pressed the button {times}, " + (f"at {first}." if first == last else f"from {first} to {last}.")
    asked: dict[str, int] = {}
    for turn in turns:
        by = turn.get("by")
        about = (f"for {by['about']}" if by.get("about") else f'"{by["asked"].rstrip(".")}"') if by else ABOUT.get(turn["topic"], "")
        if about:
            asked[about] = asked.get(about, 0) + 1
    if asked:
        said = [f"{about} ({n} times)" if n > 1 else about for about, n in sorted(asked.items(), key=lambda x: -x[1])]
        text += f" She asked {', '.join(said[:-1]) + ' and ' + said[-1] if len(said) > 1 else said[0]}."
    unknown = sum(t["unknown"] for t in turns)
    if unknown:
        text += f" She asked {'one thing' if unknown == 1 else f'{unknown} things'} I couldn't answer."
    days = [d for t in turns if t["topic"] in ("day", "ready") or t["wrong_about"] == "day"
            for d in t["heard"]["days"] if d != call.visit["day"]]
    if days:
        text += f" She may still think the hospital is on {days[-1]}."
    woken = [spoken_now(clock_at(n)) for n, t in enumerate(turns) if t["woke"]]
    return text + (f" You were woken at {' and '.join(dict.fromkeys(woken))}." if woken else " Nothing needed you awake.")

"""Every sentence the phone has ready for one plan.

All of them are put together from the plan, so they can be listed, read by the
family and turned into sound before the phone rings. A few more can be made
during a call, when Joan names a day or a driver that isn't here.
"""
from __future__ import annotations

import itertools

from . import night
from .call import CHECKING, SILENCES_ALLOWED, Call
from .family import DAYS
from .listen import DRIVERS, Heard


def _heard(**what) -> Heard:
    return Heard(said="", **what)


def every(plan: dict, kind: str, nights: int = 0) -> list[str]:
    visit = plan["visit"]
    day, time = visit["day"], visit["time"]
    replies = [_heard(), _heard(days=[day]), _heard(days=[day], loose=[time]), _heard(days=[day], loose=["2:00"]),
               _heard(loose=["2:00"]), _heard(cancelled=True)]
    replies += [_heard(days=[d], loose=t) for d in DAYS for t in ([], [time])]
    replies += [_heard(days=[day], drivers=[d]) for d in DRIVERS]
    if kind == "change":
        replies.append(_heard(days=[day], loose=[visit["pickup"]]))
    replies += [_heard(flag=f) for f in ("urgent", "scam", "medical", "wont_go")]
    replies += [_heard(question=q) for q in ("day", "time", "driver", "place", "home", "carer", "lunch", "cat", "other")]
    replies += [_heard(question="day", days=[d]) for d in DAYS]

    found = dict.fromkeys(Call(plan, kind, nights=nights).opening() + [CHECKING])
    if kind == "night":                                    # only the clock changes what she hears, not what she asked before
        replies += [_heard(flag=f) for f in ("leaving", "ring")]
        replies += [_heard(question=q) for q in (*night.ABOUT, "worry", "bother", "thanks", "who", "someone")]
        found |= dict.fromkeys(line for item in Call(plan, kind, nights=nights).active() for line in item["say"])
        found |= dict.fromkeys(["I'll stop saying that.", f"I'll ask {plan['family'][0]} to check.",
                                "Take your time.", "I'll keep that answer."])
        found[f"Thank you for telling me, {plan['person']}."] = None
        replies.extend([_heard(question="interval"), _heard(question="previous_day")])
        for presses, heard in itertools.product(range(len(night.STEPS)), replies):
            call = Call(plan, kind, nights=nights)
            call.turns = [{}] * presses
            found |= dict.fromkeys(call.hear("", heard)["reply"])
        found |= dict.fromkeys(night.unsure(Call(plan, kind, nights=nights), ""))
        replies = []
    for pair in itertools.product(replies, replies):       # what is said second can depend on what came first
        call = Call(plan, kind, nights=nights)
        for heard in pair:
            if not call.over:
                found |= dict.fromkeys(call.hear("", heard)["reply"])
    call = Call(plan, kind, nights=nights)
    for _ in range(SILENCES_ALLOWED):
        found |= dict.fromkeys(call.silence())
    return list(found)

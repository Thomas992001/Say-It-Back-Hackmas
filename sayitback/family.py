"""The invented family used by the demo, and small helpers for days and times."""
from __future__ import annotations

import copy
import datetime as dt

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
CALL_AT = dt.datetime(2027, 1, 5, 18, 0)    # Tuesday evening
NIGHT_AT = dt.datetime(2027, 1, 6, 3, 10)   # Wednesday, ten past three in the morning

PLAN = {
    "person": "Joan",
    "visit": {
        "what": "hospital visit", "where": "St Mary's, the eye clinic",
        "day": "Friday", "time": "10:00", "old_day": "Thursday",
        "driver": "Tom", "pickup": "9:15", "part": "morning", "pickup_part": "morning",
    },
    "carer": {"who": "Priya", "day": "Thursday", "time": "11:00", "part": "morning"},
    "lunch": {"who": "Ruth", "day": "Saturday", "time": "12:30", "part": "afternoon"},
    "cat": {"who": "Mrs Ali", "day": "Friday"},
    "family": ["Ruth", "Tom"],
    "people": {"Ruth": "keeper", "Tom": "helper", "Priya": "reader"},     # who may change what Joan hears
    # Ruth's own words. Arthur has died. This never says so at 3 a.m., and never says he is coming.
    "answers": [{"asked": ["Where's Arthur?", "When is my husband coming home?"], "by": "Ruth",
                 "about": "Arthur", "words": ["arthur", "husband", "my old man"],
                 "say": ["Arthur isn't here tonight, Joan.", "Ruth loves talking about him. You'll see her on Saturday."]}],
}

HOURS = ["twelve", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
         "ten", "eleven", "twelve"]


def new_plan() -> dict:
    return copy.deepcopy(PLAN)


def spoken_time(clock: str) -> str:
    """'9:15' -> 'quarter past nine', the way people say it."""
    hour, minute = (int(x) for x in clock.split(":"))
    name = HOURS[hour % 12 or 12]
    if minute == 0:
        return f"{name} o'clock"
    if minute % 5:
        raise ValueError(f"no spoken form for {clock}")
    words = {5: "five", 10: "ten", 15: "quarter", 20: "twenty", 25: "twenty-five", 30: "half"}
    if minute <= 30:
        return f"{words[minute]} past {name}"
    return f"{words[60 - minute]} to {HOURS[(hour + 1) % 12 or 12]}"


def day_after(now: dt.datetime, days: int) -> str:
    return DAYS[(now.weekday() + days) % 7]

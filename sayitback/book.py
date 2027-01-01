"""The family's book: two plain files that anyone in the family can read and change.

"Joan's week" holds the plan. "Joan's answers" holds sentences her family wrote, and the
questions they are for. The phone says nothing that isn't put together from these two.
A line it can't read stops the change, never the phone: the last good version stays in use.
"""
from __future__ import annotations

import copy
import datetime as dt
import re

from .family import DAYS, spoken_time
from .listen import MEDICAL, SCAM

MOST_ANSWERS, MOST_WAYS, LONGEST = 40, 12, 200
_DAY = "|".join(DAYS)
_TIME = r"(\d{1,2}):(\d\d) ?(am|pm)"
_NAME = r"([A-Z][A-Za-z'\-]*(?: [A-Z][A-Za-z'\-]*){0,2})"
_LINES = {
    "Visit": (rf"({_DAY}) {_TIME}, (.{{3,60}})", "Friday 10:00 am, St Mary's, the eye clinic"),
    "Was": (rf"({_DAY})", "Thursday"),
    "Lift": (rf"{_NAME}, {_TIME}", "Tom, 9:15 am"),
    "Carer": (rf"{_NAME}, ({_DAY}) {_TIME}", "Priya, Thursday 11:00 am"),
    "Lunch": (rf"{_NAME}, ({_DAY}) {_TIME}", "Ruth, Saturday 12:30 pm"),
    "Cat": (rf"{_NAME}, ({_DAY})", "Mrs Ali, Friday"),
}


class Unclear(ValueError):
    """Said to the person who wrote the line, in words they can act on."""


def _clock(hour: str, minute: str, half: str) -> tuple[str, str]:
    h, m = int(hour), int(minute)
    if not 1 <= h <= 12 or m > 55 or m % 5:
        raise ValueError
    part = "morning" if half == "am" else "evening" if h != 12 and h >= 6 else "afternoon"
    spoken_time(f"{h}:{minute}")
    return f"{h}:{minute}", part


def _written(clock: str, part: str) -> str:
    return f"{clock} {'am' if part == 'morning' else 'pm'}"


def week(plan: dict) -> str:
    v, c, n, k = (plan[x] for x in ("visit", "carer", "lunch", "cat"))
    return "\n".join([
        f"Visit: {v['day']} {_written(v['time'], v.get('part', 'morning'))}, {v['where']}",
        f"Was: {v['old_day']}",
        f"Lift: {v['driver']}, {_written(v['pickup'], v.get('pickup_part', 'morning'))}",
        f"Carer: {c['who']}, {c['day']} {_written(c['time'], c.get('part', 'morning'))}",
        f"Lunch: {n['who']}, {n['day']} {_written(n['time'], n.get('part', 'afternoon'))}",
        f"Cat: {k['who']}, {k['day']}"]) + "\n"


def read_week(text: str, plan: dict) -> dict:
    """The plan with this week in it. `plan` is the one in use, for the people and the answers."""
    found: dict[str, tuple] = {}
    for line in str(text).replace("\u2019", "'").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, _, rest = line.partition(":")
        name = name.strip().capitalize()
        if name not in _LINES or name in found:
            raise Unclear(f'I can\'t use the line "{line[:60]}". Each line starts with one of: {", ".join(_LINES)}.')
        pattern, example = _LINES[name]
        match = re.fullmatch(pattern, rest.strip())
        if not match:
            raise Unclear(f'I can\'t read "{line[:60]}". Write it like this: {name}: {example}')
        found[name] = match.groups()
    missing = [n for n in _LINES if n not in found]
    if missing:
        raise Unclear(f"The line for {missing[0]} is missing. Write it like this: {missing[0]}: {_LINES[missing[0]][1]}")
    try:
        v, was, lift, c, n, k = (found[x] for x in _LINES)
        time, part = _clock(*v[1:4])
        pickup, pickup_part = _clock(*lift[1:4])
        carer, carer_part = _clock(*c[2:5])
        lunch, lunch_part = _clock(*n[2:5])
    except ValueError:
        raise Unclear("One of the times isn't one it can say. Use 1:00 to 12:55, in steps of five minutes, then am or pm.") from None
    where = v[4].strip().rstrip(".")
    if SCAM.search(where.lower()) or not re.fullmatch(r"[\w' ,.&\-]+", where):
        raise Unclear("The place can only be a name, like St Mary's, the eye clinic.")
    new = copy.deepcopy(plan)
    new["visit"] |= {"day": v[0], "time": time, "part": part, "where": where, "old_day": was[0],
                     "driver": lift[0], "pickup": pickup, "pickup_part": pickup_part}
    new["carer"] = {"who": c[0], "day": c[1], "time": carer, "part": carer_part}
    new["lunch"] = {"who": n[0], "day": n[1], "time": lunch, "part": lunch_part}
    new["cat"] = {"who": k[0], "day": k[1]}
    if (new["visit"]["day"], new["visit"]["old_day"]) != (plan["visit"]["day"], plan["visit"]["old_day"]) and new["visit"]["old_day"] == plan["visit"]["old_day"]:
        new["visit"]["old_day"] = plan["visit"]["day"]          # the day it has just moved from
    return new


# --- answers in the family's own words -----------------------------------------
UNKIND = re.compile(r"\b(i('ve| have)? (just |already )?told you|already (told|said)|(don'?t you |do you |you )?remember|keep asking|again and again|stop asking|you('ve| have) (just |already )?asked)\b")
SAD = re.compile(r"\b(died|dead|death|passed away|passed on|funeral|buried)\b")

# An answer that stands by itself stays true even if it is given to the wrong question.
LEANS = re.compile(r"^(yes|no|yeah|nope|it|it's|they|they're|he|he's|she|she's|that|that's|those|this|there)\b")


def check(words: str) -> tuple[list[str], str]:
    """The sentences, and a word of care for the person writing them. Raises Unclear for what it will never say."""
    text = re.sub(r"\s+", " ", str(words).replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')).strip()
    if not text:
        raise Unclear("Write what it should say.")
    if len(text) > LONGEST:
        raise Unclear("Keep it to two short sentences. She is hearing it half asleep.")
    text = re.sub(r"\b([ap])\.\s*m\.(?=\s*[a-z])", r"\1m", text)
    text = re.sub(r"\b([ap])\.\s*m\b", r"\1m", text, flags=re.I)
    text = text if text[-1] in ".!?" else text + "."
    lines = [s.strip() for s in re.findall(r"[^.!?]+[.!?]+", re.sub(r"\b(Mrs?|Dr|St)\.", r"\1", text)) if s.strip()]
    if len(lines) > 3:
        raise Unclear("Keep it to two short sentences. She is hearing it half asleep.")
    low = text.lower()
    if re.search(r"https?:|www\.|[<>{}\[\]\\]|\d{5}", low) or SCAM.search(low):
        raise Unclear("It never talks to her about money, cards or numbers. Ring her yourself about this.")
    if MEDICAL.search(low):
        raise Unclear("It never tells her anything about medicine or eating before a visit. Ring her yourself about this.")
    if SAD.search(low):
        return lines, "She may hear this as news, alone, at 3 a.m. Is there a gentler true thing to say?"
    if UNKIND.search(low):
        return lines, "She may hear that as a telling-off. It never mentions that she has asked before."
    if LEANS.search(low):
        return lines, 'Name the thing, so it is true however she asks. "The back door is locked", not "Yes, it is".'
    if "?" in text:
        return lines, "It doesn't ask her things in the night. A plain sentence is easier."
    return lines, ""


def teach(plan: dict, asked: str, lines: list[str], by: str) -> None:
    """Adds an answer, or replaces the one for the same question."""
    asked = re.sub(r"\s+", " ", asked).strip()[:LONGEST]
    plan["answers"] = [a for a in plan["answers"] if asked not in a["asked"]]
    if len(plan["answers"]) >= MOST_ANSWERS:
        raise Unclear(f"The book is full at {MOST_ANSWERS} answers. Take one out first.")
    plan["answers"].append({"asked": [asked], "by": by, "say": lines})


def another_way(answer: dict, said: str) -> None:
    """She found new words for a question the family has answered. They are kept, so it gets to know how she talks."""
    said = re.sub(r"\s+", " ", said).strip()[:LONGEST]
    if said and said.lower() not in [a.lower() for a in answer["asked"]] and len(answer["asked"]) < MOST_WAYS:
        answer["asked"].append(said)


def answers(plan: dict) -> str:
    return "\n".join((f"# Edition: {a['edition']}\n" if a.get("edition") else "")
                     + "".join(f"She asks: {q}\n" for q in a["asked"])

                     + (f"Through: {a['until']}\n" if a.get("until") else "")
                     + f"It says: {' '.join(a['say'])}\nFrom: {a['by']}\n" for a in plan["answers"])


def read_answers(text: str, plan: dict) -> dict:
    new, asked, said = copy.deepcopy(plan) | {"answers": []}, [], ""
    edition = through = ""
    names = {tuple(a["say"]): a for a in plan["answers"]}
    for line in str(text).splitlines() + ["From: end"]:
        name, _, rest = (x.strip() for x in line.partition(":"))
        if name == "She asks" and rest:
            if said:
                raise Unclear(f'The answer "{said[:50]}" needs a line that says who it is from.')
            asked.append(rest[:LONGEST])
        elif name == "# Edition" and not asked and not said:
            if edition or not re.fullmatch(r"[0-9a-f]{24}", rest) or any(a.get("edition") == rest for a in new["answers"]):
                raise Unclear("Each saved reply needs its own edition number.")
            edition = rest
        elif name == "Through" and asked and not said and not through:
            try:
                through = dt.date.fromisoformat(rest).isoformat()
            except ValueError:
                raise Unclear("Use a stop date like 2027-01-07.") from None
        elif name == "It says" and rest and asked and not said:
            said = rest
        elif name == "From" and rest == "end" and not (asked or said):
            break
        elif name == "From" and rest != "end" and asked and said and rest in plan["people"]:
            lines, _ = check(said)
            kept = {k: v for k, v in names.get(tuple(lines), {}).items() if k in ("about", "words")}
            new["answers"].append({"asked": asked[:MOST_WAYS], "by": rest, "say": lines} | kept)
            if through:
                new["answers"][-1]["until"] = through
            for item in plan["answers"]:
                if item["asked"][0] == asked[0] and item["say"] == lines and item["by"] == rest and "edition" in item:
                    new["answers"][-1]["edition"] = item["edition"]
            if edition:
                new["answers"][-1]["edition"] = edition
            asked, said, through, edition = [], "", "", ""
        elif line.strip() and not line.startswith("#"):
            raise Unclear(f'I can\'t use the line "{line[:60]}". Each answer has three lines: She asks, It says, and From, with a name in the family.')
    if len(new["answers"]) > MOST_ANSWERS:
        raise Unclear(f"The book holds {MOST_ANSWERS} answers at most.")
    return new


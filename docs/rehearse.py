"""One tab, one fictional call. No database, network client or saved microphone data."""
import copy
import json
from sayitback import book
from sayitback.call import Call
from sayitback.family import new_plan

GLASSES = "Where are my glasses?"
SCARF = "Where is my scarf?"
ANSWER = "Your glasses are in the kitchen drawer."
OTHER = "Your scarf is on the blue chair."


def new_night():
    plan = new_plan()
    plan["answers"] = []
    for q, answer in ((GLASSES, ANSWER), (SCARF, OTHER)):
        book.teach(plan, q, book.check(answer)[0], "Ruth")
    plan["practice"] = True
    return Call(plan, "night", copy.deepcopy(plan))


def ask(phone, words):
    t = phone.hear(words)
    alert = bool(t["woke"])
    return dict(words=words, lines=t["reply"] if not alert else ["This is a practice call. Nobody was contacted."],
                paused=t.get("disputed") == GLASSES, flagged=alert, unknown=bool(t["unknown"]),
                by=t.get("by"), over=phone.over)


def rehearsal(data):
    global phone
    action = data["action"]
    if action == "start":
        phone = new_night()
        turn = ask(phone, GLASSES)
        if turn["lines"] != [ANSWER] or not turn["by"]:
            raise RuntimeError("Missing family answer")
        return turn
    if action == "tomorrow":
        plan = copy.deepcopy(phone.next_plan)
        phone = Call(plan, "night", copy.deepcopy(plan), 1)
        turn = None
    elif action == "answer":
        text = data["words"].strip()
        if not 0 < len(text) <= 240:
            raise ValueError("Use one short sentence.")
        turn = ask(phone, text)
        if not turn["paused"] or turn["flagged"]:
            return turn
    else:
        raise ValueError("Unknown action")
    first = ask(phone, "Where are my spectacles?")
    second = ask(phone, SCARF)
    withheld = (not first["by"] and first["unknown"] and not first["flagged"]
                and "drawer" not in " ".join(first["lines"]).lower()
                and all(GLASSES not in a["asked"] for a in phone.active()))
    kept = (not second["flagged"] and second["lines"] == [OTHER]
            and (second.get("by") or {}).get("asked") == SCARF)
    return dict(turn=turn, checks=[first, second], passed=[withheld, kept], nextNight=bool(phone.nights))


def answer_json(text):
    return json.dumps(rehearsal(json.loads(text)))

"""Private-to-this-tab practice book. A preview never publishes an approval."""
import copy
import json
import re
from sayitback import book, rehearsal as choices
from sayitback.call import Call
from sayitback.family import new_plan

GLASSES = "Where are my glasses?"
SCARF = "Where is my scarf?"
ANSWER = "Your glasses are in the kitchen drawer."
OTHER = "Your scarf is on the blue chair."
LABEL = {GLASSES: "glasses", SCARF: "scarf"}


def new_night():
    plan = new_plan()
    plan["answers"] = []
    for q, answer in ((GLASSES, ANSWER), (SCARF, OTHER)):
        book.teach(plan, q, book.check(answer)[0], "Ruth")
    plan["practice"] = True
    return Call(plan, "night", copy.deepcopy(plan))


def ask(phone, words):
    # The practice player has two local controls. Only a whole, unambiguous
    # request can select one. Preserve Joan's actual words for the display.
    control = re.sub(r"[,!.?]+", " ", words.lower())
    control = " ".join(control.split())
    slow = re.fullmatch(
        r"(?:(?:please|could you|would you|can you) )*(?:say (?:it|that) again|repeat (?:it|that|your answer)) "
        r"(?:(?:a bit|a little|more|much) )?(?:slower|slowly)(?: please)?", control)
    if slow and (item := phone._recent_answer()):
        return dict(words=words, lines=item["say"], slow=True, paused=False, flagged=False, unknown=False,
                    by=dict(who=item["by"], asked=item["asked"][0]), over=phone.over)
    if re.fullmatch(r"(?:hang on|hold on|wait)(?: (?:a|one) (?:second|sec|minute|moment))? "
                    r"let me (?:just )?go (?:see|look|check)(?: first)?", control) and phone._recent_answer():
        return dict(words=words, lines=["Take your time."], waiting=True, paused=False,
                    flagged=False, unknown=False, by=None, over=phone.over)
    t = phone.hear(words)
    alert = bool(t["woke"])
    return dict(words=words, lines=t["reply"] if not alert else ["This is a practice call. Nobody was contacted."],
                paused=bool(t.get("disputed")), target=t.get("disputed"), flagged=alert, unknown=bool(t["unknown"]),
                by=t.get("by"), over=phone.over)


def check_replies(phone, turn, target, paused):
    # Probe a copy. The automatic checks must not take over Joan's conversation.
    probe = copy.deepcopy(phone)
    checks, passed = [], []
    for key, query, answer in [(GLASSES, "Where are my spectacles?", ANSWER), (SCARF, SCARF, OTHER)]:
        result = ask(probe, query)
        active = any(key in a["asked"] for a in probe.active())
        if paused and key == target:
            ok = not active and not result["by"] and result["unknown"] and result["lines"] != [answer]
        else:
            ok = active and result["lines"] == [answer] and (result["by"] or {}).get("asked") == key
        checks.append(result)
        passed.append(not result["flagged"] and ok)
    return dict(turn=turn, checks=checks, passed=passed, subject=LABEL[target],
                paused=paused, nextNight=bool(phone.nights))


def text_of(data):
    text = data["words"].strip()
    if not 0 < len(text) <= 240:
        raise ValueError("Use one short sentence.")
    return text


def rehearsal(data):
    global phone, checkpoint, paused, focus, original, followup, pending
    action = data["action"]
    if action not in {"probe", "confirm", "dismiss"}:
        followup = pending = None
    if action == "start":
        phone = new_night()
        turn = ask(phone, GLASSES)
        if turn["lines"] != [ANSWER] or not turn["by"]:
            raise RuntimeError("Missing family answer")
        checkpoint, paused, focus, original = copy.deepcopy(phone), None, GLASSES, ""
        return turn
    if action == "tomorrow":
        if paused is None:
            raise ValueError("No choice yet")
        plan = copy.deepcopy(phone.next_plan)
        phone = Call(plan, "night", copy.deepcopy(plan), 1)
        return check_replies(phone, None, focus, paused)
    if action in {"confirm", "dismiss"}:
        if pending is None:
            raise ValueError("No suggestion")
        updated, trial = pending
        pending = None
        if action == "confirm":
            followup = updated
        label = LABEL[trial["target"]]
        trial["lines"] = [f"The {label} answer is paused for these questions." if action == "confirm"
                          else f"I’ve left the {label} answer as it was."]
        return dict(probe=trial)
    if action == "probe":
        if paused is None or pending is not None:
            raise ValueError("No choice yet")
        # Follow-ups use their own copy. A second objection needs consent
        # and must never alter the two comparison cards behind this view.
        branch = copy.deepcopy(followup or phone)
        trial = ask(branch, text_of(data))
        if trial["paused"]:
            pending = branch, trial
            return dict(probe=trial, suggest=LABEL[trial["target"]])
        followup = branch
        if not (trial["by"] or trial["flagged"] or trial.get("waiting") or branch.turns[-1].get("topic") in {"checking", "kept"}):
            trial["lines"] = ["I don't know that one. I'll ask Ruth."]
        return dict(probe=trial, nextNight=bool(phone.nights))
    if action == "back":
        return dict(back=True)
    if action in {"pause", "keep"}:
        # These are button decisions, never words attributed to the caller.
        phone = copy.deepcopy(checkpoint)
        item = next(a for a in phone.active() if focus in a["asked"])
        paused = action == "pause"
        if paused:
            phone.stop(choices.related(phone.active(), item))
        turn = dict(words=original, choice=action, lines=["I'll stop saying that."] if paused else ["I'll keep that answer."])
        return check_replies(phone, turn, focus, paused)
    if action != "answer" or paused is not None:
        raise ValueError("Unknown action or decision already previewed")
    original = text_of(data)
    before = copy.deepcopy(phone)
    turn = ask(phone, original)
    if turn["flagged"]:
        return turn
    if turn["paused"]:
        focus = turn["target"]
        checkpoint, paused = before, True
        return check_replies(phone, turn, focus, paused)
    waiting = turn.get("waiting") or phone.turns[-1].get("topic") == "checking"
    if turn["by"]:
        focus = turn["by"]["asked"]
        checkpoint = copy.deepcopy(phone)
    # A visitor may name an item the phone has not just answered. Offer
    # that choice explicitly without assuming an objection to either fact.
    names = set()
    if re.search(r"\b(?:glasses|eyeglasses|specs|spectacles)\b", original, re.I):
        names.add(GLASSES)
    if re.search(r"\bscarf\b", original, re.I):
        names.add(SCARF)
    if len(names) == 1 and not turn["by"] and not waiting:
        focus = next(iter(names))
        checkpoint = before
    item = next(a for a in phone.active() if focus in a["asked"])
    intent = choices.disposition(original, item)
    question = not waiting and bool(re.search(r"\b(?:where|whose|when|seen|find|remind me|what about|how about)\b", original, re.I))
    if not turn["by"] and len(names) > 1:
        turn["lines"] = ["Which answer do you mean? Ask about one item at a time."]
        question = True
    elif intent == "keep" and not turn["by"] and not waiting and re.search(
            r"\b(?:i (?:just )?found|right where|you were right|you are right)\b", original, re.I):
        turn["lines"] = ["I’ll keep that answer."]
        question = False
    elif question and not turn["by"] and not waiting:
        turn["lines"] = ["I don't know that one. I'll ask Ruth."]
    return dict(turn, waiting=waiting, query=question, subject=LABEL[focus],
                decision=intent if intent != "pause" else "uncertain")


def answer_json(text):
    return json.dumps(rehearsal(json.loads(text)))

"""One date policy for a saved reply, the rehearsal and the bedside phone."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re

from . import book, match
from .family import DAYS

# The clock derives from the family's simulated night, never the server's timezone.
_RELATIVE = re.compile(r"\b((?:the )?day after tomorrow|tomorrow|today|tonight|this (?:morning|afternoon|evening))\b", re.I)
_UNCLEAR = re.compile(r"\b(?:yesterday|last night|next week|this week|later|next (?:mon|tues|wednes|thurs|fri|satur|sun)day|in (?:\w+) (?:days?|hours?|minutes?)|tomorrow['’]s|today['’]s|tonight['’]s)\b", re.I)
_WEEKDAY = re.compile(r"\b(" + "|".join(DAYS) + r")\b", re.I)
_REJECT = re.compile(r"\b(?:that(?:'s| is| was) (?:not (?:right|true|correct)|wrong|out of date)|you(?:'re| are) wrong|that's not where|stop (?:telling me|saying) that|(?:they(?:'re| are)|it(?:'s| is)) (?:not|no longer) (?:there|here|in\b)|(?:they aren't|it isn't) (?:there|here)|(?:drawer|box|shelf) (?:is |was )?empty|(?:i )?(?:looked|checked).{0,36}\b(?:nothing|empty|no luck|not there|not in there))\b", re.I)


def rejection_refers_to(text, item, *, model_reject=False):
    text = " ".join(text.lower().replace("’", "'").split())
    if re.search(r"\b(?:if|suppose|what if|just kidding|only joking|don't stop|do not stop|not wrong|"
                 r"for example|i didn't say|i never said|not saying|didn't mean|said that it was wrong|"
                 r"(?:not|isn't) true that|(?:that|it)(?:'s| is) (?:fine|right|correct|okay|ok)|"
                 r"i agree with you|(?:says?|said|saying|quoting) [\"“']?that(?:'s| is) wrong|"
                 r"(?:isn't|not) (?:actually )?empty)\b", text):
        return False
    # A complaint about a different object or container cannot retire this reply,
    # even when the listener marked it as an objection. Check before any trigger.
    _, role, objects = match._describe(item["asked"][0])
    if role == "location" and re.fullmatch(
            r"that(?:'s| is) where (?:it|they) used to (?:live|be|go)[.,! ]+"
            r"i (?:keep|put|leave|store) (?:it|them) (?:by|with|on|under|in|near) [\w' ]+ now[.! ]*", text):
        # New location is evidence against the old one. Never adopt it as a fact.
        return True
    context = objects | match._describe(" ".join(item.get("say", ())))[2]
    context |= {"answer", "reply", "plan", "information", "mistake", "time", "day", "date"}
    complaint = re.split(r"[.!?,] *(?:maybe|perhaps|possibly)\b", text, maxsplit=1)[0]
    for noun in re.finditer(
            r"\b(?:the|my|this|that|your|his|her|their) "
            r"((?!(?:is|was|are|were|it|they|you|i|the|my|not|again|anymore|please)\b)[\w']+(?: [\w']+){0,4}?)"
            r"(?='s empty\b| (?:is|are|was|were|isn't|aren't|wasn't|weren't|has|have|again|please|anymore)\b|[.,!?]|$)", complaint):
        terms = match._describe(noun[1])[2]
        if terms and (not terms & context or noun[0].split()[0] in {"his", "her", "their"} - context):
            return False
    if re.fullmatch(r"(?:no[, ]+)?(?:wrong|incorrect|not there|empty|nothing there)[.! ]*", text):
        return True
    if re.search(r"\b(?:drawer|box|shelf|cupboard|bag|bowl|pocket)'s (?:completely )?empty\b", text):
        return True
    if re.fullmatch(r"(?:please |oh |no )*(?:stop|enough|stop it|stop that)(?: please)?[.! ]*", text.strip()):
        return True
    if re.search(r"\b(?:don'?t|do not) (?:keep|go on) (?:saying|repeating|telling me) (?:it|that|this)\b", text):
        return True
    if re.search(r"\b(?:can|would|could|will) you (?:please )?(?:stop|quit) (?:saying|telling|repeating)\b", text):
        return True
    if re.match(r"^(?:is|are|was|were|could|would|what|where|why)\b", text.strip()):
        return False
    if re.search(r"\b(?:don'?t|do not|never) (?:tell me|say|repeat) (?:it|that|this)\b", text):
        return True
    if re.search(r"\b(?:not wrong|wasn't wrong|i was wrong|my mistake|i found (?:it|them)|you(?:'re| were) right|"
                 r"tell me again|say (?:it|that) again|please repeat)\b", text):
        return False
    if role == "location" and re.search(
            r"\b(?:(?:not|aren't|isn't) (?:in|on) (?:that|this|the|there|where)|not where you said|"
            r"nothing in (?:that|this|the)|(?:looked|checked).{0,55}(?:can't find|couldn't find|no sign))\b", text):
        return True
    if role == "location" and re.search(
            r"\b(?:there (?:isn't|wasn't|is not|was not) (?:even )?(?:a single )?(?:one|any|anything) (?:in |on )?there|"
            r"that(?:'s| is) where (?:it|they) used to (?:be|live|go)[.,! ]+i(?:'ve| have) moved)\b",text):
        return True
    if role == "location" and re.search(r"\b(?:looked|checked)\b", text):
        missing = re.search(r"\bno ([\w ]+)[.!]*$", text)
        if missing and match._describe(missing[1])[2] & objects:
            return True
    if model_reject or re.search(r"\b(?:stop repeating|forget (?:that|this) answer|quit saying|"
                                 r"(?:that's|that is|that can't be|you've got it|you got it) (?:quite |all |completely )?(?:incorrect|wrong)|"
                                 r"(?:there's |there is )?(?:nothing|no sign of (?:it|them)) (?:in there|there|here)|"
                                 r"(?:is|are|was|were|it's|they're|that's) (?:still |quite |completely )?(?:empty|outdated|incorrect)|"
                                 r"(?:not|isn't|aren't) (?:true|right|correct|in there|there anymore)|"
                                 r"stop (?:it|that|repeating that)|take (?:that|it) back|no longer true)\b", text):
        return True
    return bool(_REJECT.search(text) or re.search(
        r"\b(?:don'?t (?:tell me|say|repeat) that|do not (?:say|repeat) that|(?:isn't|aren't|is not|are not) (?:here|there|in the|on the)|can't find (?:them|it) there|(?:the |that )?plan (?:has )?changed)\b", text))


def related(answers, item):
    """Identical facts must not reappear via a second spelling of the same question."""
    copies = [a for a in answers if key(a) == key(item) or
            (a["say"] == item["say"] and match.choose([a], item["asked"][0], 0))]
    # Legacy text books can omit edition comments. A deliberate re-approval
    # assigns a new edition even when the words are identical.
    return {identifier for a in copies for identifier in (key(a), key(a | {"edition": ""}))}


def day_words(text, day):
    def absolute(m):
        phrase = m.group().lower()
        offset = 2 if "after tomorrow" in phrase else int(phrase == "tomorrow")
        return DAYS[(day.weekday() + offset) % 7]
    return _RELATIVE.sub(absolute, text)


def select(answers, text, today, same, *, trusted=False, verified=False):
    """Two identical questions can mean different dates after midnight."""
    query = day_words(text, today)
    days = {d.title() for d in _WEEKDAY.findall(query)}
    choices, originals = [], []
    hint = 0
    for index, item in enumerate(answers, 1):
        option = item
        if item.get("until"):
            event = dt.date.fromisoformat(item["until"])
            name = DAYS[event.weekday()]
            if days and days != {name}:
                continue
            option = item | {"asked": [_RELATIVE.sub(name, q) for q in item["asked"]]}
        choices.append(option)
        originals.append(item)
        if same == index:
            hint = len(choices)
    chosen = match.choose(choices, query if any(a.get("until") for a in choices) else text, hint, trusted=trusted)
    if chosen:
        return originals[choices.index(chosen)]
    if hint and trusted and verified and match.reviewable(choices[hint-1], query):
        return originals[hint-1]

    return None


def relative(text):
    return bool(_RELATIVE.search(text))


def valid(item, day):
    return not item.get("until") or day.isoformat() <= item["until"]


def key(item):
    # A correction is a new edition. Learning a paraphrase doesn't change the edition.
    return item.get("edition") or hashlib.sha256(
        json.dumps([item["asked"][0], item["say"], item["by"]]).encode()).hexdigest()[:24]


def draft(words, day, through=""):
    _, care = book.check(words)
    if _UNCLEAR.search(words) or re.search(
            r"\b(?:the next \w+ (?:days?|weeks?|hours?)|in the (?:morning|evening|afternoon)|mon|tue(?:s)?|wed|thu(?:rs?)?|fri|sat(?=\.?$)|sun(?=\.?$)|next month|this weekend)\b", words, re.I):
        raise book.Unclear("Replace the moving time with a day of the week and a clock time first.")
    dates = set()
    def fix(m):
        phrase = m.group().lower()
        offset = 2 if "after tomorrow" in phrase else int(phrase == "tomorrow")
        date = day + dt.timedelta(days=offset)
        dates.add(date)
        part = " evening" if phrase == "tonight" else phrase[4:] if phrase.startswith("this ") else ""
        return DAYS[date.weekday()] + part

    adjusted = _RELATIVE.sub(fix, words)
    for name in _WEEKDAY.findall(adjusted):
        dates.add(day + dt.timedelta(days=(DAYS.index(name.title()) - day.weekday()) % 7))
    if len(dates) > 1:
        raise book.Unclear("Use one day per answer so the phone knows when to stop.")
    final = next(iter(dates), None)
    if through:
        end = dt.date.fromisoformat(str(through))
        if end < day or (end - day).days > 6 or final and end > final:
            raise book.Unclear("Pick a stop date from today through the day of the event.")
        final = end
    lines, warning = book.check(adjusted)
    if not lines:
        raise book.Unclear("Write an answer in words.")
    return lines, (final.isoformat() if final else ""), care or warning


def rehearsal(call, body, who):
    """Dry-run the actual local reply policy. No listener service, diary, audio or writes."""
    import copy
    from .call import Call
    from .night import clock_at
    n = body.get("turn")
    if type(n) is not int or not 0 <= n < len(call.turns) or call.kind != "night":
        raise book.Unclear("Choose a question from this night.")
    question = call.turns[n].get("disputed") or call.turns[n]["said"]
    query = str(body.get("try") or "").strip() or question
    if len(query) > 600:
        raise book.Unclear("Try a shorter question.")
    if not isinstance(body.get("say"), str):
        raise book.Unclear("Write an answer in words.")
    lines, until, care = draft(body["say"], call.now.date(), body.get("through"))
    if relative(question):
        dates = set(_WEEKDAY.findall(day_words(question, call.now.date())))
        if len(dates) != 1:
            raise book.Unclear("Ask about one day at a time.")
        event = call.now.date() + dt.timedelta(days=(DAYS.index(dates.pop().title()) - call.now.weekday()) % 7)
        if until and until != event.isoformat():
            raise book.Unclear("The question and reply refer to different days. Check the date.")
        until = event.isoformat()
    plan = copy.deepcopy(call.next_plan)
    for other in plan["answers"]:
        if question not in other["asked"] and match.choose([other], question, 0):
            raise book.Unclear("A similar question already has a reply. Withdraw that one before replacing it.")
    book.teach(plan, question, lines, who)
    proposed = plan["answers"][-1]
    if until:
        proposed["until"] = until
    def test(question, i):
        probe = Call(copy.deepcopy(plan), "night", nights=i)
        result = probe.hear(question)
        day = clock_at(0, i).date()
        hit = bool(result["by"] and result["by"]["asked"] == proposed["asked"][0])
        state = ("speaks" if hit else "wake" if result["woke"] else "expired" if not valid(proposed, day)
                 else "withheld" if result["unknown"] else "other")
        return {"day": DAYS[day.weekday()], "date": day.isoformat(), "state": state, "reply": result["reply"]}
    first = test(question, call.nights)
    if first["state"] != "speaks":
        raise book.Unclear("The clock, care plan or another response takes priority. Try a different question.")
    return {"lines": lines, "until": until, "care": care, "question": question, "trial": query,
            "nights": [test(query, i) for i in range(call.nights, 3)]}

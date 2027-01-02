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


_CONTAINERS = r"(?:drawer|box|shelf|cupboard|cabinet|bag|bowl|pocket|case|chair|table|basket|desk|closet)"
_NOUN = re.compile(
    r"\b(the|my|this|that|your|his|her|their|our) "
    r"((?!(?:is|was|are|were|it|they|you|i|the|my|not|again|anymore|please|morning|afternoon|evening|night|way out)\b)"
    r"[\w']+(?: [\w']+){0,4}?)"
    r"(?='s empty\b| (?:is|are|was|were|isn't|aren't|wasn't|weren't|has|have|again|please|anymore|twice|once|now|"
    r"in|on|at|from|for|but|and|about|because)\b|[.,!?;]|$)")
_UNSPOKEN = re.compile(
    r"\b(?:if|suppose|imagine|just kidding|only joking|for example|i (?:didn't|did not) say|i never said|not saying|didn't mean|"
    r"(?:you|she|he|they|i) (?:told me|said|asked|thought you said)(?= [a-z])|"
    r"said that it was wrong|(?:not|isn't) true that|(?:says?|said|saying|quoting|wrote|read|asked) "
    r"(?:that (?:it|they) (?:is|was|are|were)|that(?:'s| is) wrong|(?:please )?stop|the \w+ (?:is|was) empty))\b"
    r"|[\"“‘].+?[\"”’]|(?:^|\s)'.+?'(?=\s|[.,!?]|$)")
_KEEP = re.compile(
    r"\b(?:(?:don't|do not|never|wouldn't|would not|didn't|did not|not|shouldn't|mustn't|don't think you should) "
    r"(?:(?:want|wanting|need|ask|asking|tell|telling|mean)(?: you)? to )?(?:ever |please |actually )?(?:stop|pause|quit|retire|forget|remove|drop|delete|disable|withdraw|change)|"
    r"keep (?:on )?(?:saying|repeating|telling|using|giving|that answer|this answer|it)|"
    r"(?:leave|keep) (?:it|that|the answer|that answer) (?:alone|active|as it is)|"
    r"(?:not|isn't|wasn't) (?:actually )?(?:wrong|empty|incorrect)|i was wrong|my mistake|i agree with you|"
    r"(?:that(?:'s| is)|it(?:'s| is)|you(?:'re| are| were)) (?:quite |actually |absolutely )?(?:fine|right|correct|okay|ok|true)|"
    r"never mind|nevermind|cancel that|i was mistaken)\b")
_STOP = re.compile(
    r"\b(?:(?:stop|quit|stop with|give up) (?:telling|saying|repeating|sending|giving|mentioning|suggesting|reminding|directing|insisting|using|recommending)|"
    r"(?:rather|prefer) (?:that )?you (?:didn't|did not|wouldn't|would not) (?:tell|say|repeat|mention|remind)|"
    r"stop (?:that|it)|take (?:that|it) back|(?:pause|retire|withdraw|disable|forget|remove|delete|drop|retract) (?:that|this|it|the answer|the reply)|"
    r"(?:don't|do not|never|don't ever) (?:(?:keep|go on) (?:telling|saying|repeating)|(?:tell|say|repeat|give|mention|remind|send|use))|"
    r"(?:no more|enough of) (?:that|this|the answer|reminders))\b"
    r"|\b(?:please[, ]+)?(?:stop|enough)(?:[, ]+please)?[!., ]*$")
_LOCATION = re.compile(
    r"\b(?:not (?:there|here|in|on|where)|(?:aren't|isn't|weren't|wasn't|nothing|nowhere|not a thing) (?:in|on|there|here|where)|"
    r"there (?:isn't|wasn't|is not|was not) (?:even )?(?:a single )?(?:one|any|anything) (?:in |on )?there|"
    r"(?:looked|checked|searched|tried).{0,60}\b(?:nothing|empty|no luck|no joy|no sign|only (?:found|saw)|all (?:i|we) (?:can |could )?(?:see|saw|find|found))|"
    r"(?:can't|cannot|couldn't|could not) (?:see|find|locate) (?:them|it|my|the)|"
    r"(?:not|no longer) (?:where|here|there|in|on)|(?:there's |there is )?(?:nothing|no sign of (?:it|them)) (?:in there|there|here)|"
    r"nothing (?:left in|in (?:this|the|that|it)|but)|not a trace|no sign of (?:them|it)|"
    r"(?:is|are|was|were|it's|they're|that's) (?:still |quite |completely |totally |absolutely )?empty|"
    + _CONTAINERS + r"(?:'s)? (?:completely )?empty)\b")


def _different_target(text, context):
    """Overlap on a container alone cannot identify a location or its owner."""
    for noun in _NOUN.finditer(text):
        terms = match._describe(noun[2])[2]
        if noun[1] in {"his", "her", "their"} - context:
            return True
        # “The whole thing” points back to what was just discussed. A
        # specific noun ("the whole purse") still has to match the answer.
        if noun[1] in {"the", "that", "this"} and noun[2] in {"whole thing", "entire thing"}:
            continue
        if terms and not terms & context:
            return True
        if re.search(r"\b" + _CONTAINERS + r"s?$", noun[2]):
            if terms - context - {"same", "very", "own", "both"}:
                return True
    return False


def _relocation(text, saved):
    # Only an unambiguous pronoun referring to the last reply can override
    # the normal different-container guard. Never learn the new location.
    moved = re.fullmatch(
        r"(?:actually[, ]+|no[, ]+|well[, ]+)?(?:they're|they are|it's|it is) "
        r"(?:in|on|under|by|beside) (?:the|my|our) (\w+(?: \w+){0,3}) (?:now|instead)[.! ]*", text)
    if moved:
        if re.search(r"\b(?:and|but|or|they|you|not|no|maybe|possibly)\b", moved[1]):
            return "uncertain"
        destination = match._describe(moved[1])[2]
        if destination and not destination & saved:
            return "pause"
        return "keep" if destination <= saved else "uncertain"
    return None


def _confirmed_location(text, objects):
    # A self-correction supersedes an earlier observation even when it names
    # the object in full rather than using a pronoun.
    if re.search(r"\b(?:i(?:'ve| have)? (?:actually |just |finally |already )?(?:found|see|can see|can now see|got) "
                 r"(?:them|it|my|the)|(?:are|were|is|was|'re|'s) (?:actually |still )?(?:right )?(?:there|here)|"
                 r"(?:there|here) (?:they are|it is)|(?:i |i've )?(?:just )?(?:took|taken) .{0,35}\bout)\b", text):
        return True
    if re.search(r"\b(?:are|is|were|was|has|contains) (?:right |still |indeed )?(?:in|on|my|the)\b", text):
        return bool(match._describe(text)[2] & objects)
    return False


def disposition(text, item, *, model_reject=False):
    """Return pause, keep or uncertain. Only pause can change a family reply."""
    text = " ".join(text.casefold().replace("’", "'").split())
    if _UNSPOKEN.search(text):
        return "keep"
    _, role, objects = match._describe(item["asked"][0])
    if role == "location" and re.search(
            r"that(?:'s| is) where (?:it|they) used to (?:live|be|go)[.,! ]+"
            r"i (?:keep|put|leave|store) (?:it|them) (?:by|with|on|under|in|near) [\w' ]+ now[.! ]*$", text):
        return "pause"
    context = objects | match._describe(" ".join(item.get("say", ())))[2]
    if role == "location":
        move = _relocation(text, context)
        if move:
            return move
        # A newly found location isn't the *subject* of a subsequent
        # instruction. Still check that instruction for unrelated nouns.
        text = re.sub(
            r"^i(?:'ve| have)? (?:just )?found (?:it|them) (?:in|on|under|by) (?:my|the|our) "
            r"\w+(?: \w+){0,3}?[.,! ]+(?:so |and )?(?=(?:please )?(?:stop|quit|don't|do not)\b)", "", text)
    context |= {"answer", "reply", "plan", "information", "mistake", "time", "day", "date", "advice", "reminder"}
    complaint = re.split(r"[.!?,] *(?:maybe|perhaps|possibly)\b", text, maxsplit=1)[0]
    if _different_target(complaint, context):
        return "keep"

    # Prefer the final clear instruction. An observation that corrects a
    # previous complaint wins over a keyword earlier in that complaint.
    parts = re.split(r"(?:[.!;]+|\b(?:(?<!nothing )but|however|wait|instead|on second thought)\b|, *(?=actually\b)) *", complaint)
    for part in reversed(parts):
        part = part.strip(" ,")
        if not part:
            continue
        # Discussing an instruction is not giving it. A direct polite
        # request ("Could you please stop ...?") is still actionable.
        if re.search(r"\b(?:never|didn't|did not|haven't|have not) (?:asked?|told|wanted|ask|tell|want)"
                     r"(?: you)? to (?:stop|pause|quit|forget|remove)\b", part):
            return "keep"
        request = re.match(r"^(?:please |(?:can|could|would|will) you (?:please )?)"
                           r"(?:stop|pause|quit|forget|remove|drop|retire|withdraw)\b", part)
        if not request and _STOP.search(part) and (
                "?" in part or re.search(r"\b(?:why|when did|how did|did i|did you|should|not sure|"
                r"not certain|wonder|maybe|might|perhaps|was i|is it|what if|suppose)\b", part)):
            return "uncertain"
        if re.search(r"\b(?:don't|do not|never) keep (?:telling|saying|repeating)\b", part):
            return "pause"
        if _KEEP.search(part):
            return "keep"
        if _STOP.search(part):
            return "pause"
        if re.search(r"\b(?:(?:tell me|say (?:it|that)) again|please repeat)\b", part):
            return "keep"
        if role == "location" and _confirmed_location(part, objects):
            return "keep"
        if "?" in part or re.match(r"^(?:is|are|was|were|could|would|what|where|why|did|can|should|how)\b", part):
            return "uncertain"
        if re.search(r"\b(?:i thought|i assumed|maybe|perhaps|might be|could be|not sure|not certain)\b", part):
            return "uncertain"
        if role == "location":
            if re.fullmatch(r"(?:still )?(?:nothing|not a thing|no luck|no joy|no sign of them)", part) and re.search(
                    r"\b(?:looked|checked|searched|tried|went through|had a look)\b", complaint):
                return "pause"
            if re.search(r"\bi(?:'ve| have)? (?:just )?moved (?:them|it|the|my)\b", part):
                return "pause"
            missing = re.search(r"\bno ([\w ]+?)(?= (?:in|on|here|there|anywhere)\b|[.,!?]|$)", part)
            if missing and match._describe(missing[1])[2] & objects:
                return "pause"
            if _LOCATION.search(part):
                return "pause"
        if _REJECT.search(part) or re.fullmatch(r"(?:no[, ]+)?(?:wrong|incorrect|not there|empty|nothing there)", part):
            return "pause"
        if re.search(r"\b(?:that's|that is|that was|that can't be|you've got it|you got it|it's|it is|is|are|you were) "
                     r"(?:quite |all |completely )?(?:incorrect|wrong|outdated|out of date)|"
                     r"\b(?:(?:not|isn't|aren't) (?:true|right|correct)|no longer true|(?:the |that )?plan (?:has )?changed)\b", part):
            return "pause"
    if model_reject and re.search(r"\b(?:that|this|it|they|them|there|answer|reply|your|wrong|incorrect)\b", text):
        return "pause"
    return "uncertain"


def rejection_refers_to(text, item, *, model_reject=False):
    return disposition(text, item, model_reject=model_reject) == "pause"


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


def _save_conflict(item, question, day, *, editing=False):
    if question in item["asked"]:
        if not editing and valid(item, day):
            return "This question already has a reply. Check the latest book before editing it."
    elif match.choose([item], question, 0):
        return "A similar question already has a reply. Withdraw that one before replacing it."
    return ""


def pause_choices(call):
    """One button per edition returned on this call and still in the latest book."""
    if call.kind != "night":
        return []
    live = {key(a): a for a in call.active()}
    current = {key(a): a for a in call.next_plan["answers"]}
    choices = {}
    for n, turn in enumerate(call.turns):
        source = turn.get("by")
        if not source:
            continue
        edition = source["edition"]
        if edition in choices or edition not in live or edition not in current:
            continue
        item, latest = live[edition], current[edition]
        # New aliases are fine. A changed answer, author or date is not.
        if (source["asked"] == item["asked"][0] == latest["asked"][0]
                and turn["reply"] == item["say"] == latest["say"]
                and source["who"] == latest["by"] and item.get("until") == latest.get("until")):
            choices[edition] = {"turn": n, "edition": edition, "asked": source["asked"]}
    return list(choices.values())


def reviews(call):
    """One form per open edition. Ordinary unanswered questions belong to this night."""
    if call.kind != "night":
        return []
    source = {t["review"]: n for n, t in enumerate(call.turns) if t.get("disputed")}
    rows = [{"review": edition, "turn": source.get(edition), "question": item["asked"][0],
             "day": item["day"], **({"manual": True} if item.get("manual") else {"objection": item["said"]})}
            for edition, item in call.pending.items() if not item.get("closed")]
    seen = {q for item in call.pending.values() for q in item["asked"]}
    day = call.now.date()
    saved = [a for a in call.next_plan["answers"] if a.get("edition") and valid(a, day)]
    for n, turn in enumerate(call.turns):
        if not turn["unknown"] or "review" in turn or turn.get("taught") or turn["said"] in seen:
            continue
        seen.add(turn["said"])
        # Keep every turn. Hide a form only while a saved reply prevents approval.
        if any(_save_conflict(a, turn["said"], day) for a in saved):
            continue
        rows.append({"turn": n, "question": turn["said"]})
    return rows


def target(call, body):
    """Resolve a form against the current book, never a question supplied by the browser."""
    stale = "This check has changed or is already closed. Nothing was saved. Check the latest book."
    if call.kind != "night":
        raise book.Unclear("Choose a question from this night.")
    if "edit" in body:
        if "review" not in body and "turn" not in body:
            for item in call.next_plan["answers"]:
                if item.get("edition") and item["edition"] == body["edit"]:
                    return {"question": item["asked"][0], "edit": body["edit"]}
        raise book.Unclear(stale)
    n = body.get("turn")
    if n is not None and type(n) is not int:
        raise book.Unclear(stale)
    for row in reviews(call):
        if "review" in body:
            if row.get("review") and body["review"] == row["review"] and n == row["turn"]:
                return row
        elif n is not None and n == row["turn"]:
            # A legacy form may refer only to its original, still-open local turn.
            return row
    raise book.Unclear(stale)


def rehearsal(call, body, who):
    """Dry-run the actual local reply policy. No listener service, diary, audio or writes."""
    import copy
    from .call import Call
    from .night import clock_at
    row = target(call, body)
    question = row["question"]
    query = str(body.get("try") or "").strip() or question
    if len(query) > 600:
        raise book.Unclear("Try a shorter question.")
    if not isinstance(body.get("say"), str):
        raise book.Unclear("Write an answer in words.")
    lines, until, care = draft(body["say"], call.now.date(), body.get("through"))
    if relative(question):
        if row.get("review") and row["day"] != DAYS[call.now.weekday()]:
            raise book.Unclear("The question referred to a different day. Leave it paused and check with Joan.")
        dates = set(_WEEKDAY.findall(day_words(question, call.now.date())))
        if len(dates) != 1:
            raise book.Unclear("Ask about one day at a time.")
        event = call.now.date() + dt.timedelta(days=(DAYS.index(dates.pop().title()) - call.now.weekday()) % 7)
        if until and until != event.isoformat():
            raise book.Unclear("The question and reply refer to different days. Check the date.")
        until = event.isoformat()
    plan = copy.deepcopy(call.next_plan)
    for other in plan["answers"]:
        conflict = _save_conflict(other, question, call.now.date(), editing="edit" in row)
        if conflict:
            raise book.Unclear(conflict)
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
    return {**row, "lines": lines, "until": until, "care": care, "trial": query,
            "nights": [test(query, i) for i in range(call.nights, 3)]}

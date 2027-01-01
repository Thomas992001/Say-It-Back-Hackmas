"""Bind a short timing question to one event, without carrying an answer forward."""
from __future__ import annotations

import re

from . import binding, clarify
from .family import DAYS
from .listen import Heard, find_days, find_times

# Event words must be explicit, or absent. A new word in "When is the concert?"
# is evidence against silently filling in "hospital" or the previous topic.
_TIMING = set("""
a about actually after again am an and any are around as at be before but by can
could date day days dear did do does early exactly for from going had half happen
happening have he her him how i in is it just late later love me mean meant much
my night noon midday morning afternoon evening now of oh on or past please quarter
remind right s say she so sorry still t tell than that the then this time to today
tomorrow tonight was we week what when which will would you your coming come comes
arrive arriving arrives over been being getting get go hour hours minutes o clock
d say saying here due there supposed no m ll doing meeting meet seeing see
one two three four five six seven eight nine ten eleven twelve fifteen thirty forty
""".split()) | {day.lower() for day in DAYS}
_WHEN = re.compile(r"\b(when|time|day|before|after|noon|midday|today|tomorrow|tonight|early|late)\b")
_VISIT = re.compile(r"\b(hospital|eye clinic|eyes?|st mary'?s)\b")
_RIDE = re.compile(r"\b(pick(?:ing|s)? me up|picked up|collect(?:ing|s)? me|collected|"
                   r"fetch(?:ing|es)? me|my lift|the lift|drive me|driving me|the car)\b")
_CLOCK = re.compile(r"\b(what (?:day|time|date) is it(?: now| today)?|the time now|"
                    r"what(?:'s| is) the (?:time|date)(?: now| today)?)$")
_WEEK = {"lunch", "carer", "cat"}
_CLINIC = {"day", "time", "place", "missed", "ready"}
_REPAIR = re.compile(r"\b(?:i (?:actually )?mean(?:t)?|or rather|no[, ]+sorry|actually(?! (?:say|said|agree|mean)\b)|"
                     r"sorry(?=[,. ]+(?:when|what time|which day)\b))\b[,. ]*")
_EXACT = re.compile(r"\b(?:time|hour|o'clock|noon|midday|morning|afternoon|evening|when exactly)\b")


def _fragment(text, last, plan, unknown):
    """Resolve only short fragments made up of known subjects and timing words.

    Drop a withdrawn subject before resolving a replacement. Never carry a
    guessed time or a dropped subject's weekday over to the new event.
    """
    focus = _REPAIR.split(text)[-1].strip(" ,.-")
    repair = focus != text or bool(re.match(r"(?:no|not)\b", text))
    focus = re.sub(r"^(?:no[, ]+)?not [^,]+?(?:,|\bbut\b) *", "", focus)
    if repair:
        focus = re.split(r"\bnot\b", focus, maxsplit=1)[0].strip(" ,")
    focus = re.split(r"(?:,\s*not\b|\b(?:rather than|instead of)\b)", focus, maxsplit=1)[0].strip(" ,")
    if not focus or re.search(r"\b(?:originally|supposed|meant to be|what day is it now|which day is it now|"
                              r"where am i|who are you|who is speaking|one more time|how long|how much time)\b", focus):
        return ""
    # Uncertain guesses and conversational fillers don't name a new event.
    focus = re.sub(r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\d+)[ -]?ish\b", " ", focus)
    focus = re.sub(r"\b(?:hang on|wait|a (?:little|bit) (?=earlier|later))\b", " ", focus)
    if last == "lunch":
        focus = re.sub(r"\b(?:sitting down to |sit down to )?(?:eat|eating)\b", "lunch", focus)
    if re.fullmatch(r"(?:and |what about )?(?:the )?other time(?: again)?", focus):
        if last in {"pickup", "driver"}:
            return "time"
        return "pickup" if last == "time" else "other"
    subjects = {
        "time": r"eye clinic|eye test|hospital(?: visit)?|appointment|clinic",
        "pickup": r"pick[ -]?up|lift|the car|ride|picked up|picking me up|collecting me",
        "carer": r"carer|care worker|home help",
        "lunch": r"lunch|luncheon|midday meal|sunday roast",
        "cat": r"cat|kitten|biscuit|feeding",
    }
    for key in ("carer", "cat", "pickup"):
        name = plan["visit"]["driver"] if key == "pickup" else plan[key]["who"]
        subjects[key] += "|" + re.escape(name.lower())
    if _named(focus, plan["visit"]["driver"]) and last in _CLINIC:
        subjects["pickup"] += r"|collecting you|picking you up"
    found = []
    rest = focus
    for key, pattern in subjects.items():
        rest, count = re.subn(rf"\b(?:{pattern})\b", " ", rest)
        if count:
            found.append(key)
    extra = set(re.findall("[a-z]+", rest)) - _TIMING - {
        "instead", "itself", "who", "where", "with", "pm", "twenty", "should", "shall", "expect", "earlier"}
    if extra:
        # A replacement outside the plan cannot inherit the old answer.
        return "other" if repair and not found and focus != text else ""
    if set(found) == {"pickup", "time"} and re.search(r"\bor\b", focus):
        return "time"  # The two recorded times, each labelled with its event.
    if len(found) > 1:
        return ""
    exact = bool(_EXACT.search(rest) or find_times(rest) or re.fullmatch(
        r"(?:so |and )?(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\d{1,2})(?: then)?", rest.strip()))
    if found:
        if re.search(r"\b(before|after|same|how|why)\b", focus):
            return ""
        topic = found[0]
        if topic == "time":
            if "where" in rest:
                return "place"
            return "time" if exact or last in {"pickup", "driver"} or "itself" in rest else "day"
        if topic == "pickup" and "who" in rest:
            return "driver"
        if topic in {"cat", "pickup"} and "where" in rest:
            return "other"
    else:
        dated = any(_named(rest, d) for d in DAYS) or re.search(r"\b(?:today|tomorrow)\b", rest)
        if not (last or unknown) or not (exact or dated or re.search(r"\b(?:who|where|when|date|day)\b", rest)):
            return ""
        if unknown:
            return "other"
        if not repair and not re.search(r"\b(?:and|so|again|that|then|she|he|her|him|with|when|where|who|at|on|due|coming|was|about)\b", rest):
            if re.search(r"\b(?:morning|afternoon|evening|night|now|today)\b", rest) or rest == "the time":
                return ""
        topic = last
        if "where" in rest:
            if topic in _CLINIC:
                return "place"
            return topic if topic in {"lunch", "carer"} else "other"
        if topic in _CLINIC | {"previous_day", "interval"}:
            return "time" if exact else ""
        if topic in {"pickup", "driver"}:
            return "driver" if "who" in rest else "pickup"
    if topic in _WEEK:
        return "other" if topic == "cat" and exact else topic
    return topic if found else ""


def _named(text: str, who: str) -> bool:
    return bool(re.search(rf"\b{re.escape(who.lower())}\b", text))


_MEAL_DETAIL = re.compile(
    r"\b(?:menu|what (?:we're|we are|are we|we'll|will we|am i|i'm) (?:having|eating|being served)|"
    r"what(?:'s| is) (?:being served|for lunch|to eat)|what (?:food|dish|meal))\b")
_RELATIVE_DAY = re.compile(r"\b(?:day (?:after|before)|same day as|following day|next day)\b")


def _home_visitor(text, plan, now):
    """A date alone can identify a visitor only if the plan has a unique event."""
    if not re.search(r"\b(?:who(?:'s| is| will be)|(?:have i got|is(?: there)?|am i expecting) (?:any|some)(?:one|body))"
                     r" (?:coming|calling|visiting|popping|due)\b", text):
        return ""
    if re.search(r"\b(?:before|after|instead|not|except|next week|cancelled|isn't|won't|over lunchtime)\b",text):
        return ""
    if re.search(r"\b(?:to|at) (?!mine\b|my (?:home|house|place)\b|see me\b|me\b|help me\b)",text):
        return ""
    dates = find_days(text, now)
    if not dates:
        return ""
    for a,b in zip(dates,dates[1:]):
        if not re.search(r"\b(?:sorry|rather|actually|i mean|no)\b",text[a[1]:b[0]]):
            return "other"
    day = dates[-1][2]
    matches = [k for k in ("carer","visit","cat","lunch") if plan[k]["day"] == day]
    return "carer" if matches == ["carer"] else "other"


def _calendar(text, last, plan, now, clinic, carer, cat, lunch):
    """Answer only relations that follow from the recorded dates for this week."""
    dates = {k: DAYS.index(plan[k]["day"]) for k in ("carer", "cat", "lunch", "visit")}
    topics = {"visit":"day", "carer":"carer", "cat":"cat", "lunch":"lunch"}
    events = [k for k, present in (("visit",clinic), ("carer",carer), ("cat",cat), ("lunch",lunch)) if present]
    if not events and re.fullmatch(
            r"(?:please |so |and )?who(?:'s| am i| is| do i| will i)(?: i)? (?:see|seeing|coming|visiting|due)(?: to see me| here)? (?:today|tomorrow|on \w+|\w+)(?: please)?", text):
        names = {d for d in DAYS if _named(text, d)}
        for offset, word in enumerate(("today", "tomorrow")):
            if _named(text,word):
                names.add(DAYS[(now.weekday()+offset) % 7])
        if names and [k for k in dates if plan[k]["day"] in names] == ["carer"]:
            return "carer"
        if names:
            return "other"
    # Select by date only for a time question about a different visit.
    ref = "visit" if last in _CLINIC | {"driver", "pickup", "interval"} else last
    if ref in dates and len(events) == 1 and ref != events[0] and re.search(
            r"\b(?:that same day|same day as (?:it|that)|on (?:that|the same) day or|day before or (?:the day )?after|"
            r"(?:same|different) day (?:from|as|for|to)|day (?:before|after) (?:that|it)|(?:the )?(?:next|following) day)\b", text):
        a,b = sorted((ref,events[0]),key=dates.get)
        return "order:" + a + ":" + b
    offset = re.search(r"\b(?:the )?day (before|after)\b", text)
    if ref in dates and offset and re.search(r"\b(?:what time|when|which time)\b",text) and (
            carer or lunch or re.search(r"\b(?:visit|visitor|calling round|coming over)\b", text)):
        target = dates[ref] + (1 if offset[1] == "after" else -1)
        choices = [k for k,v in dates.items() if v == target and (not events or k in events)]
        if len(choices) == 1 and choices[0] != "cat":
            return topics[choices[0]]
        return "other"
    if len(events) == 2 and re.search(
            r"\b(?:comes? first|comes? earlier|which (?:one )?is (?:first|earlier)|which happens? first|same day|before or after)\b",text):
        a,b = sorted(events,key=dates.get)
        if dates[a] == dates[b] and "same day" not in text:
            return "other"
        return "order:" + a + ":" + b
    if last.startswith("order:") and len(events)==1 and re.search(
            r"\bwhich (?:of (?:those|these|them)|one)\b.*\b(?:on the day|same day)\b",text):
        matches = [k for k in last.split(":")[1:] if dates[k] == dates[events[0]]]
        if len(matches) == 1:
            return topics[matches[0]]
        return "other"
    return ""


def resolve(said: str, heard: Heard, turns: list[dict], plan: dict, now, *, unsure=False) -> None:
    """Route the requested fact, retaining the previous subject only when justified."""
    if heard.flag or not said.strip():
        return
    text = said.lower().replace("’", "'").strip(" .,?!")
    if turns and turns[-1].get("topic") == "now" and re.fullmatch(
            r"(?:and |so )?(?:what(?:'s| is) (?:the )?time|what time is it)(?:,? (?:then|now|please|love))*",text):
        heard.question, heard.same, heard.days = "now", 0, []
        return
    if _CLOCK.search(text) and not (_VISIT.search(text) or re.search(r"\b(?:appointment|clinic)\b",text)):
        heard.question, heard.same = "now", 0
        return
    previous = turns[-1] if turns else {}
    last = "" if previous.get("unknown") or previous.get("by") else previous.get("topic", "")
    clinic = bool(_VISIT.search(text) or re.search(r"\b(?:appointment|hospital visit|eye test)\b", text))
    named_ride = bool(_RIDE.search(text) or _named(text, plan["visit"]["driver"]))
    asking = bool(re.search(r"\b(?:who|where|what|which|when|how|time|day|is|are|do|does|will|can|remind|tell|coming|arriving)\b", text))
    family = heard.same and heard.checked
    def choose(topic):
        heard.question = topic
        if topic != "other":
            heard.same = 0
        if topic not in {"day", "time"}:
            heard.days = []

    if not family and not unsure and heard.relation != "reject":
        confirmed = clarify.route(text, turns, plan, now)
        if confirmed:
            choose("clarify:declined" if confirmed == "other" and last.startswith("clarify:") else confirmed)
            return
    if unsure and last.startswith("clarify:"):
        choose("other")
        return

    if re.fullmatch(r"(?:please |could you |can you |sorry )*(?:one more time|say (?:it|that) again|repeat (?:it|that)|pardon)(?: please)?", text):
        if last in _WEEK | _CLINIC | {"interval", "previous_day", "driver", "pickup"}:
            choose(last)
            return

    hospital_context = last in _CLINIC | {"driver", "pickup", "interval", "previous_day"}
    at_lunch = bool(re.search(r"\b(?:lunch|luncheon|midday meal|sunday roast)\b", text))
    carer = _named(text, plan["carer"]["who"]) or bool(re.search(r"\b(?:carer|care worker|home help)\b", text))
    cat = _named(text, plan["cat"]["who"]) or bool(re.search(r"\b(?:cat|biscuit|kitten)\b", text))
    if not family:
        host = plan["lunch"]["who"]
        # A question about a missing detail doesn't cancel the underlying meal.
        # Recover only that event, for an explicit date comparison, one turn later.
        if previous.get("unknown") and len(turns)>1 and turns[-2].get("topic")=="lunch" and (
                _MEAL_DETAIL.search(previous.get("said","").lower().replace("’", "'"))
                and clinic and not (at_lunch or carer or cat or named_ride)
                and _RELATIVE_DAY.search(text) and re.search(r"\b(?:it|that|lunch)\b",text)):
            last = "lunch"
        if (at_lunch or last=="lunch" or _named(text,host)) and _MEAL_DETAIL.search(text):
            choose("other")
            return
        if not (clinic or carer or cat or named_ride) and _named(text,host) and re.search(
                r"\b(?:whose (?:place|home|house)|where (?:is|are) we (?:going|eating)|mine or hers|hers or mine)\b",text):
            choose("lunch")
            return
        if not (clinic or carer or cat or named_ride or at_lunch) and re.search(
                r"\bwho(?:'s| is| am i| will i| do i) (?:coming|due|seeing|visiting|see)\b", text):
            person = _calendar(text,last,plan,now,clinic,carer,cat,at_lunch)
            if person:
                choose(person)
                return
        if clinic and last in _WEEK and not (at_lunch or carer or cat or named_ride) and (
                _RELATIVE_DAY.search(text) and re.search(r"\b(?:it|that)\b", text)):
            first,second = sorted((last,"visit"), key=lambda k: DAYS.index(plan[k]["day"]))
            choose("order:" + first + ":" + second)
            return
        if not (carer or named_ride or clinic or at_lunch or cat or unsure):
            visitor = _home_visitor(text,plan,now)
            if visitor:
                choose(visitor)
                return
        # Being on duty that day does not prove simultaneous attendance.
        if cat and re.search(r"\bwho(?:'s| is| will be| will) (?:feed|feeding|looking after|minding)\b",text) and re.search(
                r"\b(?:while|during)\b", text) and not re.search(r"\b(?:sorry|actually|rather|instead|not|except)\b", text):
            choose("cat")
            return
        # A time of arrival cannot establish how long a visit lasts.
        if re.search(r"\b(?:will|would|is|was)\b.*\b(?:be|stay|here|there)\b.*\b(?:over (?:lunchtime|lunch|dinner|night)|through|until|till|still|during)\b",text):
            choose("other")
            return
        # A request about doing "that" refers to the most recent activity.
        # Feeding has a named person and day but no scheduled time.
        if last=="cat" and not (clinic or carer or at_lunch or named_ride) and re.search(
                r"\b(?:time|hour|when exactly)\b.*\b(?:do|doing|done|feed|feeding)\b",text):
            choose("other")
            return
        if last=="lunch" and not (clinic or carer or named_ride or cat) and re.search(
                r"^(?:and |so )?(?:what|which) time (?:are|will|do|shall) we (?:be )?(?:eat|eating|have lunch)(?: there| then| again| please)*$",text):
            choose("lunch")
            return
        # A comparison needs both operands. An unresolved prior time cannot be
        # reconstructed from the one known pickup time in the next question.
        if (previous.get("unknown") or last == "cat") and re.search(
                r"\b(?:that|it|she|he|then|done|finished)\b", text) and re.search(
                r"(?<!day )\b(?:before|after|earlier than|later than|by the time|by then)\b", text):
            choose("other")
            return
        if hospital_context and re.fullmatch(
                r"(?:and |so )?where (?:have i got to |do i (?:need to |have to )?|am i supposed to )go"
                r"(?: for (?:it|that))?(?:,? (?:then|again|please))*", text):
            choose("place")
            return
        if clinic and not (carer or cat or at_lunch or named_ride) and re.search(
                r"\b(?:going|(?:want|wanted|need|needed) me) (?:in )?for (?:my |the )?(?:eyes|eye test|eye appointment)\b", text):
            if heard.question in {"now", "day", "other", "unsupported", ""} and (
                    re.search(r"\b(?:is it still|what day|when|today|tomorrow)\b", text) or any(_named(text, d) for d in DAYS)):
                choose("day")
                return
        host = re.escape(plan["lunch"]["who"].lower())
        if re.fullmatch(rf"what (?:am i|are we) doing with {host}(?: this week(?:end)?| on \w+)?", text):
            choose("lunch")
            return
        if last in {"carer", "lunch"} and not (clinic or cat or carer or at_lunch or named_ride) and re.fullmatch(
                r"(?:(?:are we eating |will i need to go out,? or is it )?at )?"
                r"(?:mine|hers|my place|her place)(?: or (?:at )?(?:mine|hers|my place|her place))?", text):
            choose(last)
            return
    if not family and re.search(r"\b(?:appointment|visit|session|lunch|meeting|it|that)(?:'s| is| be| all| going to be)* over\b", text):
        choose("other")
        return
    if not family and not unsure and heard.detail:
        # Detect specific names locally. Neither the family plan nor previous
        # utterances have to be disclosed to resolve a numbered reference.
        focus = _REPAIR.split(text)[-1] if heard.repair else text
        explicit = {k for k in _WEEK if _named(focus,plan[k]["who"])}
        if _VISIT.search(focus) or re.search(r"\b(?:appointment|doctor|clinic|consultant)\b",focus):
            explicit.add("visit")
        if _RIDE.search(focus) or _named(focus,plan["visit"]["driver"]):
            explicit.add("ride")
        for key, pattern in (("cat", r"\b(?:cat|kitten|biscuit)\b"), ("carer", r"\b(?:carer|home help)\b"),
                             ("lunch", r"\b(?:lunch|luncheon)\b")):
            if re.search(pattern,focus):
                explicit.add(key)
        cross_ride = (heard.question in {"pickup", "driver"} and
                      (explicit & _WEEK or (last in _WEEK and not explicit and
                                            re.search(r"\b(?:there|too|for that|as well)\b",focus))))
        if cross_ride:
            choose("other")
            return
        resolved = binding.bind(heard, turns, explicit)
        if resolved:
            choose(resolved)
            if heard.repair:
                heard.days = []
            return
    if not family and (last or previous.get("unknown") or _REPAIR.search(text) or cat or at_lunch or carer):
        if re.search(r"\b(?:finish(?:es)?|ends?|lasts?|duration|leaves?|leaving|how long .* stay)\b", text):
            choose("other")
            return
        if heard.question not in {"where", "worry", "go_home", "thanks", "missed", "ready", "home", "previous_day", "interval"}:
            fragment = _fragment(text, last, plan, previous.get("unknown"))
            if fragment:
                choose(fragment)
                if _REPAIR.search(text):
                    heard.days = []
                return
    calendar_topic = "" if family else _calendar(text,last,plan,now,clinic,carer,cat,at_lunch)
    if calendar_topic:
        choose(calendar_topic)
        heard.days = []
        return
    if last == "carer" and not (family or named_ride or clinic or cat or at_lunch) and re.search(
            r"\b(?:go (?:out|anywhere|somewhere|over to hers) to (?:see|meet) her|"
            r"she (?:coming|come) (?:here|over|to (?:mine|me|my (?:place|home)))|am i going to hers)\b",text):
        choose("carer")
        return
    if carer and not (family or named_ride or clinic or cat or at_lunch) and re.search(
            r"\b(?:need to|have (?:i got |to )?|got to|should i|do i)\b.*\b(?:be up|wake up|get up|get ready|be ready)\b",text):
        choose("carer")
        return
    if last == "cat" and re.search(r"\b(?:by the time|before|after|by then|earlier|later)\b", text) and re.search(
            r"\b(?:she|feeding|it|done|cat|finished)\b", text):
        choose("other")
        return
    if re.search(r"\b(?:which|what|name of the) (?:clinic|hospital|department)\b", text) and (clinic or hospital_context):
        choose("place")
        return
    old = bool(re.search(r"\b(?:originally|(?:was|wasn't) .{0,50}(?:meant|supposed) to be|original (?:day|date)|used to be|before (?:it|they|the change)|moved? (?:it |that )?from|changed? (?:it |that )?from|previous day|old date)\b", text))
    if old and (clinic or hospital_context) and not (at_lunch or cat or carer):
        choose("previous_day")
        return
    if clinic and not (at_lunch or carer or cat or named_ride):
        if re.search(r"\b(?:what|which) day is it now\b", text):
            choose("previous_day" if any(_named(text,d) for d in DAYS) else "day")
            return
        if re.search(r"\b(?:what|which) time(?:'s| is| was)? (?:my |the |that )?(?:appointment|visit|eye clinic|eye test)\b", text):
            choose("time")
            return
    if (last in _WEEK or at_lunch or clinic or hospital_context) and re.search(
            r"\b(?:when|what time|how late)\b.*\b(?:back home|home again|get home|be home|return)\b", text):
        choose("other")
        return
    if not family and not (clinic or cat or carer) and _named(text,plan["lunch"]["who"]) and re.fullmatch(
            r"what (?:was it |is it |did )?[\w '-]+ (?:invite|invited|asked) me (?:to|over for)", text):
        choose("lunch")
        return
    # A lift is recorded for one visit only. Never carry it across to lunch,
    # the carer's arrival, or an unrelated destination.
    if (named_ride or re.search(r"\b(?:lift|ride|drop me|take me|drive|ride there)\b", text)) and not clinic:
        if at_lunch or carer or cat or (last in _WEEK and re.search(
                r"\b(?:there|that day|as well|for that|afterwards|too|with her)\b", text)):
            choose("other")
            return
    if re.search(r"\b(?:how long|how many hours|what time.*(?:leaving|going home)|stay until)\b", text) and (
            carer or at_lunch or (last in _WEEK and not clinic and not named_ride)):
        choose("other")
        return
    # Don't use an appointment as the answer to something we don't have on file.
    if heard.question == "unsupported" or re.search(
            r"\b(?:birthday|birth date|phone number|postcode|post code|street address|surname|last name|what (?:shall|should) i wear|"
            r"how (?:long|far) (?:is|does|will) (?:it|the (?:trip|drive|journey|ride)|that) take|"
            r"what (?:food|colour|color|breed|bus|route)|what(?:'s| is) (?:on )?the menu|"
            r"why (?:did|was|has|have|is|are)|how much (?:is|will|does))\b", text):
        choose("other")
        return
    if heard.relation == "repeat" and last in _WEEK | _CLINIC | {"driver","pickup","interval","previous_day"}:
        choose(last)
        return
    if (hospital_context or clinic or named_ride) and not (carer or at_lunch or cat):
        if re.search(r"\b(?:how many minutes|how (?:much time|long|early)|gap|time difference)\b", text) and re.search(
                r"\b(?:before|from|between|until|till|earlier|after|apart|in between|in advance)\b", text):
            choose("interval")
            return
        if re.search(r"\b(?:return|back home|home afterwards|take me home|get home|bring me (?:back|home))\b", text):
            choose("home")
            return
        if re.search(r"\b(?:which (?:place|building|department|clinic|hospital)|where (?:are we|is it|do we|am i going)|name of (?:the|that) (?:place|clinic|hospital))\b", text):
            choose("place")
            return

    if not family and any(_named(text, name) and re.search(rf"\b{re.escape(name.lower())}'s \w+",text)
                          for name in (plan["carer"]["who"], plan["visit"]["driver"], plan["lunch"]["who"])):
        if not re.search(r"\b(visit|arrival|appointment|lunch|place|home|car|coming|picking)\b", text) and not (
                carer and re.search(rf"\bto {re.escape(plan['carer']['who'].lower())}'s\b.*\bcome (?:here|to me)\b", text)):
            choose("other")
            return
    if not family and asking:
        if at_lunch and not clinic and not cat and not carer:
            choose("lunch")
            return
        if carer and not clinic and not cat and not at_lunch:
            choose("carer")
            return
        if cat and not clinic and not at_lunch and not carer and re.search(r"\b(?:feed|feeds|fed|feeding|looking after|who|when|time|day|mind|minding|care)\b", text):
            choose("other" if re.search(r"\b(?:what time|hour|how often|which food)\b",text) else "cat")
            return
    if last in _WEEK and not (named_ride or clinic or at_lunch or cat or carer) and not family:
        if last == "lunch" and re.search(r"\bwhen (?:are we|will we be) (?:having|eating) (?:that|it)\b",text):
            choose("lunch")
            return
        if last == "cat" and re.search(r"\b(?:time|hour|how often|how much|when exactly)\b", text):
            choose("other")
            return
        if re.search(r"\b(?:what time (?:should|can|do) i expect (?:her|him)|what time (?:are|will) we (?:eat|eating)|"
                     r"where (?:is|are|will) (?:it|we|that)|whose (?:home|house|place)|at (?:mine|hers)|"
                     r"what(?:'s| is) (?:her|his) name|who (?:will|is|was|am i)|who's (?:that|coming|doing)|"
                     r"what about (?:the )?(?:time|day)|(?:she|he) (?:due|arriving|coming))\b",text):
            if last != "cat" or "who" in text:
                choose(last)
                return

    predicted = heard.question
    _resolve_time(said, heard, turns, plan, now)
    if heard.relation == "follow" and last and not family and predicted in _WEEK | _CLINIC | {"driver","pickup","interval","previous_day"}:
        if (predicted == last or (hospital_context and predicted not in _WEEK)) and heard.question in {"other","now",""}:
            choose(predicted)


def _resolve_time(said: str, heard: Heard, turns: list[dict], plan: dict, now) -> None:
    """Only the immediately preceding, resolved plan question is a usable referent.

    The plan supplies the actual weekday and time later. Dates in the follow-up
    are alternatives Joan is asking about, not corrections to her hospital day.
    """
    text = said.lower().replace("’", "'").strip(" .,?!")
    if not text or heard.flag or _CLOCK.search(text):
        return
    previous = turns[-1] if turns else {}
    last = "" if previous.get("unknown") or previous.get("by") else previous.get("topic", "")
    # Only infer a visitor when exactly one event on that day fits.
    visit = plan["visit"]
    if re.search(r"\bwho(?:'s| am| is| do| will).*\b(?:see|seeing|coming|calling|visiting|due)\b", text):
        days = {d for d in DAYS if _named(text, d)}
        for offset, word in enumerate(("today", "tomorrow")):
            if _named(text, word):
                days.add(DAYS[(now.weekday() + offset) % 7])
        if len(days) == 1 and not re.search(r"\b(?:hospital|clinic|lunch|cat|lift|pick)\b", text):
            choices = [k for k in ("visit", "carer", "cat", "lunch") if plan[k]["day"] in days]
            if choices == ["carer"]:
                heard.question, heard.same = "carer", 0
                return
    if last == "carer" and re.search(r"\b(?:coming here|her place|my place|over to hers|come to me)\b", text):
        heard.question, heard.same = "carer", 0
        return
    if last in {"driver", "pickup", "time"} and re.search(
            r"\b(?:how long|how many minutes|how much time|gap)\b.*\b(?:till|until|between|before|from)\b", text) and re.search(
            r"\b(?:appointment|visit|clinic|hospital)\b", text):
        heard.question, heard.same = "interval", 0
        return
    if _named(text, visit["day"]) and re.search(r"\b(?:two|both) times\b", text) and re.search(r"\b(?:earlier|first)\b", text):
        if not any(plan[k]["day"] == visit["day"] for k in ("carer", "lunch")):
            heard.question, heard.same = "time", 0
            return
    timing = _WHEN.search(text)
    clinic = _VISIT.search(text)
    words = set(re.findall("[a-z]+", text)) - _TIMING
    # A named appointment elsewhere isn't necessarily the one in the plan.
    if words and words <= {"doctor", "doctors", "visit", "appointment", "clinic"}:
        return
    ride = _RIDE.search(text)
    if ride and timing and not re.search(r"\b(home|back|return)\b", text):
        # "No, I meant when am I being picked up?" asks for the lift first.
        driver = re.escape(plan["visit"]["driver"].lower())
        rest = re.sub(rf"\b{driver}\b", " ", _RIDE.sub(" ", text))
        extra = set(re.findall("[a-z]+", rest)) - _TIMING - {"appointment", "visit", "clinic"}
        if clinic or not extra:
            heard.question, heard.same = "pickup", 0
        elif heard.question in {"day", "time", "pickup", "driver"}:
            heard.question = "other"
        return
    if clinic or ride or heard.question in {"where", "worry", "go_home", "thanks", "home"}:
        return
    if re.search(r"\b(lunch|carer|cat|biscuit|roast)\b", text) or any(
            _named(text, plan[k]["who"]) for k in _WEEK) or _named(text, plan["visit"]["driver"]):
        return
    # The listener may call any new event a visit just because it has a day.
    # Keep same_as available here for an independently matched family answer.
    if words:
        # An event schedule is not a request to read the bedside clock.
        if heard.question == "now" and re.search(
                r"\b(?:which|what) (?:day|time)(?: of (?:the )?\w+)? (?:do|does|did|will|can|should)\b", text):
            heard.question = "other"
        if heard.question in {"day", "time", "place"}:
            heard.question = "other"
        return
    if not (timing or heard.days) or heard.question in {"ready", "missed"}:
        return
    if heard.question == "now" and not re.search(r"\b(that|then|she|he|her|him)\b", text):
        return
    if not turns and not re.search(r"\b(that|she|he)\b", text):
        return
    # A turn consisting just of time words cannot identify a family record.
    heard.same = 0
    if last in _WEEK:
        heard.question = last
        heard.days = []
    elif last in {"pickup", "driver"}:
        heard.question = "pickup"
    elif last in _CLINIC:
        heard.question = "time" if "time" in text else "day"
    else:
        heard.question = "other"

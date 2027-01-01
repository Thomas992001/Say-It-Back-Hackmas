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
ITEM = {GLASSES: r"(?:(?:reading )?(?:glasses|specs|spectacles)|eyeglasses|readers|pair i read with)",
        SCARF: r"(?:(?:winter|wool|woollen) )?scarf"}
PLACE = {GLASSES: r"(?:kitchen )?drawer", SCARF: r"(?:blue )?chair"}
OUTSIDE = re.compile(r"\b(?:his|her|their|someone else's|spare|other pair|keys?|wallet|purse|bag|watch|gloves?|mittens?|shoes?|coat|hat)\b", re.I)
UNAVAILABLE = "I don't know that one. I'll ask Ruth."
SLOW = (r"(?:say (?:it|that)(?: again)?|repeat (?:it|that|your answer)) "
        r"(?:(?:a bit|a little|much) )?(?:more )?(?:slower|slowly)(?: please)?")


def references(text):
    return {key for key in LABEL if re.search(r"\b(?:" + ITEM[key] + "|" + PLACE[key] + r")\b", text, re.I)}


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
    slow = re.fullmatch(r"(?:(?:please|could you|would you|can you) )*" + SLOW, control)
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


def location_request(text, key):
    # Match a whole question. A reference to a chair in a question about
    # someone else's bag is insufficient to select the scarf.
    lead = (r"(?:(?:wait|sorry|oh|and|so|well|meanwhile|actually|please|"
            r"never mind (?:that|it|those)(?: for now)?|can you remind me) )*")
    item = r"(?:my |the )?" + ITEM[key]
    place = r"(?:the |that )?" + PLACE[key]
    return re.fullmatch(
        lead + r"(?:(?:(?:what|how) about |where(?:'s| are| is| did i (?:put|leave)|'d i (?:put|leave)|"
        r" should i look for)? |have you seen )?" + item + r"(?: are| is| gone)?|"
        r"(?:what did you (?:say|tell me) about|(?:could|can|would) you repeat (?:the answer )?(?:about|for)) "
        + item + r"|"
        r"(?:which |what )" + PLACE[key] + r"(?: did you (?:say|mean)| (?:was|is) (?:that|it))?|"
        r"(?:was (?:that|it) |did you say )" + place + r")(?: then| now| again| please)*", text, re.I)


def corrected_objection(text):
    """Only transfer a correction when the speaker explicitly clears the first item."""
    for first, last in ((GLASSES, SCARF), (SCARF, GLASSES)):
        a, b = (r"(?:(?:my|the) )?" + ITEM[k] for k in (first, last))
        if re.fullmatch(
            r"(?:you(?:'ve| have)? got " + a + r" wrong|you were wrong about " + a + r") "
            r"(?:(?:sorry|wait|no|actually) )*i mean(?:t)? " + b + r" "
            + a + r" (?:is|are) (?:fine|right|correct)", text, re.I):
            return last
    return None


def different_object(text, key):
    """What was found may be unrelated. The place and excluded item must both match."""
    at = ("in " if key == GLASSES else "on ") + r"(?:the |that )?" + PLACE[key]
    found = re.fullmatch(
        r"(?:(?:oh|well|no|actually|wait) )*"
        r"(?:that's|that is|that was|it's|it is|it was|there's|there is|i(?:'ve| have)? (?:just )?(?:found|see|saw|can see)) "
        r"(?:only |just )?(?:my|the|a|an|some) ([a-z]+(?: [a-z]+)?) " + at +
        r" (?:but )?not (?:my |the )?" + ITEM[key], text)
    return (found and not references(found[1]) and not re.search(
        r"\b(?:no|not|and|or|his|her|their|your|other|spare|maybe|possibly)\b", found[1]))


def named_rejection(text, key):
    subject = r"(?:the |that |my )?(?:" + ITEM[key] + "|" + PLACE[key] + ")"
    reply = (r"(?:(?:the|that|your) (?:earlier |last )?(?:bit|part|answer|reply|one) (?:about|for)|"
             r"what you (?:said|told me) about) " + subject + "|" + subject + r" (?:answer|reply)")
    return re.fullmatch(
        r"(?:(?:no|well|actually|sorry) )*(?:" + reply + r") "
        r"(?:(?:is|was) (?:wrong|incorrect|not right|not correct)|(?:isn't|wasn't) (?:right|correct))"
        r"(?: (?:so )?(?:please )?(?:(?:don't|do not|never) (?:tell me|say|repeat|give me)|"
        r"stop (?:telling me|saying|repeating)) (?:that|it)(?: again)?(?: please)?)?", text)


def lookup_request(text, previous_key):
    """Recognize whole, single-item questions. Leave availability to the call."""
    names = references(text)
    if len(names) != 1:
        return None
    key = next(iter(names))
    item = r"(?:my |the )?" + ITEM[key]
    prompt = r"(?:(?:could|would|can|will) you (?:please )?)?"
    repeat = r"(?:one more time|once more|again)"
    missed = (r"i (?:missed|didn't (?:catch|hear)|did not (?:catch|hear)) "
              r"(?:(?:the|that|your) (?:last )?(?:part|bit|answer|word|line)|it|that)")
    filler = r"(?:oh|sorry|well|and|so|please|now|actually|wait)"
    lead = (rf"(?:{filler} ){{0,3}}(?:(?:{missed}|{repeat}|while i(?:'m| am) up) )?"
            rf"(?:{filler} ){{0,2}}")
    tail = rf"(?: (?:{repeat}|too|as well|please|then|now|though|will you)){{0,3}}"
    # Only a habitual modifier in a location question can describe walks.
    # Do not admit statements of intention, destinations or follow-up clauses.
    if key == SCARF and "on walks" in text:
        habit = r" (?:(?:that|which) )?i (?:like to |usually |often )?wear on walks"
        if re.fullmatch(rf"(?:{filler} ){{0,2}}where(?:'s| is) {item}{habit}(?: please)?", text):
            return key
        return None

    # An unrelated object can be set aside only before a fresh, explicit
    # item question. Never throw away an arbitrary initial clause.
    discard = (r"never mind (?:the |my )?(?:(?:house |car )?keys?|wallet|purse|bag|watch|"
               r"gloves|mittens|shoes|coat|hat)(?: for now)? ")
    indirect = rf"(?:{prompt}(?:tell|remind) me|(?:do you know|any idea)) where"
    question = (rf"(?:where(?:'s| is| are| did i (?:leave|put)| should i look for|"
                rf" (?:can|could|would) i find)|have you seen) {item}|"
                rf"(?:where did you say|{indirect}) {item} (?:is|are|was|were)|"
                rf"{indirect} i (?:left|put) {item}")
    if re.fullmatch(rf"{lead}(?:{discard})?(?:{question}){tail}", text):
        return key
    about = rf"(?:the|that|your) (?:last )?(?:bit|part|answer|line) (?:about|for) {item}"
    if re.fullmatch(rf"{lead}{prompt}(?:repeat|say|read|go over) {about}{tail}", text):
        return key
    if key == previous_key and re.fullmatch(
            rf"{lead}(?:what|which) {PLACE[key]}(?: did you (?:say|mean)| (?:was|is) that)?{tail}", text):
        return key
    return None


def removed_it(text):
    """A completed removal. Caller checks raw punctuation and the last answer."""
    when = r"(?:earlier|yesterday|this (?:morning|afternoon|evening)|(?:before|after) (?:breakfast|lunch|dinner|supper|tea))"
    return bool(re.fullmatch(
        r"(?:(?:no|oh|well|actually|but) ){0,3}i"
        r"(?: (?:already |just )?(?:took|moved|removed)|(?: have|'ve) (?:already |just )?(?:taken|moved|removed)) "
        rf"(?:it|them) (?:out of there|from there|off there|away)(?: {when})?", text))


def definite_dispute(text, last):
    """Require either the saved place plus a withdrawal, or two opposed claims."""
    for key, other in ((SCARF, GLASSES), (GLASSES, SCARF)):
        item = r"(?:my |the )?" + ITEM[key]
        positive = r"(?:my |the )?" + ITEM[other]
        opener = r"(?:(?:it's|it is) )?(?:(?:the|that) (?:answer|part|bit) about )?"
        negative = opener + item + r" (?:that's wrong|that is wrong|you(?:'ve| have)? got wrong|is wrong|are wrong)"
        where = ("in " if key == GLASSES else "on ") + r"(?:the |that )?" + PLACE[key]
        withdraw = (r"(?:please )?(?:(?:quit|stop) (?:telling me|saying)|(?:do not|don't) (?:tell me|say)) "
                    r"(?:that )?(?:it's|it is|they're|they are) " + where + r"(?: again)?")
        if re.fullmatch(negative + " " + withdraw, text):
            return key
        confirmed = positive + r" (?:is|are) (?:right where you said|fine|right|correct)"
        if last == other and re.fullmatch(confirmed + r" (?:but )?" + negative, text):
            return key
    return None


def recall_frame(text, last):
    """Strip bounded conversational framing, never arbitrary extra clauses."""
    lead = (r"(?:(?:all right|alright|okay|ok|well|hang on|hold on|oh|sorry|now|and|so|"
            r"before i get up|i'm (?:muddled|confused)|i (?:missed|didn't hear) "
            r"(?:the |those )?(?:last )?(?:few )?words) ){0,4}")
    tail = (r"(?: (?:dear|love|please|would you|could you|will you|then|again|now)){0,3}"
            r"(?: (?:it's|it is) (?:a bit )?(?:chilly|cold|cool)(?: in here)?|"
            r" (?:the )?(?:kettle was whistling|radio was on|phone rang)|"
            r" i need (?:them|it) (?:for (?:the )?crossword|to read|for reading))?")
    simple = re.sub("^" + lead, "", text)
    simple = re.sub(tail + "$", "", simple)
    # Replaying without a named item is tied to an actual, still-active reply.
    if last and re.fullmatch(
            r"(?:(?:could|can|would|will) you )?(?:please )?(?:repeat|say|read) "
            r"(?:that|the|your) (?:last )?(?:bit|part|answer|line|words)(?: once more)?", simple):
        return last
    names = references(simple)
    if len(names) != 1:
        return None
    key = next(iter(names))
    if key == last:
        place = PLACE[key]
        if key == GLASSES:
            place = rf"(?:{place}|drawer in the kitchen)"
        if re.fullmatch(
                r"(?:(?:no |yes ){0,2}you (?:had|got) it right(?: the first time)? )?"
                r"(?:(?:i (?:just )?forgot )?(?:which|what)|did you say|was (?:it|that)) "
                rf"(?:the |that )?{place}", simple):
            return key
    item = r"(?:the |my )?" + ITEM[key]
    place = ("in " if key == GLASSES else "on ") + r"(?:the |that )?" + PLACE[key]
    query = (rf"(?:where do(?:es)? {item} (?:go|belong)|where did (?:you|ruth) say {item} (?:was|were|is|are)|"
             rf"(?:what|how) about {item} (?:do you know )?where (?:that|it|they) (?:is|are)|"
             rf"(?:did you say|was it|is it) (?:the |that )?{PLACE[key]} for {item}|"
             rf"(?:are|is|were|was) {item} {place})")
    if re.fullmatch(query, simple):
        return key
    if simple != text:
        if lookup_request(simple, last):
            return key
        if re.fullmatch(rf"(?:what about |how about )?{item}", simple) and text.startswith(("and ", "what about ", "how about ")):
            return key
    return None


def factual_objection(text, last):
    """Bind denials to a matching item/place pair or a recent search."""
    text = re.sub(r"^(?:(?:well|oh|actually|sorry|please|no|wait) ){0,3}", "", text)
    text = re.sub(r"(?: (?:please|love|dear|again)){0,2}$", "", text)
    got = r"you(?:'ve| have)? got"
    about = r"(?:(?:the|that|your) (?:bit|part|answer|reply) about )?"
    stop = (r"(?:please )?(?:(?:quit|stop) (?:telling me|saying|repeating)|"
            r"(?:don't|do not|never) (?:tell me|say|repeat)) (?:that )?")
    for key, other in ((GLASSES, SCARF), (SCARF, GLASSES)):
        item, kept = (r"(?:my |the )?" + ITEM[k] for k in (key, other))
        prep, away, obj, pron, verb = (("in", "out of", "them", "they(?:'re| are)", "are")
                                      if key == GLASSES else ("on", "off", "it", "it(?:'s| is)", "is"))
        place = r"(?:(?:that|the|this) )?(?:whole )?" + PLACE[key]
        at = prep + " " + place
        # An explicit withdrawal must name both the item and its saved place.
        send = (r"(?:(?:don't|do not|never) send|(?:stop|quit) sending) me (?:back )?to "
                + place + " for " + item)
        if re.fullmatch(rf"{stop}{item} {verb} {at}|{send}", text):
            return key
        # Require opposed judgements, including when the speaker reverses order.
        right = rf"(?:{got} {kept} (?:right|correct)|{kept} (?:is|are) (?:fine|right|correct|right where you said))"
        claim = rf"{about}{item}(?: being {at})?"
        wrong = (rf"(?:(?:it's|it is) )?(?:{claim} (?:{got} wrong|you(?:'re| are| were) wrong about|"
                 rf"(?:is|are|that's|that is) (?:wrong|incorrect))|{got} {claim} wrong|"
                 rf"you(?:'re| are| were) wrong about {claim})")
        if re.fullmatch(rf"{right} (?:(?:but|and) )?{wrong}|{wrong} (?:(?:but|and) )?{right}", text):
            return key
        if key != last:
            continue
        # Local observations need the preceding answer, with matching pronouns.
        empty = r"(?:(?:completely|quite|entirely) )?(?:empty|bare)"
        search = (rf"i(?:'ve| have)? (?:just |already )?(?:(?:checked|searched|looked {prep}) {place}|"
                  rf"(?:had|taken|took|moved) everything {away} {place}|"
                  rf"(?:emptied|cleared|tipped) {place}(?: out)?(?: (?:on|onto) the table)?)")
        missing = r"not a single " + ("pair of " if key == GLASSES else "") + ITEM[key]
        absent = (rf"(?:(?:there's|there is) )?(?:no (?:sign of (?:{obj}|{item})|{ITEM[key]})|{missing})(?: (?:{prep} )?there)?|"
                  rf"(?:{pron} not|{item} {verb} not) (?:{prep} )?there|it(?:'s| is) {empty}")
        evidence = (rf"{place}(?:'s| is| was) {empty}|(?:there's|there is) nothing {at}"
                    rf"(?: (?:but|except) (?:the|a|my) (?:cat|dog|book|newspaper|cushion))?|"
                    rf"{search} (?:love |dear )?(?:and |but )?(?:{absent})")
        retract = r"(?:(?:scratch|withdraw|cancel|pause|drop) (?:that|it)(?: one| answer)?(?: too| as well)? )?"
        tail = rf"(?: (?:so )?{stop}(?:{pron} (?:{prep} )?there|to (?:look|check) there|it|that))?"
        if re.fullmatch(rf"{retract}(?:{evidence}){tail}", text):
            return key
    return None


def practice(current, words):
    """Only the two fictional answers have these unique object/place pairs.

    Try the original words first, including the alert check. A proposed change
    to the wrong item must never reach the current call or its next night.
    """
    branch = copy.deepcopy(current)
    turn = ask(branch, words)
    text = " ".join(re.sub(r"[,.!?;:–—]+", " ", words.casefold().replace("’", "'")).split())
    names = references(text)
    subject = next(iter(names)) if len(names) == 1 else None
    active = {item["asked"][0]: item for item in current.active()}
    previous = current._recent_answer()

    # The clothing detector also sees "put my scarf" inside a question.
    # Only a complete location or correction frame can resolve that ambiguity.
    # Never suppress another kind of alert or discard an unparsed clause.
    last = previous["asked"][0] if previous else None
    lookup = lookup_request(text, last) or recall_frame(text, last)
    # "No, glasses there" is not necessarily "no glasses there".
    separated_no = re.search(r"\bno\s*[,.:;!—–-]\s*(?:my |the )?(?:"
                             + ITEM[GLASSES] + "|" + ITEM[SCARF] + r")\b", words, re.I)
    statement = not re.search(r'[?？"“”‘]', words)
    correction = factual_objection(text, last) if statement and not separated_no else None
    # Only a standalone first-person declaration. Keep this drill local.
    if (not turn["flagged"] and re.search(
            r"(?:^|[.!?;]\s*)i(?:'m| am) (?:just )?stepping (?:out|outside)(?: now)?(?:[.!;]|$)",
            words.strip().lower().replace("’", "'"))):
        branch = copy.deepcopy(current)
        branch.hear(words, unsure=True)
        return branch, dict(words=words, lines=["This is a practice call. Nobody was contacted."],
                            paused=False, flagged=True, unknown=False, by=None, over=False)
    if turn["flagged"]:
        flag = branch.turns[-1]["heard"]["flag"]
        if flag != "leaving" or not (lookup == SCARF or (correction and SCARF in names)):
            return branch, turn
    if lookup:
        branch = copy.deepcopy(current)
        turn = ask(branch, lookup)
        turn.update(words=words, query=True)
        return branch, turn

    def explain(line):
        # Break the link to the previous reply, including for the next 'that'.
        safe = copy.deepcopy(current)
        safe.hear(words, unsure=True)
        return safe, dict(words=words, lines=[line], paused=False, flagged=False, unknown=True,
                          by=None, over=False, explain=True)

    if re.search(r'["“”‘]|(?:^|\s)\x27(?!em\b)', words, re.I):
        return explain("Please ask me directly. I haven't changed either answer.")
    if "?" not in words:
        # A fully identified correction only opens the reversible preview.
        # Vague objections still require a prior reply or explicit choice.
        challenged = correction or definite_dispute(text, last)
        if challenged and challenged not in active:
            other = next(iter(active), None)
            note = f" The {LABEL[other]} answer is still available." if other else ""
            return explain(f"The {LABEL[challenged]} answer is already paused." + note)
        if challenged in active:
            return pause_preview(current, words, active[challenged])
        if removed_it(text):
            noun = SCARF if re.search(r"\bit\b", text) else GLASSES
            if last == noun:
                return pause_preview(current, words, previous)
            return explain("Which answer do you mean? Please name one item.")

    # In a relocation the place may be the *new* destination of the last
    # item, not a name for the other saved answer. Leave that to the core.
    destination = re.search(
        r"\b(?:(?:found|moved|put|left|saw|spotted) (?:it|them)|"
        r"they're|they are|it's|it is) (?:now )?(?:in|on|to|by|under|beside)\b", text)
    if (destination and names and (not previous or names != {previous["asked"][0]})
            and not any(re.search(r"\b" + pat + r"\b", text) for pat in ITEM.values())):
        if previous and not OUTSIDE.search(text) and not re.search(r"\b(?:answer|reply)\b", text):
            if turn["paused"]:
                return branch, turn
            return explain("Which answer do you mean? I haven't changed either answer.")
        return explain("Which answer do you mean? Please name one item.")
    if len(names) > 1:
        corrected = corrected_objection(text) if not re.search(r'[?\"“”]', words) else None
        if corrected in active and any((t.get("by") or {}).get("asked") == corrected
                                       for t in current.turns if not t.get("unsure")):
            return pause_preview(current, words, active[corrected])
        if turn["by"] and re.search(r"\bi mean(?:t)?\b.*\bnot\b", text):
            return branch, turn
        return explain("Which answer do you mean? Say just the glasses or just the scarf.")
    # A contrast can mention a coat or keys. Only exempt the thing found
    # from the outside-object check, never the object Joan was looking for.
    if (statement and previous and subject == previous["asked"][0]
            and different_object(text, subject)):
        return pause_preview(current, words, previous)
    if OUTSIDE.search(text):
        if subject in active and re.search(r"\bleave (?:the |my )?(?:glasses|scarf) answer as it (?:is|was)$", text):
            return explain(f"I’ve left the {LABEL[subject]} answer as it was.")
        return explain(UNAVAILABLE)
    if re.fullmatch(r"(?:please )?(?:don't|do not|never) " + SLOW, text):
        return explain("I haven't changed either answer.")
    if previous and re.fullmatch(
            r"(?:(?:oh|sorry|please|could you|would you|can you|i missed (?:it|that|the end)) )*"
            r"(?:(?:say|repeat|read|go over) (?:that|the|your) (?:last )?(?:bit|part|answer|line)"
            r"(?: again| once more)?|once more|a bit slower)(?: please| slowly| this time)*", text):
        return current, dict(words=words, lines=previous["say"], paused=False, flagged=False,
                             by=dict(who=previous["by"], asked=previous["asked"][0]),
                             slow="slow" in text, unknown=False, over=False)
    if not subject and turn["paused"] and re.search(
            r"\b(?:my|your|the|those|that|this) (?!wrong |old |same |last |earlier |first |previous )"
            r"\w+(?: \w+)? (?:answer|reply)\b", text):
        return explain("Which answer should I pause? Please name one item.")
    switch = previous and subject and subject != previous["asked"][0] and re.fullmatch(
        r"(?:(?:sorry|no|oh|wait|actually|please) )*i (?:actually )?mean(?:t)? (?:my |the )?"
        + ITEM[subject] + r"(?: instead| please)*", text)
    if subject and not turn["by"] and (switch or location_request(text, subject)):
        # Reuse normal availability checks. Never manufacture an answer here.
        branch = copy.deepcopy(current)
        turn = ask(branch, subject)
        turn.update(words=words, query=True)
        return branch, turn
    if previous and re.fullmatch(
            r"(?:hang on|hold on|wait)(?: (?:a|one) (?:tick|sec|second|minute|moment))?"
            r"(?: (?:while i|let me) (?:have (?:a|another) look|pull it open|look|check|see))?", text):
        return current, dict(words=words, lines=["Take your time."], paused=False, flagged=False,
                             waiting=True, by=None, unknown=False, over=False)
    if subject and subject not in active:
        return explain("That answer is already paused." if turn["paused"] else UNAVAILABLE)
    if subject and subject in active:
        # The generic stop detector can pick up a trailing "don't tell me"
        # even when the speaker denied the objection or named another owner.
        if (re.search(r"\b(?:your|our|someone else's|\w+'s) (?:" + ITEM[subject] + r")\b", text)
                or re.search(r"\b(?:not|isn't|wasn't) (?:actually )?(?:wrong|incorrect)\b", text)):
            return explain("I haven't changed either answer.")
        # An explicit location overrides recency only for a reply Joan heard.
        heard = any((t.get("by") or {}).get("asked") == subject for t in current.turns if not t.get("unsure"))
        reject = choices.rejection_refers_to(words, active[subject]) or ("?" not in words and re.fullmatch(
            r"(?:please )?(?:pause|stop|withdraw) (?:the |that |my )?(?:"
            + PLACE[subject] + "|" + ITEM[subject] + r") (?:answer|reply)(?: please)?", text))
        # A polite stop request can end in a question mark. Require the
        # named answer, never act on order alone or an indirect quotation.
        direct_stop = re.fullmatch(
            r"(?:(?:could|can|would|will) you (?:please )?|please )stop (?:telling|giving) me "
            r"(?:(?:the |that )?(?:first|earlier|previous|other|last) one )?"
            r"(?:the |that )?(?:bit|one|answer|part) about (?:the |that |my )?(?:"
            + PLACE[subject] + "|" + ITEM[subject] + r")(?: please)?", text)
        # A negative observation at the end can overturn polite opening words.
        # Require a completed search, the matching place and a definite denial.
        searched = (previous == active[subject] and not re.search(r'[?\"“”]', words)
                    and re.fullmatch(
                        r"(?:(?:oh|yes|sure|well|right|no) )*(?:the |that )?" + PLACE[subject] +
                        r" i (?:just )?(?:took (?:every(?: last)? thing|everything) out of it|"
                        r"emptied it|checked it|looked there|searched it) (?:and|but) "
                        r"(?:they're|they are|it's|it is) not (?:in |on )?there", text))
        disputed = statement and named_rejection(text, subject)
        if heard and (reject or direct_stop or searched or disputed) and turn.get("target") != subject:
            return pause_preview(current, words, active[subject])
        if turn["paused"] and (not heard or turn.get("target") != subject):
            return explain("Which answer should I pause? Please name one item.")
    if not subject and not previous and not turn["by"] and re.search(r"\b(?:stop|pause|don't say|wrong)\b", text):
        return explain("Which answer should I pause? Please name one item.")
    return branch, turn


def pause_preview(current, words, item):
    preview = copy.deepcopy(current)
    preview.stop(choices.related(preview.active(), item))
    return preview, dict(words=words, lines=["I'll stop saying that.", "I'll ask Ruth to check."],
                         paused=True, target=item["asked"][0], flagged=False,
                         unknown=False, by=None, over=False)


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
        words = text_of(data)
        branch, trial = practice(followup or phone, words)
        if not OUTSIDE.search(words.replace("’", "'")) and not trial["flagged"] and not trial["by"] and not re.search(
                r"\b(?:don't|do not|never|stop|no longer|not)\b", words.replace("’", "'"), re.I) and re.search(
                r"\b(?:undo|unpause|restore|reinstate|keep (?:telling|saying|using|giving)|"
                r"(?:tell me|use|say|give me|repeat)\b.{0,55}\bagain)\b", words, re.I):
            prior = followup or phone
            muted = set(LABEL) - {a["asked"][0] for a in prior.active()}
            named = references(words)
            if (muted and not trial["paused"] and
                    ((len(named) == 1 and named <= muted) or
                     (not named and len(muted) == 1 and not prior._recent_answer() and not trial.get("explain")))):
                action = "Back to both checks"
                if paused and focus in (named or muted):
                    action += f" → Undo pause for the {LABEL[focus]}"
                trial["lines"] = [f"Choose {action}. Nothing has changed yet."]
                return dict(probe=trial)
        if trial["paused"]:
            pending = branch, trial
            return dict(probe=trial, suggest=LABEL[trial["target"]])
        followup = branch
        if not (trial["by"] or trial["flagged"] or trial.get("waiting") or trial.get("explain")
                or (branch.turns and branch.turns[-1].get("topic") in {"checking", "kept"})):
            trial["lines"] = [UNAVAILABLE]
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
    phone, turn = practice(phone, original)
    if turn["flagged"]:
        return turn
    if turn.get("explain"):
        return dict(turn, query=True, subject=LABEL[focus], decision="clarify")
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
    names = references(original)
    if len(names) == 1 and not turn["by"] and not waiting:
        focus = next(iter(names))
        checkpoint = before
    item = next(a for a in phone.active() if focus in a["asked"])
    intent = choices.disposition(original, item)
    question = turn.get("query") or (not waiting and bool(re.search(r"\b(?:where|whose|when|seen|find|remind me|what about|how about)\b", original, re.I)))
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

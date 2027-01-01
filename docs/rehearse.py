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
    line = Call(plan, "night", copy.deepcopy(plan))
    line.dialogue = Dialogue()
    return line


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


def revise(text, heard):
    """Only a complete replacement question or two opposed instructions."""
    names = references(text)
    if not names:
        return None
    lead = r"(?:(?:oh|well|sorry|wait|actually|please|hang on|hold on|love|dear) ){0,4}"
    change = r"(?:(?:oh|no|wait|sorry|actually|hang on|hold on) ){0,4}"
    tail = r"(?: (?:please|again|then|now|instead|love|dear)){0,3}"
    mean = r"i (?:actually |really )?mean(?:t)? "
    ask = r"(?:where(?:'s| is| are| did i (?:leave|put)| can i find)|have you seen|what about|how about) "
    about = r"(?:(?:the|your|that) )?(?:answer|reply|bit|part|one) (?:about|for) "
    stop = r"(?:stop|quit) (?:using|repeating|giving me|telling me(?: about)?|saying)"
    item = {k: r"(?:my |the )?" + ITEM[k] for k in ITEM}
    def question(k):
        verb = "are" if k == GLASSES else "is"
        return (rf"(?:{ask}{item[k]}|(?:where did you say|(?:can you tell me|do you know) where) "
                rf"{item[k]} {verb})")
    def answer(k):
        ref = rf"(?:the |that |my )?(?:{ITEM[k]}|{PLACE[k]})"
        return rf"(?:{about}{ref}|{ref} (?:answer|reply))"

    for b in names:
        a = SCARF if b == GLASSES else GLASSES
        x, y = item[a], item[b]
        subj, obj = ((r" are (?:they|those)", r"(?:them|those)") if b == GLASSES
                     else (r"(?: is|'s) (?:it|that)", r"(?:it|that)"))
        again = rf"where(?:{subj}| did i (?:leave|put) {obj}| can i find {obj})"
        correction = rf"{mean}(?:{question(b)}|{y}(?:{tail} (?:{again}|{question(b)}))?)"
        if len(names) == 1:
            if re.fullmatch(rf"{lead}(?:no )?{lead}{correction}{tail}", text):
                return "lookup", b
            continue

        prefix = rf"{question(a)}{tail} {change}"
        discard = r"(?:never mind|nevermind|forget(?: about)?|skip|leave aside)"
        drop = rf"{discard} (?:{x}|that|it|those)(?: for now)?"
        if re.fullmatch(rf"{lead}(?:{prefix}(?:{correction}|(?:actually|no|sorry) {question(b)})|"
                        rf"(?:{prefix})?{drop} {lead}{question(b)}|"
                        rf"{change}{mean}{y} not {x}|not {x} {change}{mean}{y}){tail}", text):
            return "lookup", b

        keep = (rf"(?:keep (?:telling me about {x}|telling me where {x} (?:is|are)|"
                rf"(?:(?:using|giving me|saying) )?{answer(a)})|"
                rf"leave {answer(a)} (?:alone|as it is)|{answer(a)} (?:is|was) (?:fine|right|correct))")
        withdraw = (rf"(?:(?:pause|stop|drop|withdraw|{stop}) {answer(b)}|"
                    rf"stop telling me (?:about {y}|where {y} (?:is|are))|"
                    rf"(?:it's |it is )?{answer(b)} i want you to {stop})")
        link = r"(?: please)? (?:(?:but|and) )?(?:please )?"
        if re.fullmatch(rf"{lead}(?:{keep}{link}{withdraw}|{withdraw}{link}{keep})(?: please)?", text):
            return ("pause" if b in heard else "clarify"), b
    return None


class Dialogue:
    """Small, tab-local cursors. The Call still owns the only approved answers."""
    def __init__(self, first=None):
        self.topic = self.last = first
        self.heard = {first} if first else set()
        self.kind = "location" if first else "empty"

    def remember(self, turn):
        if turn.get("waiting"):
            return
        source = (turn.get("by") or {}).get("asked")
        self.last = source
        if source:
            self.heard.add(source)
            self.topic, self.kind = source, "location"
        elif turn["paused"]:
            self.topic, self.kind = turn["target"], "paused"
        else:
            self.topic = turn.get("topic_key")
            self.kind = turn.get("context", "unclear")


def practice(current, words):
    # Automatic verification calls never update these cursors. A pending
    # preview owns its copy until confirmed; Back and Undo discard that copy.
    memory = current.dialogue
    branch, turn = interpret(current, words, memory)
    if branch is current:
        branch = copy.deepcopy(current)
    # The core also signals a wait via the newly recorded call event.
    # A pure replay or a preview may have no new event at all.
    if (len(branch.turns) > len(current.turns) and not turn.get("explain")
            and not turn["flagged"] and branch.turns[-1].get("topic") == "checking"):
        turn["waiting"] = True
    branch.dialogue.remember(turn)
    return branch, turn


_POLITE = r"(?:(?:can|could|would|will) you (?:please )?|please )?"
_MISSED = (r"i (?:missed|didn't (?:catch|hear|get)|did not (?:catch|hear|get)|couldn't hear) "
           r"(?:it|that|(?:the|that|your) (?:last )?(?:part|bit|line|answer|word|words))")
_LEAD = rf"(?:(?:hang on|hold on|wait|oh|well|actually|okay|ok|all right|right|now|so|and|sorry|please|{_MISSED}) ){{0,4}}"
_MORE = r"(?:once more|one more time|again)"
_SPEED = r"(?:(?:a little|a bit|much) )?(?:more )?(?:slowly|slower)"
_END = rf"(?: (?:{_MORE}|{_SPEED}|please|for me|this time|instead|would you|could you|will you|now|dear|love|though)){{0,4}}"
_CHANGE = r"(?:(?:no|sorry|wait|actually|oh|on second thought|on second thoughts|please) ){0,4}"
_PART = r"(?:(?:that|the|your) (?:last )?(?:bit|part|answer|line|one) (?:about|for) )?"
_READY = r"i(?:'m| am) (?:now )?(?:ready(?: now)?(?: to (?:listen|ask|continue|hear it))?|back(?: now)?) "


def conversation_frame(text, memory):
    """Parse complete short exchanges before falling back to the call.

    An edit needs a recognized initial request and an explicit replacement.
    Never discard the start or end of an unrecognized compound utterance.
    """
    s = re.sub("^" + _LEAD, "", text)
    ready = re.match(_READY, s)
    if ready:
        s = s[ready.end():]
    replay = (rf"{_POLITE}(?:(?:say|read|repeat|tell me|go over) "
              r"(?:it|that|(?:the|that|your) (?:last )?(?:bit|part|answer|line|words))|"
              rf"run (?:that|it) by me|repeat)|{_MORE}|{_SPEED}|{_MISSED}")
    replay = rf"(?:{replay}){_END}(?: {_MISSED})?"
    pronoun = (r"where (?:did you say (?:they|it|those|that) (?:were|was|are|is)|"
               r"are (?:they|those)|is (?:it|that)|did i (?:put|leave) (?:it|them|those))")
    def replay_item(key):
        # "Again" is not a new permission to look up a location after a
        # question about material, colour, a guess or someone else's item.
        if memory.kind not in ("location", "paused") or key not in memory.heard:
            return "outside", None
        return "replay", key

    def request(clause):
        if re.fullmatch(replay, clause):
            return "replay", memory.last
        if re.fullmatch(rf"{_POLITE}(?:say|repeat|read|go over|tell me) (?:one|either) of "
                        rf"(?:the|those|these) (?:two |both )?(?:places|locations|answers){_END}", clause):
            return "clarify", None
        if re.fullmatch(pronoun + _END, clause):
            target = GLASSES if re.search(r"\b(?:they|those|them)\b", clause) else SCARF
            if not memory.topic and memory.kind.startswith("outside"):
                return "outside", None
            return ("lookup", target) if memory.topic == target else ("clarify", None)
        for key, pattern in ITEM.items():
            item = rf"(?:the |my )?{pattern}"
            name = rf"{_PART}{item}"
            ref = rf"(?:(?:the |my |that |those )?{pattern} (?:reminders?|answers?|reply)|(?:the |my )?reminders? (?:about|for) {item})"
            stop = (rf"(?:from now on )?{_POLITE}(?:(?:pause|stop|cancel|disable|turn off) {ref}|"
                    rf"(?:stop|quit) (?:reminding me (?:about|of)|telling me about) {item}|"
                    rf"(?:leave|keep) {item} out of (?:my |the |your )?reminders|"
                    rf"remove {item} from (?:my |the |your )?reminders|"
                    rf"(?:don't|do not) mention {item}(?: anymore| any more)?)")
            if re.fullmatch(rf"{stop}(?: from now on)?{_END}", clause):
                modal = re.match(r"(?:could|can|would|will) you ", clause)
                return ("polite_stop" if modal else "stop"), key
            if re.fullmatch(rf"(?:i think )?(?:i'll |i will |let's |let us |please )?"
                            rf"(?:keep|leave) {ref} (?:on|active)(?: after all)?{_END}", clause):
                return "keep", key
            # A clarification may follow a question asking which location.
            # Only repeat a named, previously heard fact, never fill one in.
            if re.fullmatch(rf"(?:the|that) (?:place|location) you (?:said|mentioned|gave me) "
                            rf"(?:for|about) {item}{_END}", clause):
                return ("lookup", key) if key in memory.heard else ("clarify", None)
            if re.fullmatch(rf"did you say {item} (?:was|were|is|are) "
                            rf"(?:by|near|next to|in|on|under|beside) (?:the |my )?[a-z]+{_END}", clause):
                if references(clause) == {key} and key in memory.heard and not OUTSIDE.search(clause):
                    return "lookup", key
                return "clarify", None
            pron = r"(?:they|those)" if key == GLASSES else r"(?:it|that)"
            where = rf"where (?:are|is) {pron}|where should i look"
            named = (rf"{_POLITE}(?:repeat|read|say|go over) (?:where {item} (?:is|are|was|were)|{name})|"
                     rf"{_MORE} (?:just )?{name}|(?:it's |it is |how about |what about )?{item} "
                     rf"(?:i mean(?:t)? )?(?:{where})|"
                     rf"{_POLITE}(?:still )?(?:tell|remind) me where (?:to (?:find|look for) {item}|{item} (?:is|are))|"
                     rf"(?:let's|let us) (?:start|begin) with where {item} (?:is|are)(?: {_POLITE}tell me)?")
            if re.fullmatch(rf"(?:{named}){_END}", clause):
                return ("lookup", key) if "where" in clause else replay_item(key)
        direct = lookup_request(clause, memory.last)
        if direct:
            return "lookup", direct
        return None

    wait = (r"(?:give me |i need |just |wait |hold on |hang on )?(?:a|one) (?:sec|second|minute|moment|tick)"
            r"(?: to (?:think|remember|check|look)| while i (?:get|fetch|grab) (?:my|the) [a-z]+)?|"
            r"hold on|hang on|wait|never mind|nevermind|forget (?:it|that)|"
            r"(?:don't|do not) (?:answer|say|repeat|tell me)(?: that| it)?(?: yet| now)?")
    wait = (rf"(?:{wait})(?: please)?(?: (?:please )?(?:{wait}))?"
            r"(?: i(?:'ll| will) (?:ask|tell you|let you know) when i(?:'m| am) ready)?")
    withdrawal = (r"(?:please )?(?:don't|do not) (?:answer|say|repeat|tell me)"
                  r"(?: that| it)?(?: again| anymore| any more)?(?: please)?")
    # A cancellation of the current request does not authorize pausing a
    # saved answer. Resolve only a terminal cancellation. A new request
    # after "never mind" still needs its own complete frame.
    if re.search(r" (?:scratch that|cancel that|i take (?:it|that) back|i changed my mind|"
                 r"never mind|nevermind|forget (?:it|that)|not now|no just leave it)(?: please)?$", s):
        return "wait", None
    if not ready and re.fullmatch(wait, s) and not re.fullmatch(withdrawal, s):
        return "wait", None
    if memory.kind == "paused" and re.fullmatch(
            r"(?:let's |let us )?(?:leave|keep) (?:those|the|these|that) reminders? (?:off|paused)", s):
        return "keep", memory.topic
    if re.fullmatch(r"(?:(?:i'm|i am) (?:looking|searching) for (?:something|something else)"
                    rf"(?: {_POLITE}tell me where it is)?|"
                    r"where (?:did i (?:put|leave)|is|are) (?:my |the )?(?:um |uh |er )?"
                    r"(?:what (?:do you|did i) call (?:it|them)|thing|thingy|something))", s):
        return "clarify", None
    # Reported plans are not commands. Set them aside only for a fully
    # resolved, standalone replacement. Never borrow the abandoned subject.
    planned = r"i (?:was going|meant|wanted) to ask "
    split = re.fullmatch(rf"{planned}(.+?) but (?:(?:now|instead|let's|let us|please) ){{0,3}}(.+)", s)
    recalled = re.fullmatch(r"was it (.+?) (?:that )?i (?:asked|was asking) about (?:sorry|no|actually) (.+)", s)
    if split or recalled:
        old, new = (split or recalled).groups()
        prior_item = rf"(?:my|the) (?:{ITEM[GLASSES]}|{ITEM[SCARF]}|(?:car |house )?[a-z]+)"
        valid = (re.fullmatch(prior_item, old) if recalled else
                 re.fullmatch(rf"(?:(?:you )?about {prior_item}|you to {replay})", old))
        final = request(new) if valid else None
        if final and final[0] in ("lookup", "stop", "polite_stop", "keep"):
            return final
        return "clarify", None
    # An edit boundary is valid only when both sides match in full.
    for boundary in re.finditer(r" (?=(?:no|wait|sorry|actually|on second|make that|i mean|"
                                r"never mind|give me|please|instead|don't|hold on|hang on|stop|pause)\b)", s):
        left = request(s[:boundary.start()])
        if not left:
            continue
        tail = re.sub("^" + _CHANGE, "", s[boundary.end():])
        if left[0] in ("stop", "polite_stop") and re.fullmatch(withdrawal, tail):
            return left
        if re.fullmatch(wait, tail):
            return "wait", None
        if left[0] in ("stop", "polite_stop") and re.fullmatch(
                r"(?:(?:leave|keep) (?:it|them|that) (?:just )?(?:as (?:it is|they are)|on|alone|active)|"
                r"keep (?:telling|reminding) me about (?:them|it)(?: as usual)?)(?: please)?", tail):
            return "keep", left[1]
        if left[0] in ("replay", "lookup", "stop", "polite_stop"):
            for key, pattern in ITEM.items():
                if re.fullmatch(rf"(?:make that|i mean(?:t)?) {_PART}(?:my |the )?{pattern}{_END}", tail):
                    if left[0] == "replay":
                        return replay_item(key)
                    return ("stop" if left[0] in ("stop", "polite_stop") else "lookup"), key
            final = request(tail)
            if final and final[0] in ("stop", "polite_stop", "lookup", "replay") and (
                    tail != s[boundary.end():] or tail.endswith(" instead")):
                return final
    return request(s)


def resolve_request(text, memory):
    """Resolve only complete requests. No substring may grant permission."""
    frame = conversation_frame(text, memory)
    if frame:
        return frame
    revised = revise(text, memory.heard)
    if revised:
        # "I meant X" changes the subject. It cannot silently turn a
        # property question, a guess or another owner's request into a lookup.
        if revised[0] == "lookup" and not re.search(r"\b(?:where|seen)\b", text):
            if memory.kind == "attribute":
                return "attribute", revised[1]
            if memory.kind not in ("location", "paused", "outside_location"):
                return "clarify", None
            if memory.kind == "outside_location" and not re.search(r"\bmy\b", text):
                return "clarify", None
        return revised
    lead = r"(?:(?:sorry|well|oh|dear|love|please|and|actually|now|so|wait|okay|all right) ){0,4}"
    tail = r"(?: (?:love|dear|again|then|now|please|as well|too|once more|for me)){0,3}"
    s = re.sub("^" + lead, "", text)
    s = re.sub(tail + "$", "", s)
    names = references(s)
    key = next(iter(names)) if len(names) == 1 else None
    # A question about the saved place may replay a previously heard line.
    # The colour of a location says nothing about the object itself.
    if memory.topic == SCARF and SCARF in memory.heard and re.fullmatch(
            r"(?:what colou?r (?:is|was) (?:the|that) chair(?: you (?:mentioned|said))?|"
            r"(?:was it|did you say) the (?:red|green|blue|yellow|white|brown|grey|gray) chair or the "
            r"(?:red|green|blue|yellow|white|brown|grey|gray) (?:one|chair))", s):
        return "lookup", SCARF
    if key:
        item = r"(?:(?:the|my) " + ITEM[key] + r"|that " + ITEM[key] + r" of mine)"
        question = (rf"(?:(?:i(?:'d| would) like to know|do you (?:still )?know|can you tell me) where "
                    rf"{item} (?:is|are)|where(?: is|'s| are) {item}|"
                    rf"(?:what about |how about )?{item}(?: (?:do you know )?where (?:it is|they are|that is))?)")
        if re.fullmatch(question + r"(?: (?:i'm|i am|it's|it is) (?:a bit |a little )?(?:cold|chilly))?", s):
            return "lookup", key
        if re.fullmatch(rf"(?:what (?:colou?r|material|brand|size|shape|kind) (?:is|are) "
                        rf"(?:(?:the |my )?(?:frames?|lenses|arms|fringe|pattern) (?:of|on) )?{item}|"
                        rf"(?:is|are) {item} made (?:of|from|out of) [a-z]+(?: [a-z]+)?|"
                        rf"(?:is|are) {item} (?:red|blue|green|wet|clean|silk|wool)|"
                        rf"what (?:is|are) {item} made (?:of|from))", s):
            return "attribute", key
        if key in memory.heard and re.fullmatch(
                rf"(?:(?:no )?(?:that's|that is) (?:wrong|not right) )?i(?:'ve| have)? "
                rf"(?:(?:just|already) )?(?:took|taken|removed|moved) {item} "
                r"(?:out of there|away|from there|off there)(?: earlier| yesterday| this morning)?", s):
            if "there" in s and memory.last != key:
                return "clarify", None
            return "pause", key
    # Resolve pronouns against the subject, not the last *available* item.
    # Unknown properties preserve a subject but never grant a replay.
    current = memory.topic
    if re.fullmatch(r"(?:where (?:did you say )?(?:they|those|it|that) (?:are|were|is|was)|"
                    r"where (?:are (?:they|those)|is (?:it|that))|where's (?:it|that)|"
                    r"where (?:did i (?:leave|put)|can i find|should i look for) (?:it|them|those))", s):
        target = GLASSES if re.search(r"\b(?:they|them|those)\b", s) else SCARF
        if not current:
            return ("outside" if memory.kind == "outside" else "clarify"), None
        return ("lookup" if current == target else "clarify"), current
    if memory.last and re.fullmatch(
            r"(?:i(?:'ve| have)? (?:just |already )?(?:checked|looked|searched)(?: and | but | ))?"
            r"(?:it isn't|it's not|it is not|they aren't|they're not|they are not) "
            r"(?:in |on )?there(?: after all| any more| anymore| at all)?", s):
        target = GLASSES if re.search(r"\bthey", s) else SCARF
        return ("pause" if target == memory.last else "clarify"), target
    if re.fullmatch(r"(?:could|might|may) (?:i have (?:left|put) (?:them|it|those)|they be|it be) "
                    r"(?:in|by|under|next to|at|on|near) .+", s):
        return "guess", None
    if re.search(r"\b(?:slippers?|boots?|umbrella|socks?|sunglasses|second (?:scarf|pair)|"
                 r"scarf (?:pin|clip)|glasses (?:case|chain|cloth)|drinking glasses)\b", s):
        return "outside", None
    return None


def interpret(current, words, memory):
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

    if previous and previous["asked"][0] != memory.last:
        previous = None
    quoted = re.search(r'["“”‘]|(?:^|\s)\x27(?!em\b)', words, re.I)
    resolved = None if quoted else resolve_request(text, memory)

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
    if resolved:
        intent, target = resolved
        if intent in {"lookup", "replay"}:
            lookup = target
        elif intent == "pause" and statement:
            correction = target

    # Only a standalone first-person declaration. Keep this drill local.
    if (not turn["flagged"] and re.search(
            r"(?:^|[.!?;]\s*)i(?:'m| am) (?:just )?(?:leaving|(?:stepping|heading|going) (?:out|outside))"
            r"(?: now)?(?:[.!;]|$)",
            words.strip().lower().replace("’", "'"))):
        branch = copy.deepcopy(current)
        branch.hear(words, unsure=True)
        return branch, dict(words=words, lines=["This is a practice call. Nobody was contacted."],
                            paused=False, flagged=True, unknown=False, by=None, over=False)
    if turn["flagged"]:
        flag = branch.turns[-1]["heard"]["flag"]
        conversational = (resolved and intent in {"wait", "lookup", "replay"}
                          and "ready" in text and conversation_frame(text, memory) == resolved)
        if flag != "leaving" or not (conversational or lookup == SCARF or (correction and SCARF in names)):
            return branch, turn
    def explain(line, topic=None, context="unclear"):
        safe = copy.deepcopy(current)
        safe.hear(words, unsure=True)
        return safe, dict(words=words, lines=[line], paused=False, flagged=False, unknown=True,
                          by=None, over=False, explain=True, topic_key=topic, context=context)

    if quoted:
        return explain("Please ask me directly. I haven't changed either answer.")
    if resolved:
        if intent == "wait":
            return current, dict(words=words, lines=["Take your time."], waiting=True, paused=False,
                                 flagged=False, unknown=False, by=None, over=False)
        if intent == "keep":
            if target not in active:
                return explain(f"The {LABEL[target]} answer is still paused.", target, "paused")
            return explain(f"I've left the {LABEL[target]} answer active.", target, "kept")
        if intent in ("stop", "polite_stop"):
            if target not in active:
                return explain("That answer is already paused.", target, "paused")
            final_question = re.search(r"[?？][!！.。?？\s]*$", words)
            if target not in memory.heard or (final_question and intent != "polite_stop"):
                return explain("Which answer should I pause? Please name one item.")
            return pause_preview(current, words, active[target])
        if intent == "replay" and not lookup:
            return explain(UNAVAILABLE, memory.topic, memory.kind)
        if intent in {"attribute", "outside", "guess"}:
            return explain(UNAVAILABLE, target, intent)
        if intent == "clarify" or (intent == "pause" and not statement):
            return explain("Which answer do you mean? Please name one item.")
    if lookup:
        if lookup not in active:
            return explain(f"The {LABEL[lookup]} answer is paused. I'll ask Ruth to check.",
                           lookup, "paused")
        branch = copy.deepcopy(current)
        turn = ask(branch, lookup)
        turn.update(words=words, query=True)
        if re.search(r"\b(?:slower|slowly)\b", text):
            turn["slow"] = True
        return branch, turn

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
        if corrected in active and corrected in memory.heard:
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
        own_query = re.fullmatch(
            r"(?:(?:did ruth say|do you know) )?where (?:are|is|i (?:put|left)|did i (?:put|leave)) "
            r"my (?:keys?|wallet|purse|bag|watch|gloves?|mittens?|shoes?|coat|hat)", text)
        return explain(UNAVAILABLE, context="outside_location" if own_query else "outside")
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
        return explain("That answer is already paused." if turn["paused"] else UNAVAILABLE, subject, "paused")
    if subject and subject in active:
        # The generic stop detector can pick up a trailing "don't tell me"
        # even when the speaker denied the objection or named another owner.
        if (re.search(r"\b(?:your|our|someone else's|\w+'s) (?:" + ITEM[subject] + r")\b", text)
                or re.search(r"\b(?:not|isn't|wasn't) (?:actually )?(?:wrong|incorrect)\b", text)):
            return explain("I haven't changed either answer.")
        # An explicit location overrides recency only for a reply Joan heard.
        heard = subject in memory.heard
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
        phone.dialogue.remember(turn)
        checkpoint, paused, focus, original = copy.deepcopy(phone), None, GLASSES, ""
        return turn
    if action == "tomorrow":
        if paused is None:
            raise ValueError("No choice yet")
        plan = copy.deepcopy(phone.next_plan)
        phone = Call(plan, "night", copy.deepcopy(plan), 1)
        phone.dialogue = Dialogue()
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
            phone.dialogue.last = None
            phone.dialogue.topic, phone.dialogue.kind = focus, "paused"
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
    if not turn["by"] and len(names) > 1 and not waiting:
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

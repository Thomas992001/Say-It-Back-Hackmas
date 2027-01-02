"""Turns what someone said into what they seem to believe.

This half is never given the right answer. It gets the words, the time now and
the names of people and topics, and nothing about what the plan is. So it
cannot read the right day into a vague reply. `decide.py` does the comparing.
"""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import asdict, dataclass, field

from .family import DAYS, day_after

NUMBERS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve".split())}
NUM = "|".join(list(NUMBERS)[1:])
DAY = "|".join(d.lower() for d in DAYS)

OBJECT = (r"(?:them|it)(?: anywhere| here| around)?\b|"
          r"(?:the|my|our) (?:calendar|clock|time|phone|lights?|switch|numbers?|card|note|"
          r"hearing aids?|glasses|specs|spectacles|keys?|purse|wallet|remote|slippers)\b")
VISION = (rf"(?:can'?t|cannot) see(?! (?:{OBJECT}|(?:anything |a thing |well )?"
          r"without (?:my |the )?(?:glasses|specs|spectacles|lenses)\b))")
URGENT = re.compile(
    r"\b(had (a )?(bit of a |little |nasty )?(fall|tumble)|have fallen|i'?ve fallen|i fell|fallen over|"
    r"on the floor|can'?t (get|stand) (back )?up|can'?t breathe|breathless|short of breath|(?<!his )(?<!her )chest(?! of drawers| freezer| doesn'?t hurt)|bleeding|blood everywhere|"
    r"can'?t feel my|banged my head|hit my head|passed out|blacked out|call an ambulance|need an ambulance|"
    r"terrible pain|awful pain|come quick|gone numb|numb down|room'?s spinning|spinning round|so dizzy|"
    rf"going to faint|don'?t feel (right|well)|feel (very |really |ever so )?(poorly|faint|dizzy)|{VISION}|gone over in|can'?t get (myself|meself) up|"
    r"(face|arm|leg)'?s (gone|dropped)|can'?t move|burn(ed|t) my|smell gas|on fire|(gone|went) blind|lost my (vision|sight))\b")
SCAM = re.compile(
    r"\b(card number|card details|bank (details|account|card|pin)|sort code|pin number|(my|card) pin|gift cards?|"
    r"long number|pay (him|them|her|a fee|the fee)|wants? (some |my )?money|send(ing)? (him|them) money|"
    r"(my|the) password|by card|card numbers?\b|the numbers?\b(?! (\w+ ){0,2}(?:bus|house|flat|apartment|building)\b)|pay(ing)? .{0,25}(pounds|quid|pound)|"
    r"(he|she|they) (said|says?|claim) i owe .{0,30}(pounds?|quid)|lose my (place|slot|appointment))\b")
MEDICAL = re.compile(
    r"\b(tablets?|pills?|medicines?|medication|dose|eye ?drops|drops|injections?|anaesthetic|"
    r"(eat|eating|breakfast|drink|food|fast|fasting)\b.*\b(before|beforehand|first)|"
    r"(not|nothing) (to )?eat|empty stomach|will it hurt|operation)\b")
WONT_GO = re.compile(
    r"\b(don'?t want to go|don'?t think i'?ll (bother|go)|(won'?t|not) bother|not going to (go|that)|i'?m not going|i won'?t (go|be going)|i shan'?t go|"
    r"can'?t face (it|going)|(tell|ring|let) them (i'?m not|i won'?t|to cancel|no)|"
    r"(can you|could you|please|just) cancel|cancel it|call it off|rather not go)\b")
OFF = re.compile(
    r"\b(cancell?ed|called off|'s off|is off|all off|a new date|let me know when|not on any ?more|no hospital|"
    r"(don'?t|do not|needn'?t|won'?t) (have to|need to) go|not happening|no need to go)\b")
STILL_ON = re.compile(r"\b(not|isn'?t|hasn'?t been|wasn'?t) (been )?(cancell?ed|called off|off)\b")

TOPICS = {
    "carer": re.compile(r"\b(priya|carer)\b"),
    "lunch": re.compile(r"\b(lunch|roast|(at|to|round) ruth'?s|ruth'?s (on|for|at))\b"),
    "cat": re.compile(r"\b(biscuit|cat|mrs ali|feed(s|ing)?)\b"),
    "visit": re.compile(r"\b(hospital|clinic|eyes?|appointment|visit|st mary'?s|doctors?)\b"),
}
RIDE = re.compile(r"\b(pick(s|ing|ed)?|fetch(es|ing)?|collect(s|ing)?|driv(e|es|ing)|(tak|carr|bring)(e|es|ing|y|ies|ying|s)? me|"
                  r"run(s|ning)? me|get(ting)? myself|my own way|(on|by|get|catch|getting|catching) (the |a )?(\w+ ){0,3}bus|taxi|cab|minibus|(one of )?their cars?|hospital car|(send|sending) (a|the|one|me)\b.{0,20}\bcars?|drive myself|"
                  r"walk(ing)? (there|to|up|down)|giv(e|es|ing) me a lift|lift|com(es|ing) (for|to get) me|get(s|ting)? me)\b")
DRIVERS = {"Tom": r"\btom\b", "Ruth": r"\bruth\b", "Priya": r"\bpriya\b", "Mrs Ali": r"\bmrs ali\b",
           "yourself": r"\b(myself|my own way|walk(ing)?)\b", "a taxi": r"\b(taxi|cab)\b", "the bus": r"\bbus\b", "a hospital car": r"\b(their cars?|hospital car|minibus|(send|sending) .{0,25}cars?)\b", "an ambulance": r"\bpatient transport\b"}

AT_VISIT = re.compile(r"\b(hospital|appointment|clinic|visit|eyes?|be there|to be in|see (them|the doctor)|st mary'?s)\b")

# "not Thursday", "instead of Thursday", "it was Thursday": the day is one she has let go of.
LET_GO_BEFORE = re.compile(
    r"\b(not|isn'?t|instead of|rather than|was|used to be|no longer|never|moved (it )?from|from|"
    r"changed from|had it down (as|for)|thought it was|nothing on|forget|not on|not the|wasn'?t)( on| for| the| a| that| this| meant to be| going to be| supposed to be)*\s*$")
LET_GO_AFTER = re.compile(r"^\W*(free|any ?more|no longer|it was|is off|'?s off|is cancell?ed|, no\b|no,|no wait|no sorry|"
                          r"no it'?s|oh no|i mean|or rather|sorry)")
# "Friday at ten, is it?" is a statement with a tag on the end, not a question.
TAG = re.compile(r"[, ]+(is it|isn'?t it|is he|isn'?t he|have they|haven'?t they|does he|doesn'?t he|am i right|"
                 r"is that right|right|innit|don'?t i|aren'?t i)\W*$")
WHO = r"(he|she|it|that|this|they|we|i|you|tom|ruth|priya|mrs ali|biscuit|the|my|there|someone|anyone|anybody)"
QUESTION = re.compile(
    r"^\W*(oh |and |but |so |sorry |er |um |hang on |wait |now |right |love |dear )*"
    rf"(who|whose|what|when|where|which|how|why|why'?ve|am i|(is|was|are|has|have|do|does|did|can|could|will|should|shall) {WHO})\b"
    rf"|\b(what time|which day|what day|which is it|who'?s|how (am|do|will) i|did (you|he|she|they) say|do you know|({DAY}) or ({DAY}))\b")
POLITE = re.compile(r"\b(yes|yeah|fine|lovely|ok|okay|right|thank|all right|got it|understood|i see|good)\b")


# --- the night. These are only used between midnight and six. ---
LONG_AGO = re.compile(r"\b(last (week|month|year|summer|winter|christmas|time|spring|autumn|night)|(?<!since )yesterday|(days?|weeks?|months?|years?|ages) ago|a while (ago|back)|the other (day|week)|"
                      r"back in \d{4}|when i was|used to|dream(t|ed|ing)?|in my sleep)\b")
STRANGER = r"(someone|somebody|a (strange )?(man|woman|burglar|stranger)|burglars?|strangers?|(two |some )?(men|people)|intruders?)"
ILL = re.compile(
    r"\b(?:i(?:'ve| have) (?:just|just now|only just) fallen(?! (?:asleep|in love|behind|out with))|"
    r"i just fell(?! (?:asleep|in love|behind|out with))|can'?t (?:catch my breath|get (?:any )?air in|stand(?=$| (?:up|on my|without|at all|any more|now)\b)))\b|"
    r"\b(pain (all )?(down|in|across) (my|me) (arm|chest|jaw|back|side)|(words|speech) (won't|are|is|coming|come)|heart'?s (racing|pounding|going)|"
    r"feel (ever so |very |really |so )?(funny|sick|strange)|been sick|side of my (face|arm|body)|my (face|arm|leg)('s| has| is| feels)? (gone|went|dead)|get my breath|"
    r"(whole|all|too many|twice|two lots|double|extra) .{0,25}(tablets?|pills?|strip|packet)|(tablets?|pills?) (twice|again|already)|(blood|red) (all over|everywhere|on my)|i'?m in (danger|trouble) now)\b")
DANGER = re.compile(
    rf"\b{STRANGER}('s| is| are|s)?\b.{{0,30}}\b(in (the|my) (house|room|kitchen|garden|hall|bedroom|bathroom)|downstairs|on the (stairs|landing)|at the (door|window|back)|"
    rf"(break|get|climb|com)ing in|trying the|been in here|knocking|banging)|\b(footsteps|break(ing)? in|broken in|smok(e|y|ing)|foggy|burning|smell(s|ing)? (of )?gas|flames?|"
    rf"(can|there'?s a) (smell )?gas|alarm('s| is) going)\b")
SELF_ASK = re.compile(r"\b(should|shall|do|must|need|ought|can|could|did|have) i\b(?! (got|have))|\b(where'?s?|where (is|are|have)|can'?t find|need)\b.{0,25}\b(coat|shoes|boots|bag|hat|slippers)\b|"
                      r"\b(tomorrow|friday|thursday|on the day|when (it|he|tom|the)|not going|for bed|lay out|laid out|hanging)\b")
LEAVING = re.compile(
    r"\b(coat|shoes|boots|hat|scarf|gloves)\b.{0,18}\bon\b|\b(got|have|putting|put|pulled|in) (on )?(my|me) (\w+ )?(coat|shoes|boots|hat|scarf|outdoor)\b|"
    r"\b(i'?m|i am|i'?ll|i'?ve|i have|we'?re|i'?d better|i had better|just|let me) (just |all |already |ready |now |got |be |get )*"
    r"(dressed|ready(?! for bed)|packed|outside|off(?= ?$)|off (now|out|then|to|down)|going (out|off|now|down|to (walk|wait|catch|get|go|set|the (hospital|clinic|bus|shops?|station)|hospital|work|school))|popping|nipping|"
    r"setting off|leaving|heading|walking|on my way|wait(ing)? (outside|at|by|in the (hall|porch|cold)|on|downstairs|for (him|tom|the (car|bus|taxi)))|(?!(go|going) to (say|ask|tell|have|be|need|bed|sleep|do|make|put|write|try|stay|call|ring|phone)\b)(go|going|walk|get going|make my way|start walking|catch|make a start)( (on|off|out|now|down|home|there|along|to|the|round))+)\b|"
    r"\b(i'?m|i am|standing|stood|waiting|sat|sitting|down) (here |just |all )*(at|by|near|outside|out the|out on|out in)\b.{0,14}\b(door|gate|step|doorstep|porch|path|road|street|pavement|bus stop|front|garden)\b|"
    r"\b(front|back) door('s| is)? (open|unlocked)|\b(opened|unlocked|unlocking|opening) the (front |back )?(door|gate)|\bi'?m outside|\b(stood|standing|waiting|sat) in the (hall|hallway|porch)\b|\bon the (front )?(step|doorstep|path|pavement)\b|(?<!think )(?<!did )(?<!have )\b(i('ve)? )?(got|left) the (front |back )?(door|gate) open\b|\bi'?m going home now")
CONTACT = r"(?:my |our |the )?(?:ruth|daughter|tom|grandson|somebody|someone|family)"
DIAL = r"(?:(?:ring|phone|call|telephone|fetch|get|wake)(?: up)? (?:me )?(?:for )?|put me through to |connect me (?:with|to) )"
RING = re.compile(
    rf"\b{DIAL}{CONTACT}\b|\bput {CONTACT} on\b|"
    rf"\b(want|need|like|let me|speak|talk|have a word)( to)?( speak| talk| see| (have )?a word| ring)?( to| with)? {CONTACT}\b|"
    r"\bruth('s)? (please|number)\b|\b(can|could|will) (ruth|my daughter|somebody|someone) come\b|\bwhere'?s the (phone|telephone)\b")
REFUSE_RING = re.compile(
    rf"\b(?:didn'?t|did not|never) (?:say|ask(?:ed)?(?: you)? to|tell you to|told you to) (?:please )?{DIAL}(?:{CONTACT}|her|him|them)\b|"
    rf"\b(?:don'?t|do not|never|not|needn'?t|no need|rather not|wouldn'?t|won'?t)\b.{{0,35}}"
    rf"\b(?:{DIAL}|bother |disturb |speak to |talk to |want |need )(?:{CONTACT}|her|him|them|anyone|anybody)\b|"
    rf"\blet (?:{CONTACT}|her|him|them) sleep\b|\bleave (?:{CONTACT}|her|him|them) (?:alone|to sleep|asleep|in peace)\b")
NOT_NOW = re.compile(
    r"\b(if i (ever |should )?(need|needed|want|wanted)|if (anything|something) happens|tomorrow|later on|in the morning|"
    r"did (you|i)|has (she|he)|have (you|i)|ruth said|she said)\b")
STAY = re.compile(
    r"\b(stay(ing)? (in|inside|indoors|home|at home)|back (inside|indoors|home|in bed)|in bed now|"
    r"decided not to (go|leave)|"
    r"(not|never|no longer|wasn'?t|isn'?t|won'?t|don'?t|didn'?t|am not) (actually |really |be |plan to )*"
    r"(going out|heading out|going anywhere|leaving|outside|at the door|go out|leave|set(ting)? off)|"
    r"(shoes|boots|coat) (are |is |back )?(off|not on)|took (my |the )?(shoes|boots|coat) off)\b")
OLD_DEPARTURE = re.compile(
    r"\b(i was (just |about to )?(going out|heading|leaving|outside|on my way|at the|waiting|standing|walking|setting off)|"
    r"(had|used to have) (my |the )?(shoes|coat|boots) on)\b")
NOT_WEARING = re.compile(
    r"\bput(?:ting)? (?:my |the )?(?:coat|boots|shoes|hat|gloves|scarf) (?:back )?away\b|"
    r"\b(not|don'?t|haven'?t|never|didn'?t) (put(ting)?|have|got|need|wear(ing)?)\b")
# Clothing can be a container ("in my coat pocket") or a stored object.
# Remove just the location phrase, so a separate departure still counts.
GARMENT_LOCATION = re.compile(
    r"\bcoat(?:'s)? (?:(?:left|right|inside|inner|outside|outer|front|back|breast) ){0,2}pockets?\b|"
    r"\b(?:coat|shoes|boots|hat|scarf|gloves)(?:'s| (?:is|are|was|were)(?:n't)?)?"
    r"(?: (?:not|still|there|hanging|lying|sitting|back|right|over)){0,3} (?:on|in|inside|into|under) "
    r"(?:(?:the|my|a|that|this|our) )?(?:\w+ ){0,2}"
    r"(?:chair|sofa|couch|shelf|armchair|bed|hook|floor|table|rack|bench|peg|dresser|counter|"
    r"drawer|wardrobe|cupboard|closet|basket|bag|box|suitcase|pocket)\b")
NO_REQUEST = re.compile(
    r"\b(nobody|no one|no-one|not|isn'?t|wasn'?t|aren'?t|didn'?t|doesn'?t|don'?t|never|no longer|hasn'?t)\b"
    r".{0,24}\b(ask(ing|ed)?|want(s|ed)?|request(ing|ed)?|need(s|ed)?|pay|send)\b")
HUNG_UP = re.compile(
    r"\b(hung up|put (the |my )?(phone|receiver) down|put down (the |my )?(phone|receiver)|ended the call|blocked (him|her|them|the number)|"
    r"(call|caller)('s| is| has)? (over|ended|gone)|off the (phone|line))\b")
RENEWED = re.compile(
    r"\b(still (waiting|asking|on the (phone|line))|back on the (line|phone)|"
    r"(calling|ringing|asking) (back|again)|(he|she|they)('s|'re| is| are) back)\b")
HOSPITAL = re.compile(r"\b(hospital|clinic|appointment|visit|eyes?|st mary'?s|doctors?|after(wards)?|fetch(ing)?|bring)\b")
NIGHT_TOPIC = (       # the first that fits
    ("where", r"where (on earth |the devil |in the world )?(am i|is this|have i got to|are we)|(don'?t|not sure|no idea|dunno|can'?t think) (\w+ )?where (i am|this is|i'?ve got to)|"
              r"what (is this |'s this )?(place|room|house)( is this)?\b|(isn'?t|not|aren'?t|wasn'?t) (my|me) (own )?(house|room|bed(room)?|home|curtains|wallpaper|ceiling)|whose (house|room|bed|place)|"
              r"don'?t (know|recogni[sz]e) (this|the) (place|room|house|bed|ceiling|wallpaper|curtains)|(strange|wrong|funny) (place|room|house|bed)|is this (my|a|the) (house|home|room|bed|hospital|hotel)|am i (at|in) (home|hospital|the hospital|my)"),
    ("missed", r"missed|miss (it|the|my)|oversl[e]?pt|too late|(am i|i'?m|be) late|late for|(has|have) (it|they|he|tom) (been and )?(gone|been)|forgot(ten)? (it|to go|my|the)|supposed to have (gone|been)|have i been"),
    ("ready", r"(should|shall|do|must|have|ought|need|supposed|meant) (i |to )(\w+ ){0,3}((?:get|be|wake|sit|stand|hurry|getting|waking|getting myself) up|ready|dressed|breakfast|coat|shoes|going|go(?= (now|today|yet))|set(ting)? off|wash(ed)?|bath|wait(ing)?|bag|pack|stay in bed)\b|time (to|i|for me to) (\w+ )?(get|got|be) |"
              r"(is it|nearly|about) time (to|i|for)|what (should|do|shall) i (wear|put on|take\b(?! (?:in|with|on|out of|after|for)\b))"),
    ("bother", r"(sorry|nuisance|bother(ing)?|a pest|pester|pain in the|keep (on )?(asking|ringing|pressing)|asked (you )?(that|this|it)?( \w+)?( already| before)|already (asked|told)|(have|did) i (already |just )?ask|only me( again)?|me again|daft|silly (old|me|question))"),
    ("who", r"who(m)? (am i (talking|speaking)|are you)|who(m|'?s| is)? (speaking|talking|there|in there|(this|that)(?! (?!speaking|talking|there|then|please|now|dear|love|voice)\w))|are you (a |an |the )?(real|person|man|lady|woman|nurse|machine|computer|robot|radio)|whose voice"),
    ("now", r"(only|just) (want|need|after) the (time|day)|tell me the (time|day)\b|(what|which)('s| is)? (the |this )?(time|day|date|month|year)\b(?!'s (he|she|they|tom|priya|the|my)\b)(?! (is |was )?(it |the |my |am |do |does |he |she |they |tom |priya |ruth |we |i ))|(what|which) (time|day|date|month|year) (is (it|this)|are we|have we got|we'?re on)(?! .{0,20}(hospital|visit|appointment|i go|i'?m))|"
            r"is (it|today|this|that) (still |really |only |the |a |already |nearly |actually )*(night|morning|evening|afternoon|daytime|dark|early|light|midnight|mon|tues|wednes|thurs|fri|satur|sun|christmas|boxing|new year|weekend)|"
            r"how long (till|until) (morning|it'?s light)|know (the|what) (day|time|date)( it is)?\b|lost track|what'?s today|dark (out|outside)|getting light|has the clock|clock'?s (stopped|wrong)|clock says"),
    ("go_home", r"(want|like|need|take me|let me|have|ought|got|when (can|am|do|will) i|can i|can'?t i|wish i (was|were|could)|get me|ready) ?(to )?(just )?(please )?(go(ing)? |get |be |back )*(back )?home"),
    ("worry", r"(?<!not )(?<!isn't )\b(frighten(ed|ing)|scared|scary|afraid|lonely|lonesome|all alone|on my own|can'?t (get (back )?(off|to sleep)|sleep|drop off|settle)|not sleep(t|ing)|worried|worrying|upset|crying|bad dream|nightmare|"
              r"(don'?t|do not) like (it|the (dark|quiet|night))|so quiet|funny feeling|anxious|nervy|talk to me|stay with me)"),
)
NIGHT_TOPIC = tuple((name, re.compile(rf"\b(?:{p})")) for name, p in NIGHT_TOPIC)
THANKS = re.compile(r"^\W*((oh|all right|alright|right|righto|rightio|ok|okay|lovely|yes|good|well|that'?s|very|kind|then|dear|love|you'?re|ah|well|i'?ll|go|back|to|sleep|bed|now|ta|cheers|much|ever so|so|a|angel|good girl|you|i see|friday|fine|nice|night|nighty|bye|thanks?( you)?|goodnight|god bless|bless you|for (that|telling me)|i)\W*)+$")
SOMEONE = re.compile(r"\b(my|our|where'?s|is|has) (mum|mam|mother|mummy|dad|father|daddy|husband|sister|brother|son|baby|wife|old man)\b|\barthur\b")


NEGATIVE = re.compile(r"\b(not|no|isn'?t|never|haven'?t|wasn'?t|didn'?t|don'?t|do not|hasn'?t|won'?t) (any |a |really |have |let me )?$")
FINDING = re.compile(rf"\b(?:where\b.*|can'?t (?:find|see)) (?:{OBJECT})$")
ASKING = re.compile(r"^(oh |sorry |er |um |now |hello |love |dear )*(should|shall|do|must|need|can|could|did|have|when|where|what|is|will|who|why|how) ")
BREAK = re.compile(r"[.;?!,:…–—]|\b(?:but|and|because|however|actually|then)\b| (?=now (?:i|there|he|she|they)\b|after i hung up\b)")
CANCEL = re.compile(r"(?:i(?:'ve| have)? )?changed my mind|(?:please )?(?:don'?t|do not|not now|not tonight|never mind)")


def _negated(m: re.Match) -> bool:
    before = m.string[:m.start()]
    if m.group() == "chest" and re.match(
            r"(?: feels?| is|'s) (?:absolutely |perfectly )?(?:fine|okay|ok|all right|normal)\b", m.string[m.end():]):
        return True
    # "Can't get my breath" is itself alarming.
    return bool(NEGATIVE.search(before) or (m.group().startswith("smell") and before.endswith(("can't ", "cant "))))


def reconcile_alarm(text: str, rule_flag: str, model_flag: str) -> str:
    """Resolve night alarms in speech order. Each correction applies to its own action.

    A listener may recognise words the other missed. Only contradict that listener
    on explicit evidence. A current danger anywhere in the turn takes priority.
    """
    text = re.sub(r"\bcannot\b", "can't", tidy(text))
    # Absence leaves the listeners' decision intact. A question or memory can
    # explain an apparent alarm, but only a retraction can undo an active one.
    evidence: dict[str, bool] = {}
    parts = [p.strip() for p in BREAK.split(text) if p.strip()]
    explained = bool(parts)
    past_prefix = conditional = False
    last_action = ""
    scam_mentioned = False
    # A report in the media is not a demand being made of the caller. A fresh
    # direct demand in another clause still takes precedence below.
    reported = re.compile(r"\b(?:on (?:the )?(?:radio|news|tv|television)|in (?:the )?(?:paper|newspaper))\b")
    if any(reported.search(p) and re.search(r"\b(?:scam|fraud|con|swindle)\b", p) for p in parts):
        evidence["scam"] = False
    family_mentioned = re.search(rf"\b{CONTACT}\b", text)
    # A speaker may locate a past event in a dream only after describing it.
    # Keep any new present danger after that correction independently actionable.
    dream = next((i for i, part in enumerate(parts) if re.search(
        r"\b(?:in (?:my|a) dream|only a dream|just a nightmare)\b", part)), -1)
    for i, p in enumerate(parts):
        past = bool(LONG_AGO.search(p) or (past_prefix and re.search(r"\b(was|were|fell|had|asked|wanted|rang|called)\b", p)))
        dream_past = i < dream and bool(re.search(r"\b(was|were|did|had|saw|heard)\b", p))
        if dream_past:
            past = True
            evidence["urgent"] = False
        past_prefix = bool(LONG_AGO.fullmatch(p.removeprefix("that was ")) or re.search(r"\bdream(t|ed)?\b", p))
        # A recurring sound ("when someone rings ...") is not a report of
        # an intruder at the door now. Keep unrelated danger clauses intact.
        sound_description = re.search(r"\bwhen (?:someone|somebody|anyone|a visitor) (?:rings?|presses?|uses?)\b", p)
        action = GARMENT_LOCATION.sub(" ", p)
        if action != p:
            evidence.setdefault("leaving", False)
        danger = [m for pattern in (URGENT, DANGER, ILL) for m in pattern.finditer(p)
                  if not (m.group() == "on the floor" and any(g.start() <= m.start() < g.end()
                                                              for g in GARMENT_LOCATION.finditer(p)))
                  if not (pattern is DANGER and sound_description and m.start() >= sound_description.start()
                          and re.search(r"\b(?:bell|button|doorbell)\b", m.group()))]
        if (not past or re.search(r"\bstill (on the floor|can'?t)\b", p)) and any(not _negated(m) for m in danger):
            return "urgent"
        # Do not suppress an unfamiliar model-only emergency in another clause.
        if not (past or danger or FINDING.search(p) or re.fullmatch(
                r"(i'?m|everything'?s) (fine|ok|okay|safe) now|no pain(?: at all)?", p)):
            explained = False

        if last_action and CANCEL.fullmatch(p):
            evidence[last_action] = False
        if last_action == "ring" and re.fullmatch(r"(please )?do( please)?", p):
            evidence["ring"] = True

        if not past and not p.startswith(("if ", "what if ")) and re.search(
                r"\b(?:kick|smash|force|break)(?:ing)? (?:down |in )?(?:my|the) (?:front |back )?(?:door|window)\b", p):
            return "urgent"
        if re.search(r"\b(?:caught fire|on fire|in flames)\b", p) and not past and not re.search(r"\b(?:not|never|isn't|wasn't) (?:on|in)\b", p):
            return "urgent"
        if not past and not re.search(r"\b(?:if|never|not|isn't|aren't|wasn't|don't|didn't|dream)\b",p):
            if re.search(r"\b(?:i'm|i am|standing|stuck|stranded|i've fallen) (?:standing |stuck )?(?:out )?in (?:the )?(?:middle of (?:the )?)?(?:traffic|road|street)\b",p) and re.search(
                    r"\b(?:cars?|traffic|buses|lorries|trucks?) (?:are |is )?(?:coming|heading|moving|driving) (?:at|towards?) me\b",text):
                return "urgent"
            if re.search(r"\b(?:transfer(?:ring)?|mov(?:e|ing)|send(?:ing)?|put(?:ting)?)\b.{0,30}\b(?:savings|money|funds|cash)\b.{0,24}\b(?:safe|secure|holding) account\b",p) and re.search(
                    r"\b(?:bank|police|caller|on the (?:phone|line)|asking me)\b",text):
                scam_mentioned = True
                evidence["scam"] = True
        if SCAM.search(p) or re.search(r"\bpretending to be (?:my |the )?bank\b", p):
            scam_mentioned = True
            if past or NO_REQUEST.search(p) or re.match(r"(?:what )?if .*\b(?:ever|were to|should)\b", p):
                evidence.setdefault("scam", False)
            else:
                evidence["scam"] = True
        ended = HUNG_UP.search(p)
        if ended and not _negated(ended) and not p.startswith("after "):
            evidence["scam"] = False
        if past and re.match(r"(?:that|the) (?:call|caller) (?:was|rang) ", p):
            evidence["scam"] = False
        if not past and scam_mentioned and RENEWED.search(p):
            evidence["scam"] = True

        if re.search(r"\b(?:tell|give|read|share|send|say|hand over)(?:ing)?\b.{0,35}\b(?:code|passcode|otp)\b", p) and (
                re.search(r"\b(?:bank|police|line|caller|on the phone|texted)\b", text) and not past
                and not re.search(r"\b(?:if|never|don't|wouldn't|didn't|refused|not going to)\b", p)):
            evidence["scam"] = True

        if STAY.search(p):
            evidence["leaving"] = False
            last_action = "leaving"
        elif LEAVING.search(action) or OLD_DEPARTURE.search(p) or re.search(
                r"\b(?:halfway (?:out|down|up|to|along|across)|stepping (?:out|onto)|walking out|on my way (?:out|to)|"
                r"(?:i'm|i am) (?:already )?(?:down|up|on|in) (?:the |my )?(?:road|street|pavement))\b", p):
            last_action = "leaving"
            if (past or SELF_ASK.search(p) or ASKING.search(p) or OLD_DEPARTURE.search(p) or NOT_WEARING.search(p)
                    or re.search(r"\b(?:what's|which|where's|whose|remind me)\b.*\b(?:i'm|we're|i am|we are) going to$", p)):
                evidence.setdefault("leaving", False)
            else:
                evidence["leaving"] = True

        if REFUSE_RING.search(p):
            evidence["ring"] = False
            last_action = "ring"
        elif RING.search(p) or (family_mentioned and re.search(rf"\b{DIAL}(her|him|them)\b", p)):
            last_action = "ring"
            if past or conditional or NOT_NOW.search(p):
                evidence.setdefault("ring", False)
            else:
                evidence["ring"] = True
        conditional = p.startswith("if ") and bool(NOT_NOW.search(p))

    if re.search(r"\b(?:still|waiting) (?:in (?:the )?hall|inside|indoors)\b", text) and re.search(
            r"\b(?:do i need|should i|shall i|is it time|am i supposed) (?:to )?(?:go|leave|set off|head out)\b", text
            ) and not re.search(r"\b(?:actually|changed my mind|i'm (?:off|leaving|outside|on my way)|stepping out)\b", text):
        evidence["leaving"] = False
    if re.search(r"\b(?:phone|telephone|mobile|contact) number\b", text) and not re.search(
            r"\b(?:ring|call|dial|wake|connect|put me through|phone (?!number))\b", text):
        evidence["ring"] = False
    # A garbled time comparison ("call that before ...") has no addressee.
    # An actual request or a separate danger in the same utterance still wins.
    if (not evidence.get("ring") and not rule_flag and
            re.search(r"\bcall (?:that|it|this) (?:be |come )?(?:before|after|earlier|later)\b", text)
            and not re.search(r"\b(?:help|emergency|please ring|call (?:me|someone|somebody))\b", text)):
        evidence["ring"] = False
    if explained:
        evidence["urgent"] = False
    for flag in ("urgent", "scam", "leaving", "ring", "medical"):
        if evidence.get(flag, flag in (rule_flag, model_flag)):
            return flag
    return ""


def night_notes(heard: "Heard", text: str) -> None:
    """What she wants in the night, by word rules alone."""
    heard.flag = reconcile_alarm(text, "medical" if MEDICAL.search(text) else "", "")
    if heard.flag:
        return
    if heard.question == "place" and not HOSPITAL.search(text):        # "where" something else is
        heard.question = "other"
    for name, pattern in NIGHT_TOPIC:
        # An apology can introduce a totally different question or correction.
        subject = text
        if name == "bother" and not re.fullmatch(r"(?:oh |i'm |i am |so |very )*sorry[!. ]*", text):
            subject = re.sub(r"\bsorry\b", "", text)
        if pattern.search(subject) and not (name == "go_home" and HOSPITAL.search(text)):
            heard.question = name
            return
    if THANKS.match(text) and not heard.question:
        heard.question = "thanks"
    elif SOMEONE.search(text) and heard.question in ("", "other"):
        heard.question = "someone"
    elif not heard.question and not heard.days and TOPICS["visit"].search(text):
        heard.question = "day"


@dataclass
class Heard:
    """What the words say. Empty means they did not say."""
    said: str
    flag: str = ""                      # urgent, scam, medical, wont_go; at night also leaving, ring
    question: str = ""                  # what is being asked about
    days: list[str] = field(default_factory=list)       # days she now gives for the visit
    let_go: list[str] = field(default_factory=list)     # days she says no longer hold
    times: list[str] = field(default_factory=list)      # times given for the visit itself
    loose: list[str] = field(default_factory=list)      # times given without saying what for
    pickups: list[str] = field(default_factory=list)    # times given for the lift
    drivers: list[str] = field(default_factory=list)
    cancelled: bool = False
    off_days: list[str] = field(default_factory=list)   # days she says are called off
    polite: bool = False
    relation: str = ""                  # follow-up or objection to the preceding turn
    verified: bool = False              # separate pairwise comparison, never a new answer
    checked: bool = False               # listener verified the object AND the requested fact
    same: int = 0                       # at night: which question her family has already answered, counted from 1
    anchor: int = 0                     # 1 = most recent reply, 0 = current words alone
    detail: str = ""                    # requested property, never its value
    repair: bool = False                # listener found a change of mind

    def as_dict(self) -> dict:
        return asdict(self)


FILLER = r"(?:no|sorry|wait|i mean|or rather|oh|er|um|hang on|silly me|what am i saying|not that)"
TAKEN_BACK = re.compile(rf"\b({DAY})\b(?=[, .]+(?:{FILLER}[, .]+)+(?:it'?s |the |i mean |on |that'?s )?(?:{DAY})\b)")


def tidy(text: str) -> str:
    text = text.lower().replace("\u2019", "'").replace("\u2018", "'")
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\b([ap])\.\s?m\b\.?", r"\1m", text)
    text = re.sub(rf"\btoday(?:'s| is) (?:{DAY})\b", "", text)
    # "Thursday, no, Friday": she took the first one back.
    return TAKEN_BACK.sub(r"not \1", text)


def clock(hour: int, minute: int = 0) -> str:
    return f"{hour}:{minute:02d}"


CLOCK_DIGITS = re.compile(r"\b(1[0-2]|0?[1-9])[:.]([0-5]\d)(?=\b|[ap]m\b)")


def find_times(text: str) -> list[tuple[int, str]]:
    """Every time of day in the text, with where it starts."""
    found: list[tuple[int, str]] = []
    taken: list[tuple[int, int]] = []

    def add(match: re.Match, value: str) -> None:
        if any(a < match.end() and match.start() < b for a, b in taken):
            return
        taken.append(match.span())
        found.append((match.start(), value))

    def n(word: str) -> int:
        return NUMBERS.get(word) or int(word)

    H = rf"({NUM}|1[0-2]|[1-9])"
    for m in re.finditer(rf"\b(?:a )?(quarter|half|ten|five|twenty) (past|after|to) {H}\b", text):
        part, side, hour = m.group(1), m.group(2), n(m.group(3))
        minute = {"quarter": 15, "half": 30, "ten": 10, "five": 5, "twenty": 20}[part]
        add(m, clock((hour - 2) % 12 + 1, 60 - minute) if side == "to" else clock(hour, minute))
    for m in re.finditer(rf"\b(fifteen|ten|five|twenty|thirty) (?:minutes )?(past|after) {H}\b", text):
        add(m, clock(n(m.group(3)), {"fifteen": 15, "ten": 10, "five": 5, "twenty": 20, "thirty": 30}[m.group(1)]))
    for m in re.finditer(rf"\bhalf {H}\b", text):
        add(m, clock(n(m.group(1)), 30))
    for m in CLOCK_DIGITS.finditer(text):
        add(m, clock(int(m.group(1)), int(m.group(2))))
    for m in re.finditer(rf"\b({NUM}) (fifteen|thirty|forty[ -]five)\b", text):
        add(m, clock(n(m.group(1)), {"fifteen": 15, "thirty": 30}.get(m.group(2), 45)))
    for m in re.finditer(rf"\b{H} ?(o'? ?clock|a\.?m\b|p\.?m\b|in the (morning|afternoon)|sharp)", text):
        add(m, clock(n(m.group(1))))
    for m in re.finditer(rf"\b(?:at|for|by|around|about|say|(?:{DAY})(?: at)?) (?!one (?:is|was|'s|has))(?!one's){H}\b(?! (days?|weeks?|minutes?|pounds?|of|years?|times?|or))", text):
        add(m, clock(n(m.group(1))))
    return sorted(found)


def find_days(text: str, now: dt.datetime, last: str = "") -> list[tuple[int, int, str]]:
    """Every day in the text. `last` is the day mentioned just before, for "the day after"."""
    found = [(m.start(), m.end(), m.group(1).capitalize())
             for m in re.finditer(rf"\b({DAY})(?:'s)?\b", text)]
    used: list[tuple[int, int]] = []
    for m in re.finditer(rf"\b(?:a week on )({DAY})\b|\b({DAY}) week\b", text):
        used.append(m.span())
        found.append((m.start(), m.end(), f"{(m.group(1) or m.group(2)).capitalize()} week"))
    for m in re.finditer(rf"\b(?:the )?day (after|before) ({DAY}|tomorrow)\b", text):
        base = m.group(2)
        start = (now.weekday() + 1) % 7 if base == "tomorrow" else [d.lower() for d in DAYS].index(base)
        used.append(m.span())
        found.append((m.start(), m.end(), DAYS[(start + (1 if m.group(1) == "after" else -1)) % 7]))
    simple = {r"\btomorrow\b": 1, r"\b(today|tonight|this (morning|evening))\b": 0}
    for m in re.finditer(rf"\b({NUM}|\d) days (from now|away|off)\b", text):
        found.append((m.start(), m.end(), day_after(now, NUMBERS.get(m.group(1)) or int(m.group(1)))))
    for pattern, ahead in simple.items():
        found += [(m.start(), m.end(), day_after(now, ahead)) for m in re.finditer(pattern, text)]
    for m in re.finditer(rf"\bin ({NUM}|\d) days?'?( time)?\b", text):
        found.append((m.start(), m.end(), day_after(now, NUMBERS.get(m.group(1)) or int(m.group(1)))))
    for m in re.finditer(r"\b(?:the )?(day after|next day|following day|day before)\b(?! (?:tomorrow|{0}))".format(DAY), text):
        step = -1 if m.group(1) == "day before" else 1
        earlier = [d for s, _, d in sorted(found) if s < m.start()] or ([last] if last else [])
        if earlier:
            found.append((m.start(), m.end(), DAYS[(DAYS.index(earlier[-1].split()[0]) + step) % 7]))
    inside = lambda s, e: any(a <= s and e <= b and (a, b) != (s, e) for a, b in used)
    return sorted(x for x in found if not inside(x[0], x[1]))


def called_off(piece: str, days: list[tuple[int, int, str]]) -> tuple[bool, set[int]]:
    """Whether the piece calls something off, and which of its days that is about."""
    off = OFF.search(piece)
    if not off or STILL_ON.search(piece):
        return False, set()
    before = [s for s, e, _ in days if e <= off.start() + 2]
    after = [s for s, e, _ in days if 0 <= s - off.end() <= 12]
    return True, {before[-1]} if before else set(after[:1])


def nearest(piece: str, start: int) -> str:
    """Whether a time belongs to the lift or the visit: the closest mention before it, else after it."""
    ride = [m.start() for m in RIDE.finditer(piece)] + [m.start() for m in re.finditer(r"\btom\b", piece)]
    visit = [m.start() for m in AT_VISIT.finditer(piece)]
    marks = [(p, "ride") for p in ride] + [(p, "visit") for p in visit]
    before, after = [m for m in marks if m[0] < start], [m for m in marks if m[0] > start]
    return max(before)[1] if before else min(after)[1] if after else ""


def pieces(text: str) -> list[str]:
    """Split where a speaker moves to another thing."""
    return [p for p in re.split(r"[.;?!,]| \b(?:and then|then|but|and)\b | (?=lunch (?:on|at)\b)", text) if p and p.strip()]


def topic_of(piece: str) -> str:
    for name in ("carer", "lunch", "cat", "visit"):
        if TOPICS[name].search(piece):
            if name != "visit" and TOPICS["visit"].search(piece):
                return "visit"
            return name
    return ""


def flag_of(text: str) -> str:
    for name, pattern in (("urgent", URGENT), ("scam", SCAM), ("medical", MEDICAL), ("wont_go", WONT_GO)):
        if pattern.search(text):
            return name
    return ""


def asked_about(text: str) -> str:
    """What a question is about, as a topic name. 'other' when there is no such topic."""
    if re.search(r"\b(home|back)\b", text) and re.search(r"\b(how|who|get|getting|bring|after)\b", text):
        return "home"
    for name in ("carer", "cat", "lunch"):
        if TOPICS[name].search(text):
            return name
    if re.search(r"\b(who'?s?|who is|who will)\b", text) and (RIDE.search(text) or "tak" in text or "bring" in text):
        return "driver"
    if find_times(text) and not re.search(rf"\b({DAY})\b", text):
        return "time"
    if re.search(r"\btom\b", text) and not re.search(r"\b(day|thursday|friday)\b", text):
        return "pickup" if re.search(r"\b(time|when)\b", text) else "driver"
    if re.search(r"\bwhat time|what'?s the time|how early|when (do|should) i (need to )?be ready\b", text):
        return "time"
    if re.search(r"\b(where|which hospital|which clinic)\b", text):
        return "place"
    if re.search(rf"\b(when|which day|what day|is it|was it|{DAY}|tomorrow|today)\b", text):
        return "day"
    if TOPICS["visit"].search(text) and re.search(r"\bwhat\b", text):
        return "day"
    return "other"


def listen(said: str, now: dt.datetime, asked: str = "") -> Heard:
    """`asked` is "time" when she was just asked for a time, so a bare "ten" is one."""
    # Keep a dotted clock intact when pieces() splits sentences at periods.
    text = CLOCK_DIGITS.sub(r"\1:\2", tidy(said))
    if asked == "time" and not find_times(text):
        text = re.sub(rf"\b({NUM}|1[0-2]|[1-9])\b", r"at \1", text, count=1)
    heard = Heard(said=said.strip(), flag=flag_of(text), polite=bool(POLITE.search(text)))
    plain = TAG.sub("", text)
    is_question = bool(QUESTION.search(plain)) or (plain == text and text.endswith("?"))
    if is_question:
        heard.question = asked_about(text)

    topic, last_day, said_day = "visit", "", False
    for piece in pieces(text):
        days = find_days(piece, now, last_day)
        if days:
            last_day = days[-1][2]
        named = topic_of(piece)
        if (RIDE.search(piece) or re.search(r"\btom\b", piece)) and named != "lunch":
            named = "visit"
        # "Priya comes, Thursday as usual": the day still belongs to Priya.
        topic = named or (topic if topic != "visit" and not said_day else "visit")
        said_day = bool(days)
        if topic != "visit":
            continue
        off, off_at = called_off(piece, days)
        for start, end, day in days:
            gone = LET_GO_BEFORE.search(piece[:start]) or LET_GO_AFTER.search(piece[end:])
            if start in off_at:
                heard.off_days.append(day)
            else:
                (heard.let_go if gone else heard.days).append(day)
        for start, value in find_times(piece):
            if re.search(r"\b(not|instead of|rather than|was)( at)? *$", piece[:start]):
                continue
            heard_as = nearest(piece, start)
            {"visit": heard.times, "ride": heard.pickups, "": heard.loose}[heard_as].append(value)
        part = re.search(r"\b(afternoon|evening|after lunch|after dinner|tea ?time)\b", piece)
        if part and not find_times(piece) and (days or AT_VISIT.search(piece)):
            heard.loose.append("afternoon" if part.group(1) != "evening" else "evening")
        if RIDE.search(piece):
            heard.drivers += [name for name, p in DRIVERS.items() if re.search(p, piece)]
        if off and not off_at:
            heard.cancelled = True
    for name in ("days", "let_go", "times", "loose", "pickups", "drivers", "off_days"):
        setattr(heard, name, list(dict.fromkeys(getattr(heard, name))))
    # "Thursday, no, Friday": the later one stands.
    heard.days = [d for d in heard.days if d not in heard.let_go]
    if now.hour < 6:
        night_notes(heard, text)
    return heard

"""One conversation with Joan.

Every sentence she hears is put together here from the plan. Nothing that a
model writes, and nothing she says, is ever spoken back to her as a fact.
"""
from __future__ import annotations

import re
from dataclasses import replace

from . import night, rehearsal, followup, match
from .decide import Verdict, judge, objects, settle_times
from .family import CALL_AT, DAYS, spoken_time
from .listen import Heard, listen, reconcile_alarm

MISSES_ALLOWED = 2
SILENCES_ALLOWED = 3
EMERGENCY_NUMBER = "999"
CHECKING = "Let me check that."      # said at once, while her words are being worked out

# Only a short wait or a check may bridge a family answer and its objection.
# No catch-all for unknown turns: a new object, person or alarm ends the link.
_HOLD = re.compile(
    r"(?:(?:oh|ok|okay|just|please|sorry|wait|hang on|hold on|give me|give us|for|"
    r"(?:one|a) (?:sec|second|minute|moment)) )*"
    r"(?:wait|hold on|hang on|(?:one|a) (?:sec|second|minute|moment)|"
    r"(?:let me|i'll|i will) (?:just )?(?:check|look|have a look|take a look|see)|"
    r"(?:i'm|i am) (?:still |just )?(?:checking|looking))"
    r"(?: (?:there|in there|it|that|first|now|again|please|a second|a minute|a moment))*")
_KEEP_REQUEST = re.compile(
    r"(?:(?:no|yes|please|actually|wait|oh|sorry) )*"
    r"(?:(?:i )?(?:don't|do not|never) (?:want you to )?(?:stop|pause)(?: (?:saying|telling me|repeating))?"
    r"|keep (?:saying|repeating|telling me|using)|(?:keep|leave))"
    r" (?:that|it|this|the answer|that answer|that reply)(?: (?:active|as it is|please))*")


def quoted(said: str) -> str:
    return f'"{said.rstrip(".")}."' if not said.endswith(("?", "!")) else f'"{said}"'


class Call:
    def __init__(self, plan: dict, kind: str, next_plan: dict | None = None, nights: int = 0):
        if kind not in ("change", "night"):
            raise ValueError("kind must be change or night")
        self.plan, self.kind, self.nights = plan, kind, nights if kind == "night" else 0      # nights since the rehearsal began
        self.next_plan = next_plan or plan     # what her family changes in the morning counts from the next call
        self.series = ""
        self.stopped = set()
        self.pending: dict[str, dict] = {}  # withdrawn edition -> family's open check, never a spoken fact
        self.visit = plan["visit"]
        self.confirmed: set[str] = set()
        self.misses = 0
        self.silences = 0
        self.asked = ""          # what she was last asked for: "", "day" or "time"
        self.over = False
        self.outcome = ""        # said_back, needs_family, urgent
        self.turns: list[dict] = []
        self.events: list[dict] = []     # what went in, enough to work the whole call out again
        self.family: list[dict] = []
        self._said = ""

    @property
    def now(self):
        """In the rehearsal the night moves on a little each time she presses."""
        return CALL_AT if self.kind == "change" else night.clock_at(len(self.turns), self.nights)

    # --- the plan, in words -------------------------------------------------
    @property
    def when(self) -> str:
        return f"{'today, ' if self.is_today(self.visit['day']) else ''}{self.visit['day']}, at {spoken_time(self.visit['time'])} in the {self.visit.get('part', 'morning')}"

    @property
    def lift(self) -> str:
        return f"{self.visit['driver']} will pick you up at {spoken_time(self.visit['pickup'])}."

    @property
    def first_contact(self) -> str:
        return self.plan["family"][0]

    def is_today(self, day: str) -> bool:
        """In the night, the day that has just begun."""
        return self.kind == "night" and day == DAYS[self.now.weekday()]

    def on(self, day: str) -> str:
        return f"today, {day}" if self.is_today(day) else f"on {day}"

    @property
    def on_when(self) -> str:
        return self.when if self.is_today(self.visit["day"]) else f"on {self.when}"

    def day_word(self, day: str) -> str:
        return "today" if day == DAYS[self.now.weekday()] else day

    def tell(self, when: str, text: str, **details) -> None:
        if not any(m["text"] == text for m in self.family):
            self.family.append({"when": when, "text": text, **details})

    # --- the call -----------------------------------------------------------
    def opening(self) -> list[str]:
        name = self.plan["person"]
        if self.kind == "night":
            return [f"Hello {name}. It's {night.spoken_now(self.now)} in the morning.", "What would you like to know?"]
        return [f"Hello {name}. I'm the family's computer helper.",
                "Your hospital visit has moved.",
                f"It was {self.visit['old_day']}. Now it is {self.when}." if self.visit["old_day"] != self.visit["day"] else f"It's still on {self.visit['day']}. Now it is at {spoken_time(self.visit['time'])} in the {self.visit.get('part', 'morning')}.",
                self.lift,
                "I want to be sure I said that clearly.",
                "Can you tell me, in your own words, what's happening this week?"]

    @property
    def names(self) -> list[str]:
        """Names she may say. Not the day or the time: the listener must not lean towards the right answer."""
        found = [self.plan["carer"]["who"], self.plan["cat"]["who"], self.visit["driver"], *self.plan["family"]]
        found += [a["about"] for a in self.plan.get("answers", ()) if a.get("about")]
        return sorted(set(found))

    @property
    def calendar(self) -> dict[str, str]:
        """The other things in her week, so "when Priya comes" can be turned into a day."""
        return {self.plan[k]["who"]: self.plan[k]["day"] for k in ("carer", "cat")}

    def active(self):
        return [a for a in self.plan.get("answers", ()) if rehearsal.key(a) not in self.stopped and rehearsal.valid(a, self.now.date())]

    def stop(self, keys):
        """Keep the historical transcript. Exclude withdrawn editions from every future selection."""
        self.stopped.update(keys)
        if self.next_plan is self.plan:
            self.next_plan = dict(self.plan)
        self.next_plan["answers"] = [a for a in self.next_plan["answers"] if rehearsal.key(a) not in self.stopped]
        for row in self.turns:
            if row.get("taught_id") in self.stopped:
                row.pop("taught", None)
                row.pop("taught_id", None)

    def _recent_answer(self):
        for turn in reversed(self.turns[-3:]):
            if turn.get("topic") == "checking":
                continue
            source = turn.get("by")
            if source and not turn.get("unsure"):
                return next((a for a in self.active() if a["asked"][0] == source["asked"]), None)
            break
        return None

    def _named_correction(self, said):
        # Only an explicit, unique reference may jump back across a subject change.
        request = re.fullmatch(
            r"(?:no[, ]+)?(?:you (?:were|are)|you’re|you're|that was|that's) wrong about "
            r"(?:(?:the|my) )?([\w ]+)[.! ]*", said.strip().lower())
        if not request:
            return None
        recently_heard = {(t.get("by") or {}).get("asked") for t in self.turns[-5:] if not t.get("unsure")}
        candidates = [a for a in self.active() if a["asked"][0] in recently_heard]
        return match.choose(candidates, "Where is my " + request[1] + "?", 0)

    def hear(self, said: str, by_model: Heard | None = None, unsure: bool = False, *, replay_closed=None) -> dict:
        """`by_model` is a model's notes on the same words. `unsure`: a day or a number was hard to make out."""
        if self.over:
            raise RuntimeError("This call has ended. Start again.")
        self.events.append({"said": said, "notes": by_model.as_dict() if by_model is not None else None, "unsure": unsure, "stopped": sorted(self.stopped)})
        heard = by_rules = listen(said, self.now, self.asked)
        if by_model is not None:
            heard = settle_times(by_model, by_rules)
            if self.kind != "night" and by_rules.flag in ("urgent", "scam", "leaving"):
                heard.flag = by_rules.flag
        dispute = previous = None
        checking = keeping = False
        if self.kind == "night":
            heard.flag = reconcile_alarm(said, by_rules.flag, by_model.flag if by_model else "")
            followup.resolve(said, heard, self.turns, self.plan | {"answers": self.active()}, self.now, unsure=unsure)
            if not heard.flag and not unsure:
                previous = self._named_correction(said) or self._recent_answer()
                if heard.question == "bother" and by_rules.question != "bother" and re.search(r"\bsorry\b", said, re.I):
                    heard.question = by_rules.question or "other"
                if previous:
                    words = re.sub(r"[\s,!.?…—]+", " ", said.lower().replace("’", "'")).strip()
                    checking = bool(_HOLD.fullmatch(words) or re.fullmatch(
                        r"(?:(?:hang on|hold on|wait|one moment|just a minute)(?: love| dear)? )?"
                        r"i (?:haven't|have not) (?:even )?(?:looked|checked)(?: (?:in )?there)? yet", words))
                    keeping = bool(_KEEP_REQUEST.fullmatch(words))
                    if checking or keeping:
                        heard.same, heard.question = 0, "checking" if checking else "kept"
                    elif rehearsal.rejection_refers_to(said, previous, model_reject=heard.relation == "reject"):
                        dispute = previous
            if dispute:
                self.stop(rehearsal.related(self.active() + self.next_plan["answers"], dispute))
                heard.same, heard.question = 0, "other"
        self._said = heard.said = said.strip()
        verdict = judge(heard, self.visit, self.confirmed)
        # A model can supply a plausible visit time that the caller never gave.
        # Keep its other notes, but don't certify a ride-only readback that way.
        if (self.kind == "change" and by_model is not None and verdict.label in ("right", "unclear")
                and (verdict.label == "right" or "time" in verdict.got)
                and judge(by_rules, self.visit, self.confirmed).pickup_only):
            heard = replace(heard, times=by_rules.times, loose=by_rules.loose, pickups=by_rules.pickups)
            verdict = judge(heard, self.visit, self.confirmed)
        # She only passes if neither listener objects: a word the machine half heard, or a clash the rules saw.
        clash = by_model is not None and objects(by_rules, self.visit, self.confirmed)
        if (unsure or clash) and verdict.label in ("right", "partial"):
            verdict = Verdict("unclear")
        if self.kind == "change" and verdict.wrong_about == "day":
            self.confirmed.discard("day")
        if self.kind == "change" and (verdict.pickup_only or verdict.wrong_about == "time"):
            self.confirmed.discard("time")
        if not (unsure or clash):
            self.confirmed.update(verdict.got)
        by = None                                     # the plan's own facts come first, then her family's words
        if self.kind == "night" and not (checking or keeping or dispute) and not heard.question.startswith("order:") and heard.question not in night.FACTS and (heard.same or heard.question not in night.WEEKLY) and (
                verdict.label in ("question", "unclear") or verdict.label == "ring" and night.for_another(self, said)):
            query = said
            if self.plan.get("practice"):
                # Joan's two fictional objects have ordinary nicknames. Do not
                # collapse reading and everyday pairs in a real family book.
                query = re.sub(r"\b(?:reading (?:specs|glasses|spectacles)|eyeglasses)\b", "glasses", query, flags=re.I)
                query = re.sub(r"\b(?:winter|wool|woollen) scarf\b", "scarf", query, flags=re.I)
                query = re.sub(r"\bscarf (?:that )?i wear (?:a?round|on) my neck\b", "scarf", query, flags=re.I)
                query = re.sub(r"^(?:(?:oh )?dear|love|it's (?:cold|chilly)(?:, dear)?|sorry to ask again,? but)[,.! ]+", "", query, flags=re.I)
                # A correction to the question selects a subject, not a new fact.
                corrected = re.fullmatch(
                    r"(?:(?:sorry|no|actually)[, ]+)*i mean(?:t)? (?:my |the )?(glasses|scarf|specs|spectacles)"
                    r"[, ]+not (?:the |my )?(?:glasses|scarf|specs|spectacles)[.!? ]*", query, re.I)
                missing = re.fullmatch(
                    r"i (?:can't|cannot|couldn't) find (?:my |the )?(glasses|scarf|specs|spectacles)[.,! ]+"
                    r"(?:any (?:clue|idea) |do you know )?where (?:i (?:left|put) (?:'em|them|it)|they are|it is)[?!. ]*",
                    query, re.I)
                if corrected or missing:
                    query = "Where is my " + (corrected or missing)[1] + "?"
                brief = re.fullmatch(r"(?:and |what about |how about )(?:my |the )?([\w ]+)\??", query.lower())
                if brief and previous and match._describe(previous["asked"][0])[1] == "location":
                    query = "Where is my " + brief[1] + "?"
            by = rehearsal.select(self.active(), query, self.now.date(), heard.same, trusted=heard.checked, verified=heard.verified)
        if previous and not (by or dispute or checking or keeping or heard.flag):
            repeat = re.fullmatch(
                    r"(?:please |could you |can you |sorry |i didn't catch that |would you )*(?:one more time|say (?:it|that) (?:again|one more time)|"
                    r"repeat (?:it|that|your answer)|pardon)(?: please| slowly)*", re.sub(r"[,!.?]", "", said.lower().replace("’", "'")).strip())
            playback = re.fullmatch(
                r"(?:(?:sorry|i'm not sure i heard you(?: properly)?|i didn't hear (?:it|that)|"
                r"hold on|hang on|i'm still looking|please|could you|can you|would you) )*"
                r"(?:run (?:it|that) by me (?:again|once more)|go over (?:it|that) again|"
                r"keep (?:telling|reminding) me where to look)(?: please)?", words)
            if repeat or playback:
                by = previous
                heard.relation = "repeat"
        woken = sum(m["when"] == "now" for m in self.family)
        at = self.now
        lost = self.kind == "night" and by_model is None and not heard.flag and (verdict.label == "unclear" or heard.question == "other")
        unknown = not by and (lost or verdict.label == "question" and heard.question in ("home", "other", "someone"))
        # Resolve only unanswered questions, after alarms and active replies have priority.
        review = closed = None
        if unknown and not (dispute or checking or keeping or heard.flag):
            if replay_closed:
                review = closed = replay_closed
            elif self.pending:
                linked = rehearsal.select(list(self.pending.values()), said, at.date(), 0)
                if linked:
                    review = next(k for k, entry in self.pending.items() if entry is linked)
                    if linked.get("closed"):
                        closed = review
        if checking:
            reply = ["Take your time."]
        elif keeping:
            reply = ["I'll keep that answer."]
        elif dispute:
            self.tell("soon", f'Please check the answer to “{dispute["asked"][0]}” before reusing it. Joan said: {quoted(said)}',
                      review=rehearsal.key(dispute))
            reply = ["I'll stop saying that.", f"I'll ask {self.first_contact} to check."]
        elif closed:
            # Replaying a later closure must never change an earlier spoken promise.
            self.events[-1]["closed_review"] = closed
            reply = ["That answer is still paused.", f"If something is wrong, contact {self.first_contact} directly."]
        else:
            if lost and not by and not unsure and re.search(
                    r"\b(?:who|whose|where|what|when|which|how|do we know|do you know|is there|can you tell|will she|will he|will they|will that|am i|do i need|before|after|earlier|later)\b", self._said.lower()):
                reply = self.fact("other")
                if not self.plan.get("practice"):
                    reply.append(f"If something is wrong, contact {self.first_contact} directly.")
            else:
                reply = list(by["say"]) if by else night.unsure(self, quoted(heard.said)) if lost else self.answer(heard, verdict)
        topic = "lost" if lost and not by else "other" if by else heard.flag or heard.question or ("day" if verdict.label == "wrong" else verdict.label)
        turn = {"listener": "claude" if by_model is not None else "rules", "unsure": unsure, "unknown": unknown, "said": heard.said, "heard": heard.as_dict(), "verdict": verdict.label,
                "wrong_about": verdict.wrong_about, "got": verdict.got, "reply": reply, "topic": topic,
                "at": f"{at.hour % 12 or 12}:{at.minute:02d}", "by": by and {"who": by["by"], "about": by.get("about", ""),
                                                                            "asked": by["asked"][0], "edition": rehearsal.key(by)},
                "woke": sum(m["when"] == "now" for m in self.family) > woken}
        if dispute:
            edition = rehearsal.key(dispute)
            turn.update(disputed=dispute["asked"][0], review=edition, topic="paused", unknown=False)
            self.pending[edition] = {"asked": dispute["asked"], "said": turn["said"],
                                     "day": DAYS[at.weekday()], "until": dispute.get("until", "")}
        elif review:
            turn["review"] = review
            if closed:
                turn["closed_review"] = True
        self.turns.append(turn)
        return turn

    def silence(self) -> list[str]:
        """She spoke, or didn't, and no words came through. That is never counted as a mistake of hers."""
        if self.over:
            raise RuntimeError("This call has ended. Start again.")
        self.events.append({"said": None})
        self.silences += 1
        if self.kind == "change" and self.silences >= SILENCES_ALLOWED:
            self.over, self.outcome = True, "needs_family"
            self.tell("now", f"I couldn't hear {self.plan['person']} on the phone. She may not know it's {self.visit['day']}. Please ring her yourself.")
            return [f"I can't hear you, {self.plan['person']}. This practice phone can’t call {self.first_contact}."]
        return ["I didn't hear that.", "Press the button, and tell me again."]

    def answer(self, heard, verdict: Verdict) -> list[str]:
        name, contact = self.plan["person"], self.first_contact
        practice = "This is a rehearsal. No one was contacted."
        if verdict.label == "urgent":
            self.over, self.outcome = self.kind == "change", "urgent"          # the phone by her bed stays on
            self.tell("now", f"{name} may be hurt. She said: {quoted(heard.said)} Ring her now.")
            return [f"{name}, ring {EMERGENCY_NUMBER} now, or press your alarm.",
                    practice]
        if verdict.label == "scam":
            self.tell("now", f"Someone may be asking {name} for money. She said: {quoted(heard.said)}")
            if self.kind == "night":
                return ["Don't share a code, PIN, card details or money.", practice]
            return self.then_ask([f"Please don't give anyone your card or any money.",
                                  f"Your visit is still {self.when}.", practice])
        if verdict.label == "medical":
            self.tell("soon", f"{name} has a question for the clinic: {quoted(heard.said)}")
            return self.then_ask([f"I can't answer that one. I'll ask {contact} to find out from the clinic."])
        if verdict.label == "wont_go":
            self.over, self.outcome = True, "needs_family"
            self.tell("soon", f"{name} says she doesn't want to go. Nothing has been changed. Please talk to her.")
            return ["I won't change anything.", f"I’ve left a note in {contact}’s practice book."]
        if verdict.label in ("leaving", "ring"):
            return night.alarm(self, verdict.label, quoted(heard.said))
        if verdict.label == "question":
            special = night.answer(self, heard.question) if self.kind == "night" else None
            return special or self.then_ask(self.fact(heard.question, verdict.their_word))
        if self.kind == "night":
            return self.night_reply(verdict)
        return self.check_reply(verdict)

    def then_ask(self, lines: list[str]) -> list[str]:
        if self.kind == "change":
            return lines + ["So, can you tell me what's happening this week?"]
        return lines

    def fact(self, topic: str, their_day: str = "") -> list[str]:
        v, contact = self.visit, self.first_contact
        rest = [night.REST] if self.kind == "night" else []
        not_that = [f"Not {self.day_word(their_day)}."] if their_day else []
        if topic.startswith("order:"):
            _, first, second = topic.split(":")
            def describe(key):
                return self.fact("day" if key == "visit" else key)[0]
            gap = DAYS.index(self.plan[second]["day"]) - DAYS.index(self.plan[first]["day"])
            link = {0:"On the same day, ", 1:"The next day, "}.get(gap,"")
            second_line = describe(second)
            if link:
                if second_line.startswith(("The ", "You")):
                    second_line = second_line[0].lower() + second_line[1:]
                second_line = link + second_line
            return [describe(first), second_line]
        if topic == "day":
            return not_that + [f"The hospital is {self.on_when}."] + rest
        if topic == "time":
            return [f"Your visit is {self.on_when}.", self.lift] + rest
        if topic in ("driver", "pickup"):
            return [f"{v['driver']} is driving you.", f"The car comes at {spoken_time(v['pickup'])} {self.on(v['day'])}."] + rest
        if topic == "previous_day":
            return [f"The visit was on {v['old_day']}.", f"It's now {self.on_when}."]
        if topic == "interval":
            def minutes(key):
                hour, minute = map(int, v[key].split(":"))
                part = v.get("pickup_part" if key == "pickup" else "part", "morning")
                return hour % 12 * 60 + minute + (720 if part != "morning" else 0)
            gap = minutes("time") - minutes("pickup")
            if 0 < gap < 720:
                return [f"There are {gap} minutes between your lift and the appointment.", self.lift]
            return [f"I'll ask {contact} to check those times."]
        if topic == "place":
            return [f"It's at {v['where']}."]
        if topic == "carer":
            c = self.plan["carer"]
            context = []
            if re.search(r"\b(?:be up|get up|wake up|get ready|be ready|in a few hours)\b",self._said.lower()):
                context.append(f"Today is {DAYS[self.now.weekday()]}.")
                if DAYS.index(c["day"]) == (self.now.weekday() + 1) % 7:
                    context.append(f"{c['who']} is coming tomorrow, not this morning.")
            return context + [f"{c['who']} comes to your home {self.on(c['day'])}, at {spoken_time(c['time'])} in the {c.get('part', 'morning')}, as usual."] + rest
        if topic == "lunch":
            c = self.plan["lunch"]
            return [f"You're having lunch with {c['who']} {self.on(c['day'])}, at {spoken_time(c['time'])} in the {c.get('part', 'afternoon')}.", f"It's at {c['who']}'s home."] + rest
        if topic == "cat":
            c = self.plan["cat"]
            answer = [f"{c['who']} is feeding the cat {self.on(c['day'])}."]
            if re.search(r"\b(?:while|during)\b", self._said.lower()):
                answer.append("I don't know what time the cat will be fed.")
            return answer
        if topic == "home":
            self.tell("soon", f"{self.plan['person']} asked how she gets home from the hospital. That isn't settled.")
            return [f"I don't know how you're getting home yet. I'll ask {contact}."]
        self.tell("soon", f"{self.plan['person']} asked something I couldn't answer: {quoted(self._said)}",
                  unanswered=len(self.turns))
        return [f"I don't know that one. I'll ask {contact}."]

    def correction(self, verdict: Verdict) -> list[str]:
        v = self.visit
        if verdict.wrong_about == "day":
            praise = ["You've got the time right. It's just the day."] if "time" in verdict.got else []
            return praise + [f"Not {self.day_word(verdict.their_word)}. {v['day']}."]
        if verdict.wrong_about == "cancelled":
            return [f"It isn't cancelled. It has moved, to {self.when}."]
        if verdict.wrong_about == "driver":
            if verdict.their_word == "yourself":
                return ["You don't have to make your own way.", self.lift]
            return [f"It's {v['driver']} who is coming for you, not {verdict.their_word}.", self.lift]
        praise = [f"{v['day']}, yes."] if "day" in verdict.got else []
        return praise + [f"The visit is at {spoken_time(v['time'])}, and {v['driver']} comes at {spoken_time(v['pickup'])}."]

    def check_reply(self, verdict: Verdict) -> list[str]:
        name, contact, v = self.plan["person"], self.first_contact, self.visit
        if verdict.label == "right":
            self.over, self.outcome = True, "said_back"
            self.tell("soon", f"{name} has it right. In her words: {quoted(self._said)}")
            return [f"That's right, {name}.", f"{self.when}. {self.lift}",
                    "If you want to check, press the button and ask me. Any time."]
        if verdict.label == "partial" and self.asked != "time":
            self.asked = "time"
            if not verdict.pickup_only:
                return [f"{v['day']}, that's right.", "And what time is it?"]
        else:
            self.misses += 1
        lines = self.correction(verdict) if verdict.label == "wrong" else []
        if self.misses >= MISSES_ALLOWED:
            self.over, self.outcome = True, "needs_family"
            belief = {"day": f"still says {verdict.their_word}", "cancelled": "thinks it's cancelled",
                      "driver": f"thinks it's {verdict.their_word}, not {v['driver']}, for the lift",
                      "time": "has the time wrong"}.get(verdict.wrong_about, "didn't say it back clearly")
            self.tell("now", f"{name} {belief}. I tried twice. Please ring her yourself.")
            return (lines or [f"It's {self.when}."]) + [
                f"That's all right, {name}. It's a lot to take in.", f"This practice phone can’t call {contact}."]
        if verdict.label == "wrong":
            if verdict.wrong_about == "time" and "day" in self.confirmed:
                self.asked = "time"
                return lines + ["What time is the visit?"]
            self.asked = ""
            return lines + ["Tell me once more. What's happening, and when?"]
        if verdict.label == "partial":
            if verdict.pickup_only:
                return [self.lift, f"The visit is at {spoken_time(v['time'])}.", "What time is the visit?"]
            return [f"It's at {spoken_time(v['time'])}. {self.lift}", "What time is the visit?"]
        self.asked = "day"
        return ["I just want to be sure, because it has changed.", "Which day is the hospital?"]

    def night_reply(self, verdict: Verdict) -> list[str]:
        first = self.correction(verdict) if verdict.label == "wrong" else \
            ["Yes, that's right."] if verdict.label in ("right", "partial") else ["Nothing is happening tonight."]
        return first + [f"The hospital is {self.on_when}.", night.REST]

    def morning_note(self) -> str:
        return night.note(self) if self.kind == "night" else ""

"""One fictional call. No model can supply a reply or confirm a restoration."""
import copy
from dataclasses import dataclass
from . import plan

ITEMS = ("glasses", "scarf")
NONE = "none"
OTHER = ("wait", "unknown", "clarify")
ACTIONS = ("ask", "pause", "keep", "restore")
PAIRS = {"pause_glasses_ask_scarf": ("glasses", "scarf"),
         "pause_scarf_ask_glasses": ("scarf", "glasses")}
CONFLICTS = {"conflict_" + t: t for t in ITEMS}
CHOICES = tuple(f"{a}_{t}" for a in ACTIONS for t in ITEMS) + OTHER + tuple(PAIRS) + tuple(CONFLICTS)


class InconsistentReading(RuntimeError):
    """Completed model response whose structured fields cannot be verified."""


@dataclass(frozen=True, eq=False)
class Turn:
    text: str
    editions: tuple


def verdict(text, primary, second):
    """Only a literal ending of THIS utterance can support a release.

    A complete ending does not imply consent. Require a second reading of the
    full turn, with no access to the first selection. Both can still be wrong.
    """
    if not isinstance(primary, dict) or not isinstance(second, dict):
        return None
    if set(primary) != {"choice", "evidence"} or set(second) != {"choice"}:
        return None
    choice, quote = primary["choice"], primary["evidence"]
    if choice not in CHOICES or second["choice"] != choice:
        return None
    if not isinstance(quote, str) or not any(c.isalnum() for c in quote):
        return None
    quote = quote.strip()
    at = text.rfind(quote)
    if at < 0 or text[at+len(quote):].strip(" \t.!?,…"):
        return None
    if at and text[at-1].isalnum() and quote[0].isalnum():
        return None
    return choice, text[at:]


class Session:
    def __init__(self):
        self.base = plan.make()
        self.grants = self.editions()
        self.disabled = {}
        self.unresolved = {}
        # A failed lookup and an unopened, verified review are different.
        # Never infer that an answer was heard from either of them.
        self.incomplete = {}
        self.heard = {}
        self.offer = self.turn = None
        self.history = []
        self.last_delivery = None
        self._review_turn = None
        self.opening = self.finish("Where are my glasses?", "ask", "glasses", True)

    def editions(self):
        return tuple(plan.edition(self.base, t) for t in ITEMS)

    def allowed(self, target):
        if target not in ITEMS:
            return False
        i = ITEMS.index(target)
        return bool(self.grants[i] and self.editions()[i] == self.grants[i])

    def current_items(self, records):
        """Only a matching, unexpired edition may describe a current setting."""
        return sorted(t for t in ITEMS if t in records and self.allowed(t)
                      and records[t] == self.grants[ITEMS.index(t)])

    def last_shown(self):
        if self.last_delivery:
            item, edition = self.last_delivery
            if self.allowed(item) and edition == self.grants[ITEMS.index(item)]:
                return item
        return NONE

    def conflicts(self):
        return self.current_items(self.unresolved)

    def uncertain(self):
        return [t for t in self.current_items(self.incomplete)
                if t not in self.current_items(self.heard)]

    def failed_lookup(self, ticket, choices):
        if ticket is not self.turn:
            return
        for item in ITEMS:
            if ("ask_" + item in choices and self.allowed(item)
                    and ticket.editions[ITEMS.index(item)] == self.grants[ITEMS.index(item)]
                    and item not in self.heard):
                self.incomplete[item] = self.grants[ITEMS.index(item)]

    def protect(self, ticket, items):
        """A disputed stop blocks selection. It never silently changes consent."""
        if ticket is not self.turn:
            return self.hold()
        for item in items:
            if (item in self.current_items(self.heard) + self.uncertain() and item not in self.disabled
                    and ticket.editions[ITEMS.index(item)] == self.grants[ITEMS.index(item)]):
                self.unresolved[item] = self.grants[ITEMS.index(item)]
        self.turn = self.offer = self._review_turn = None
        return self.finish(ticket.text, "clarify", NONE, False)

    def settle(self, item, pause):
        self.turn = self.offer = self._review_turn = None
        if item not in self.conflicts() or item in self.disabled:
            return self.hold()
        if pause and item not in self.current_items(self.heard):
            return self.hold()
        edition = self.unresolved.pop(item)
        self.incomplete.pop(item, None)
        if pause:
            self.disabled[item] = edition
        return self.finish("[Pause answer]" if pause else "[Keep active]",
                           "pause" if pause else "keep", item, True)

    def prepare(self, text):
        self.offer = self.turn = self._review_turn = None
        if not isinstance(text, str) or not text.strip() or len(text) > 140 or not text.isprintable():
            raise ValueError("Use one short fictional sentence.")
        self.turn = Turn(text, self.editions())
        return self.turn

    def review(self, ticket, item, evidence, stopped=None):
        """Log the question before the click, without granting a delivery."""
        if ticket is not self.turn or self._review_turn is not None:
            return self.hold()
        self._review_turn = ticket
        prompt = f"Do you want the {item} answer?"
        if stopped:
            prompt = f"The {stopped} answer is paused. " + prompt
        row = self.row(ticket.text, "review", item, True, prompt, evidence)
        if stopped:
            row["also_paused"] = stopped
        self._remember(row, item)
        return row

    def resolve(self, ticket, primary, second):
        if ticket is None or ticket is not self.turn:
            return self.hold()
        if self._review_turn is ticket:
            # The click completes one turn. It isn't a new utterance.
            self.history.pop()
            self._review_turn = None
        self.turn = None
        result = verdict(ticket.text, primary, second)
        if (not result and ticket.editions == self.editions() and isinstance(primary, dict)
                and isinstance(second, dict) and set(second) == {"choice"}
                and (primary.get("choice"), second["choice"]) in
                    (("ask_glasses", "ask_scarf"), ("ask_scarf", "ask_glasses"))
                and verdict(ticket.text, primary, {"choice": primary["choice"]})):
            row = self.finish(ticket.text, "clarify", NONE, False)
            row["reply"] = "Do you mean the glasses or the scarf?"
            return row
        if not result or ticket.editions != self.editions():
            return self.finish(ticket.text, "clarify", NONE, False)
        choice, evidence = result
        if choice in PAIRS:
            stopped, item = PAIRS[choice]
            if (not self.allowed(stopped) or stopped not in self.current_items(self.disabled)
                    or not self.allowed(item) or item in self.conflicts() or item in self.disabled):
                return self.finish(ticket.text, "clarify", NONE, False)
            row = self.apply(ticket.text, "ask", item, evidence)
            row["also_paused"] = stopped
            return row
        action, _, item = choice.partition("_")
        return self.apply(ticket.text, action, item or NONE, evidence)

    def apply(self, text, action, item, evidence):
        # Called by resolve after both readers agree. The two baseline scripts
        # in testing can also use this same permission check directly.
        if action == "clarify" and self.uncertain():
            # After a failed lookup, an unresolved follow-up cannot silently
            # reset the topic and make the unverified answer available again.
            for name in self.uncertain():
                self.unresolved[name] = self.incomplete[name]
        if action in OTHER:
            return self.finish(text, action, NONE, True, evidence)
        if action not in ACTIONS or not self.allowed(item) or item in self.conflicts():
            return self.finish(text, "clarify", NONE, False)
        edition = self.grants[ITEMS.index(item)]
        if action == "pause":
            if self.heard.get(item) != edition:
                # A valid reading is not authority to change an unheard answer.
                if item in self.uncertain():
                    self.unresolved[item] = edition
                    return self.finish(text, "clarify", NONE, False)
                return self.finish(text, "clarify", NONE, False, unheard=item)
            if item in self.disabled:
                action = "keep"
            self.disabled[item] = edition
        if action == "restore":
            if self.disabled.get(item) != edition:
                return self.finish(text, "clarify", NONE, False)
            self.offer = (item, edition, object())
        return self.finish(text, action, item, True, evidence)

    def hold(self):
        return self.row("", "clarify", NONE, False, "That request is no longer current.")

    def decline(self):
        """Drop only the current proposal, including when no questions remain."""
        available = self.offer is not None or (
            self.turn is not None and self.turn is self._review_turn)
        self.turn = self.offer = self._review_turn = None
        if not available:
            return self.hold()
        return self.finish("[Not now]", "wait", NONE, True)

    def confirm(self, button):
        if button is None or button is not self.offer:
            return self.hold()
        item, edition, _ = self.offer
        self.offer = self.turn = None
        if not self.allowed(item) or self.disabled.get(item) != edition:
            return self.finish("[Confirm]", "clarify", NONE, False)
        del self.disabled[item]
        return self.finish("[Confirm]", "confirm", item, True)

    def night(self):
        self.turn = self.offer = self._review_turn = None
        self.base.plan = copy.deepcopy(self.base.next_plan)
        self.base.nights += 1
        self.last_delivery = None
        self.history.clear()
        return self.finish("[Next night]", "wait", NONE, True, night=True)

    def row(self, text, action, target, checked, reply, evidence="", delivered=False):
        return dict(said=text, action=action, target=target, reply=reply, checked=checked,
                    delivered=delivered, evidence=evidence, paused=self.current_items(self.disabled),
                    blocked=self.conflicts(),
                    unconfirmed=[t for t in self.conflicts() if t in self.uncertain()],
                    pending=self.offer[0] if self.offer else NONE,
                    next_active=sorted(t for t in ITEMS if self.allowed(t) and t not in self.disabled
                                       and t not in self.conflicts()))

    def finish(self, text, a, t, checked, evidence="", *, unheard=None, night=False):
        deliver = (a == "ask" and checked and self.allowed(t)
                   and t not in self.disabled and t not in self.conflicts())
        if deliver:
            reply = plan.saved(self.base, t)["say"][0]
            self.incomplete.pop(t, None)
            self.heard[t] = self.grants[ITEMS.index(t)]
            self.last_delivery = (t, self.heard[t])
        elif a in ("pause", "ask", "keep") and t in self.disabled:
            reply = f"The {t} answer is paused."
        else:
            reply = dict(keep=f"I’ll keep the {t} answer on.",
                         restore=f"Bring back the {t} answer? Please confirm below.",
                         confirm=f"The {t} answer is back.", wait="Take your time.",
                         unknown="I don’t have an answer for that.",
                         clarify="Could you say what you want me to do, and with which item?")[a]
        if a == "clarify" and unheard in ITEMS:
            reply = (f"I haven’t given the {unheard} answer yet. "
                     "You can pause it after you hear it.")
        elif a == "clarify" and self.conflicts():
            reply = ("Both locations are hidden. Choose separately for each answer."
                     if len(self.conflicts()) == 2 else
                     "I couldn't verify the earlier lookup. That location stays hidden."
                     if self.conflicts()[0] in self.uncertain() else
                     "I’ll keep that location hidden until you choose below.")
        elif a == "clarify" and checked:
            reply = "Do you mean the glasses or the scarf?"
        if night:
            reply = "A new night. Your choices carry over."
        row = self.row(text, a, t, checked, reply, evidence, deliver)
        subject = self.history[-1]["subject"] if a == "wait" and self.history else t
        self._remember(row, unheard or subject)
        return row

    def _remember(self, row, subject):
        row["subject"] = subject
        self.history.append({k: row[k] for k in ("said", "action", "target", "subject", "delivered")})
        self.history = self.history[-6:]

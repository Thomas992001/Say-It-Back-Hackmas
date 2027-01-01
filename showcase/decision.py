"""One fictional call. No model can supply a reply or confirm a restoration."""
import copy
from dataclasses import dataclass
from . import plan

ITEMS = ("glasses", "scarf")
NONE = "none"
OTHER = ("wait", "unknown", "clarify")
ACTIONS = ("ask", "pause", "keep", "restore")
CHOICES = tuple(f"{a}_{t}" for a in ACTIONS for t in ITEMS) + OTHER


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
        self.heard = {}
        self.offer = self.turn = None
        self.history = []
        self.opening = self.finish("Where are my glasses?", "ask", "glasses", True)

    def editions(self):
        return tuple(plan.edition(self.base, t) for t in ITEMS)

    def allowed(self, target):
        if target not in ITEMS:
            return False
        i = ITEMS.index(target)
        return bool(self.grants[i] and self.editions()[i] == self.grants[i])

    def prepare(self, text):
        self.offer = self.turn = None
        if not isinstance(text, str) or not text.strip() or len(text) > 140 or not text.isprintable():
            raise ValueError("Use one short fictional sentence.")
        self.turn = Turn(text, self.editions())
        return self.turn

    def resolve(self, ticket, primary, second):
        if ticket is None or ticket is not self.turn:
            return self.hold()
        self.turn = None
        result = verdict(ticket.text, primary, second)
        if not result or ticket.editions != self.editions():
            return self.finish(ticket.text, "clarify", NONE, False)
        choice, evidence = result
        action, _, item = choice.partition("_")
        return self.apply(ticket.text, action, item or NONE, evidence)

    def apply(self, text, action, item, evidence):
        # Called by resolve after both readers agree. The two baseline scripts
        # in testing can also use this same permission check directly.
        if action in OTHER:
            return self.finish(text, action, NONE, True, evidence)
        if action not in ACTIONS or not self.allowed(item):
            return self.finish(text, "clarify", NONE, False)
        edition = self.grants[ITEMS.index(item)]
        if action == "pause":
            if self.heard.get(item) != edition:
                return self.finish(text, "clarify", NONE, False)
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
        self.turn = self.offer = None
        self.base.plan = copy.deepcopy(self.base.next_plan)
        self.history.clear()
        return self.finish("[Next night]", "wait", NONE, True)

    def row(self, text, action, target, checked, reply, evidence="", delivered=False):
        return dict(said=text, action=action, target=target, reply=reply, checked=checked,
                    delivered=delivered, evidence=evidence, paused=sorted(self.disabled),
                    pending=self.offer[0] if self.offer else NONE,
                    next_active=sorted(t for t in ITEMS if self.allowed(t) and t not in self.disabled))

    def finish(self, text, a, t, checked, evidence=""):
        deliver = a == "ask" and checked and self.allowed(t) and t not in self.disabled
        if deliver:
            reply = plan.saved(self.base, t)["say"][0]
            self.heard[t] = self.grants[ITEMS.index(t)]
        elif a in ("pause", "ask", "keep") and t in self.disabled:
            reply = f"The {t} answer is paused."
        else:
            reply = dict(keep=f"I’ll keep the {t} answer on.",
                         restore=f"Bring back the {t} answer? Please confirm below.",
                         confirm=f"The {t} answer is back.", wait="Take your time.",
                         unknown="I don’t have an answer for that.",
                         clarify="Could you say what you want me to do, and with which item?")[a]
        if text == "[Next night]":
            reply = "A new night. Your choices carry over."
        row = self.row(text, a, t, checked, reply, evidence, deliver)
        subject = self.history[-1]["subject"] if a == "wait" and self.history else t
        row["subject"] = subject
        self.history.append({k: row[k] for k in ("said", "action", "target", "subject", "delivered")})
        self.history = self.history[-6:]
        return row

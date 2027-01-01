"""The browser receives no location for a new request before an item-specific click."""
import secrets
from .decision import ITEMS, Session, verdict


class Call:
    def __init__(self):
        self.s = Session()
        self.preview = None
        self.token = self.rotate()

    def rotate(self):
        self.token = secrets.token_urlsafe(24)
        return self.token

    def begin(self, text):
        self.preview = None
        self.rotate()
        return self.s.prepare(text)

    def propose(self, ticket, first, second):
        if ticket is None or ticket is not self.s.turn:
            return self.s.hold()
        action = first.get("choice") if isinstance(first, dict) else None
        # No second call for a non-disclosing action. Asking about a paused
        # item cannot re-enable it. A restoration always needs a new click.
        if second is None and action not in [
            "ask_" + item for item in ITEMS if item not in self.s.disabled
        ]:
            vote = {"choice": action}
            supported = verdict(ticket.text, first, vote)
            if supported and ticket.editions == self.s.editions():
                a, _, t = action.partition("_")
                self.s.turn = None
                return self.s.apply(ticket.text, a, t or "none", supported[1])
        result = verdict(ticket.text, first, second)
        if result and ticket.editions == self.s.editions():
            choice, evidence = result
            a, _, t = choice.partition("_")
            if a == "ask" and self.s.allowed(t) and t not in self.s.disabled:
                self.preview = (ticket, dict(first), dict(second), t)
                return self.s.row(ticket.text, "review", t, True,
                                  f"Do you want the {t} answer?", evidence)
        return self.s.resolve(ticket, first, second)

    def click(self, op, item, token):
        if token != self.token:
            return self.s.hold()
        self.rotate()
        p, self.preview = self.preview, None
        if op == "night":
            return self.s.night()
        if op == "reveal" and p and item == p[3]:
            return self.s.resolve(*p[:3])
        self.s.turn = None
        if op == "confirm":
            return self.s.confirm(self.s.offer)
        self.s.offer = None
        return self.s.hold()

    def dispatch(self, body, read):
        if body.get("token") != self.token:
            raise ValueError("Expired choice.")
        op = body["op"]
        if op == "ask":
            ticket = self.begin(body["text"])
            first = read(self.s, ticket.text, "primary")
            second = None
            choice = first.get("choice") if isinstance(first, dict) else None
            if choice in ("ask_glasses", "ask_scarf") and choice[4:] not in self.s.disabled:
                second = read(self.s, ticket.text, "check")
            return self.propose(ticket, first, second), first, second
        if op not in ("confirm", "reveal", "night"):
            raise ValueError("Unknown action.")
        return self.click(op, body.get("item"), self.token), None, None

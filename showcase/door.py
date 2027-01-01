"""The browser receives no location for a new request before an item-specific click."""
import secrets
from .decision import ITEMS, Session, verdict


def needs_check(session, choice):
    """Independently verify every restoration and every possible disclosure."""
    return any(choice == "restore_" + t or
               (choice == "ask_" + t and t not in session.disabled)
               for t in ITEMS)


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
        # A lookup of a paused item simply reports the pause. A request to
        # change that setting needs two readings and a separate button.
        if second is None and not needs_check(self.s, action):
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
            if (needs_check(self.s, choice)
                    and verdict(ticket.text, first, {"choice": choice})):
                second = read(self.s, ticket.text, "check")
            return self.propose(ticket, first, second), first, second
        if op not in ("confirm", "reveal", "night"):
            raise ValueError("Unknown action.")
        return self.click(op, body.get("item"), self.token), None, None

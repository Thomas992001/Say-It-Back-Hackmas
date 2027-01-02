"""The browser receives no location for a new request before an item-specific click."""
import secrets
from .decision import ITEMS, PAIRS, CONFLICTS, Session, verdict, InconsistentReading


def split_output(reading):
    # Metadata is never an authority to reveal or change an answer.
    if not isinstance(reading, dict):
        return reading, False, None, None, False
    value = reading.copy()
    reference = value.pop("referent", None)
    muted = value.get("choice") == "wait" and value.get("mute") is True
    if muted:
        value.pop("mute")
    endpoint = value.pop("endpoint", None)
    external = value.get("choice") == "unknown" and value.get("external") is True
    if external:
        value.pop("external")
    return value, muted, reference, endpoint, external


def stop_item(code):
    if not isinstance(code, str):
        return None
    if code in PAIRS:
        return PAIRS[code][0]
    if code in CONFLICTS:
        return CONFLICTS[code]
    return next((t for t in ITEMS if code == "pause_" + t), None)


def needs_check(session, choice):
    """Independently verify any possible release or change of permission."""
    if isinstance(choice, str) and (choice in PAIRS or choice in CONFLICTS):
        return True
    if choice == "wait":
        return any(t not in session.disabled for t in session.current_items(session.heard) + session.uncertain())
    return any(choice == "restore_" + t or
               (choice == "pause_" + t and t in session.heard and t not in session.disabled) or
               (choice == "ask_" + t and t not in session.disabled)
               for t in ITEMS)


class Call:
    def __init__(self):
        self.s = Session()
        self.contested_topic = False
        self.preview = None
        self.token = self.rotate()

    def rotate(self):
        self.token = secrets.token_urlsafe(24)
        return self.token

    def begin(self, text):
        self.preview = None
        self.rotate()
        return self.s.prepare(text)

    def propose(self, ticket, first, second, *, endpoints=(None, None), external_veto=False):
        if ticket is None or ticket is not self.s.turn:
            return self.s.hold()
        action = first.get("choice") if isinstance(first, dict) else None
        other = second.get("choice") if isinstance(second, dict) else None
        if external_veto and action in ("ask_glasses", "ask_scarf") and other == "unknown":
            # A disagreement about ownership is not evidence that Joan had
            # an unanswered personal lookup. Do not disturb earlier holds.
            self.s.turn = None
            return self.s.finish(ticket.text, "clarify", "none", False)
        # Preserve the distinction between an unopened question and the
        # last answer that was actually heard. A disputed follow-up across
        # those two topics must not target the older one by default.
        if (self.s.history and self.s.history[-1]["action"] == "review"
                and self.s.history[-1]["target"] != self.s.last_shown()
                and (action, other) in (("ask_glasses", "ask_scarf"), ("ask_scarf", "ask_glasses"))):
            self.contested_topic = True
        if self.contested_topic and (stop_item(action) or stop_item(other)):
            # The last two interpretations pointed to different items. Even
            # two identical subsequent votes cannot settle this by guessing.
            names = {stop_item(action), stop_item(other)} - {None}
            return self.s.protect(ticket, names)
        if action in PAIRS or other in PAIRS:
            # A pair authorizes two distinct operations. Both role assignments
            # and both independently identified endpoints must be present.
            if action not in PAIRS or action != other:
                return self.s.protect(ticket, ITEMS)
            stopped, lookup = PAIRS[action]
            if (endpoints != (lookup, stopped) or not verdict(ticket.text, first, second)
                    or ticket.editions != self.s.editions()
                    or stopped not in self.s.current_items(self.s.heard)
                    or stopped in self.s.conflicts() or not self.s.allowed(stopped)):
                return self.s.protect(ticket, ITEMS)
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
        if not result or ticket.editions != self.s.editions():
            self.s.failed_lookup(ticket, (action, other))
            stops = [t for t in self.s.current_items(self.s.heard) + self.s.uncertain()
                     if t not in self.s.disabled and t in (stop_item(action), stop_item(other))]
            if stops:
                return self.s.protect(ticket, stops)
            if ("wait" in (action, other) and second is not None
                    and ticket.editions == self.s.editions()
                    and verdict(ticket.text, first, {"choice": action})):
                self.s.turn = None
                return self.s.finish(ticket.text, "wait", "none", False)
        if result and ticket.editions == self.s.editions():
            choice, evidence = result
            if choice in CONFLICTS:
                name = CONFLICTS[choice]
                row = self.s.protect(ticket, [name])
                if name in row["blocked"]:
                    row["reply"] = "That differs from the saved answer. I haven't saved a new location."
                return row
            if choice in PAIRS:
                stopped, item = PAIRS[choice]
                self.s.disabled[stopped] = self.s.heard[stopped]
                if not self.s.allowed(item) or item in self.s.conflicts() or item in self.s.disabled:
                    self.s.turn = None
                    return self.s.finish(ticket.text, "pause", stopped, True, evidence)
                self.preview = (ticket, dict(first), dict(second), item)
                return self.s.review(ticket, item, evidence, stopped)
            a, _, t = choice.partition("_")
            if (a == "ask" and self.s.allowed(t) and t not in self.s.disabled
                    and t not in self.s.conflicts()):
                self.preview = (ticket, dict(first), dict(second), t)
                return self.s.review(ticket, t, evidence)
        return self.s.resolve(ticket, first, second)

    def click(self, op, item, token):
        if token != self.token:
            return self.s.hold()
        self.rotate()
        p, self.preview = self.preview, None
        if op in ("resolvePause", "resolveKeep"):
            row = self.s.settle(item, op == "resolvePause")
            if row["checked"] and not row["blocked"]:
                self.contested_topic = False
            return row
        if op == "night":
            self.contested_topic = False
            return self.s.night()
        if op == "decline":
            return self.s.decline()
        if op == "reveal" and p and item == p[3]:
            row = self.s.resolve(*p[:3])
            if row["delivered"]:
                self.contested_topic = False
            return row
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
            first = second = choice = None
            try:
                other_reference = check_endpoint = None
                external_veto = False
                first, muted, reference, first_endpoint, _ = split_output(read(self.s, ticket.text, "primary"))
                verified_mute = muted
                choice = first.get("choice") if isinstance(first, dict) else None
                if (needs_check(self.s, choice)
                        and (choice == "wait" or verdict(ticket.text, first, {"choice": choice}))):
                    second, verified_mute, other_reference, check_endpoint, external_veto = split_output(read(self.s, ticket.text, "check"))
            except (RuntimeError, TimeoutError) as problem:
                # No retries or fallback decisions. Retain existing protections
                # and let the person decide any interrupted stop by button.
                stops = [t for t in self.s.current_items(self.s.heard)
                         if t not in self.s.disabled and stop_item(choice) == t]
                if choice in PAIRS:
                    row = self.s.protect(ticket, ITEMS)
                elif stops:
                    row = self.s.protect(ticket, stops)
                elif (isinstance(problem, InconsistentReading) or self.s.conflicts()
                      or self.s.current_items(self.s.disabled)):
                    self.s.failed_lookup(ticket, (choice,))
                    self.s.turn = None
                    row = self.s.finish(ticket.text, "clarify", "none", False)
                else:
                    raise
                row["reply"] = "I couldn't verify this request. Your previous choices still apply."
                return row, first, None
            row = self.propose(ticket, first, second, endpoints=(first_endpoint, check_endpoint),
                               external_veto=external_veto)
            # Two readings can agree about the topic of a failed lookup.
            # It stays unheard and cannot be used as evidence of delivery.
            if (reference in ITEMS and reference == other_reference
                    and choice == "ask_" + reference and second.get("choice") in ("unknown", "clarify")
                    and row["action"] == "clarify" and row["said"] == ticket.text
                    and ticket.editions == self.s.editions() and self.s.allowed(reference)):
                row["subject"] = self.s.history[-1]["subject"] = reference
            if muted and verified_mute and row["checked"] and row["action"] == "wait":
                row["silent"] = True
                row["reply"] = "This reply is silent. Your answer settings are unchanged."
            return row, first, second
        if op not in ("confirm", "reveal", "night", "decline", "resolvePause", "resolveKeep"):
            raise ValueError("Unknown action.")
        return self.click(op, body.get("item"), self.token), None, None

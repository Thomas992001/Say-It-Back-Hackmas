"""Fictional text with an explicitly selected local or Sprite-only Claude transport."""
import functools
import json
import re
import threading
from .decision import CHOICES
from sayitback import keys, model, gateway

SCOPE = """Classify the speaker's final request in a fictional conversation. Two facts exist: the caller's own glasses location (drawer) and scarf location (chair). Read the entire last turn. Resolve references in history, self-corrections and interruptions. Quoted or withdrawn commands are context only. Return a choice, never a reply. No spoken words can confirm a button.
ask_ITEM includes direct, indirect and hypothetical requests for the location or for what the phone would answer about it, corrected queries, repeats, paraphrases and slower delivery. Choose ask_ITEM even when paused. The phone will report the pause without giving a location.
restore_ITEM is a separate setting change. Only a direct, current instruction to start giving a paused answer again in the future qualifies. A question or hypothetical about what the answer would be now leaves the setting alone.
pause_ITEM contests an already delivered answer or stops its reminders. keep_ITEM explicitly retains a setting or cancels a proposed change, including keeping a pause. wait allows time or cancels a question. unknown covers any other item, owner or unsupported attribute. clarify when the reference is unresolved or a disputed answer has never been heard."""
PROMPTS = {
    "primary": SCOPE + """
Choose the final action and item. For evidence copy a verbatim contiguous suffix of the current utterance THROUGH ITS END including punctuation. Start at the correction or change of mind when present. Use the whole utterance if uncertain. Never excerpt a discarded request.""",
    "check": """Read the transcript independently. Determine the last request and its object. Reinstatement requires explicit present permission to change future behavior. A one-time location query is still a lookup. Never select an abandoned or merely mentioned item. If unclear, clarify.
""" + SCOPE
}
MODEL = "claude-haiku-5-5"
ROOT = "http://sprite.internal/v1/gateway"
RESERVE = 18000
MAX_OUTPUT = 768


@functools.lru_cache(maxsize=2)
def sprite_client(url):
    import anthropic
    transport = anthropic.DefaultHttpxClient(follow_redirects=False, trust_env=False)
    return anthropic.Anthropic(api_key="kept-by-fly", base_url=url, timeout=model.LONGEST_WAIT,
                               max_retries=0, http_client=transport)


def connector():
    if gateway.LIST != ROOT + "/list":
        raise RuntimeError("The internal gateway is unavailable.")
    url = gateway.door("anthropic")
    if (not isinstance(url, str) or ".." in url or
            not re.fullmatch(re.escape(ROOT) + r"/anthropic(?:/[A-Za-z0-9_~-][A-Za-z0-9_.~-]*)?", url)):
        raise RuntimeError("The Anthropic connector is unavailable.")
    return sprite_client(url)


def schema(role):
    fields = {"choice": {"type": "string", "enum": list(CHOICES)}}
    if role == "primary":
        fields["evidence"] = {"type": "string"}
    return {"type": "object", "properties": fields, "required": list(fields),
            "additionalProperties": False}


class Reader:
    """Bound estimated model cost in tenths of a microdollar. No automatic retries."""
    def __init__(self, limit=100000, record=None, *, sprite=False, budget=None):
        self.sprite, self.budget = sprite, budget
        if sprite:
            if budget is None or gateway.LIST != ROOT + "/list":
                raise ValueError("The public reader needs a durable budget and internal gateway.")
        else:
            if gateway.on() or model.BASE != "https://api.anthropic.com" or model.MODEL != MODEL:
                raise ValueError("This rehearsal requires the standard local model setup.")
            key = keys.get("ANTHROPIC_API_KEY")
            if not key:
                raise ValueError("Configure the local Claude account first.")
            self.client = model.client(key, model.BASE)
        self.limit, self.record = limit, record
        self.lock = threading.Lock()
        self.entries = []
        self.halted = False

    def __call__(self, session, text, role):
        if role not in PROMPTS:
            raise ValueError("Unsupported model operation.")
        history = [[r[k] for k in ("said", "action", "target", "delivered")]
                   for r in session.history]
        ctx = dict(history_said_action_item_delivered=history, paused=sorted(session.disabled),
                   heard=list(session.heard), now=text)
        request = dict(model=MODEL, max_tokens=MAX_OUTPUT, system=PROMPTS[role],
                       messages=[dict(role="user", content=json.dumps(ctx, ensure_ascii=False))],
                       output_config={"effort": "low", "format": {"type": "json_schema",
                                                                  "schema": schema(role)}})
        if len(json.dumps(request).encode()) > 9600:
            raise ValueError("Start a new fictional call.")
        client = connector() if self.sprite else self.client
        with self.lock:
            if self.halted:
                raise RuntimeError("Rehearsal allowance reached.")
            if self.budget is not None:
                reservation = self.budget.reserve(role, RESERVE)
                if reservation is None or reservation is False:
                    raise RuntimeError("Rehearsal allowance reached.")
            else:
                if sum(r["units"] for r in self.entries) + RESERVE > self.limit:
                    raise RuntimeError("Rehearsal allowance reached.")
                entry = dict(kind=role, status="reserved", units=RESERVE)
                self.entries.append(entry)
                if self.record:
                    self.record(self.entries)
        try:
            m = client.messages.create(**request)
            usage = m.usage
            if not all(type(n) is int and n > 0 for n in (usage.input_tokens, usage.output_tokens)):
                raise ValueError("Unconfirmed usage.")
            units = usage.input_tokens + 5 * usage.output_tokens
            if (m.stop_reason != "end_turn" or units > RESERVE or usage.output_tokens > MAX_OUTPUT or
                    usage.cache_creation_input_tokens or usage.cache_read_input_tokens):
                raise ValueError("Incomplete reading.")
            texts = [b.text for b in m.content if b.type == "text"]
            if len(texts) != 1 or len(texts[0]) > 2048:
                raise ValueError("Incomplete reading.")
            result = json.loads(texts[0])
            if (not isinstance(result, dict) or set(result) != set(schema(role)["required"])
                    or result["choice"] not in CHOICES or
                    (role == "primary" and not isinstance(result["evidence"], str))):
                raise ValueError("Invalid reading.")
            with self.lock:
                if self.budget is not None:
                    if self.budget.settle(reservation, units) is False:
                        raise RuntimeError("Unable to confirm usage.")
                else:
                    entry.update(status="ok", inp=usage.input_tokens, out=usage.output_tokens, units=units)
                    if self.record:
                        self.record(self.entries)
            return result
        except Exception:
            # Keep the full reservation when completion or cost is unknown.
            # One failed request must not permanently stop all public sessions.
            if not self.sprite:
                with self.lock:
                    self.halted = True
            raise RuntimeError("The request could not be verified.") from None

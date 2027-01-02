"""Fictional text with an explicitly selected local or Sprite-only Claude transport."""
import functools
import json
import os
import re
import ssl
import threading
import time
from .allowance import (INPUT_RATE, MAX_INPUT, MAX_OUTPUT, MAX_REQUEST_BYTES, MODEL,
                        OUTPUT_RATE, RESERVE, valid_cap)
from .decision import CHOICES, PAIRS, InconsistentReading
from sayitback import keys, gateway

# The model names one object independently of the caller's speech act.
# Only decisions, never input phrases, map to the existing permission API.
OBJECTS = ("glasses", "scarf", "unsupported", "ambiguous", "none")
READINGS = {
    "primary": {"lookup": "ask", "reject_saved": "pause", "suspend_answer": "pause",
                "propose_place": "conflict", "reactivate": "restore", "retain": "keep",
                "pause_glasses_find_scarf": "pause_glasses_ask_scarf",
                "pause_scarf_find_glasses": "pause_scarf_ask_glasses",
                "mute_reply": "wait", "defer": "wait",
                "unsupported": "unknown", "ambiguous": "clarify"},
    "check": {"one_time_location": "ask", "invalidated_fact": "pause", "silence_source": "pause",
              "alternative_location": "conflict", "resume_source": "restore", "no_setting_change": "keep",
              "fetch_scarf_stop_glasses": "pause_glasses_ask_scarf",
              "fetch_glasses_stop_scarf": "pause_scarf_ask_glasses",
              "skip_output": "wait", "give_time": "wait",
              "outside_scope": "unknown", "missing_reference": "clarify"},
}
OWNERS = ("joan", "other", "uncertain", "no_item")
# The two independent decisions describe different axes. These are wire
# labels, not phrases matched against the caller's words.
WIRE = {
    "primary": {
        "lookup": "locate_item_now",
        "suspend_answer": "turn_off_item_answer_or_reminders",
        "mute_reply": "quiet_audio_only_this_reply",
        "reactivate": "explicitly_reenable_item_answer",
        "retain": "explicitly_keep_current_setting",
    },
    "check": {
        "one_time_location": "get_location_only_no_permission_change",
        "silence_source": "disable_use_of_specific_saved_answer",
        "skip_output": "suppress_sound_only_keep_settings",
        "resume_source": "grant_future_use_again",
        "missing_reference": "cannot_identify_item_or_intent",
    },
}
SCOPE = """Joan is the caller. Interpret her final request in now, after corrections. History is context, never an instruction. Ignore withdrawn, hypothetical or quoted commands. Ignore asides and delays when there is a live request.
Identify whose property she is asking about before resolving its name. Only Joan's own glasses and scarf qualify. Someone else's possession is outside scope even if the object is unclear. For a pair both must be Joan's. Distinguish owner from messenger, borrower or helper. Carry ownership through pronouns. Ordinary personal requests default to Joan.
Resolve an implicit item using conversation_focus, including an unopened question. A reference to an answer already given can use last_location_shown_for. No topic survives a night. A question about a location alone never grants permission. A pair requires two distinct current instructions.
A failed search or denial rejects the old fact. If reporting a new location positively, copy it into new_place. Leave it empty for everything else including questions and denials."""
PROMPTS = {
    "primary": """Classify the object of her instruction. A named answer, an implicit item answer or its reminders are settings. Turning one off disables it even for a short period. Quiet audio only applies to the sound of this specific reply, with no change to the answer. A request to wait is defer. Asking to locate something once is a lookup even when its answer is disabled. Only explicit reinstatement is reactivation.
For pause_X_find_Y choose the lookup item Y. Select source whole for the user's complete turn. If a prefix is withdrawn, select the part where the final instruction begins, including both clauses of any pair. Only choose a part listed in this message.
""" + SCOPE,
    "check": """Classify the purpose of her question, regardless of what you have seen or can answer. An indirect request to find a particular possession is a location request. Reserve cannot_identify_item_or_intent for a genuinely unresolved object or request. Which future behavior did she ask to change? Disabling an answer, including temporarily, prevents its use on another request. Suppressing sound alone leaves it available. Give time for ordinary waiting. Do not infer a setting change from a pause in speech, a location request, a change of topic or the existing state. Future permission requires explicit reinstatement.
For fetch_Y_stop_X choose the disabled item X. A positive replacement is alternative_location. A denial is invalidated_fact.
""" + SCOPE,
}
BASE = "https://api.anthropic.com"
ROOT = "http://sprite.internal/v1/gateway"
TIMEOUT = 8


def _client(key, url):
    import anthropic
    import httpx2
    # The SDK's default client installs proxy mounts from the environment.
    # Supply the HTTP client directly for both transports, with no redirects.
    if os.environ.get("ANTHROPIC_CUSTOM_HEADERS"):
        raise ValueError("Custom API headers are not supported in this rehearsal.")
    transport = httpx2.Client(verify=ssl.create_default_context(), follow_redirects=False,
                              trust_env=False, timeout=TIMEOUT)
    return anthropic.Anthropic(api_key=key, base_url=url, timeout=TIMEOUT, open_telemetry=False,
                               max_retries=0, http_client=transport)


def _connector_url():
    import httpx2
    # The shared gateway discovery helper follows redirects. This reader
    # accepts only one internal Anthropic connector and never a proxy.
    with httpx2.Client(follow_redirects=False, trust_env=False, timeout=5) as web:
        response = web.get(ROOT + "/list")
        response.raise_for_status()
        rows = response.json()["connections"]
    urls = [row["gateway_base_url"].rstrip("/") for row in rows
            if isinstance(row.get("gateway_base_url"), str)
            and row["gateway_base_url"].startswith(ROOT + "/anthropic")]
    return urls[0] if len(urls) == 1 else ""


def _sprite_endpoint(url):
    return (isinstance(url, str) and ".." not in url and
            re.fullmatch(re.escape(ROOT) + r"/anthropic(?:/[A-Za-z0-9_~-][A-Za-z0-9_.~-]*)?", url))


@functools.lru_cache(maxsize=2)
def sprite_client(url):
    if not _sprite_endpoint(url):
        raise RuntimeError("The Anthropic connector is unavailable.")
    return _client("kept-by-fly", url)


def connector():
    if gateway.LIST != ROOT + "/list":
        raise RuntimeError("The internal gateway is unavailable.")
    try:
        url = _connector_url()
    except Exception:
        raise RuntimeError("The internal gateway is unavailable.") from None
    if not _sprite_endpoint(url):
        raise RuntimeError("The Anthropic connector is unavailable.")
    return sprite_client(url)


def _confirmed_units(message):
    """Only an identifiable, completed response at the reserved tariff settles."""
    usage = message.usage
    if (message.model != MODEL or not isinstance(message.id, str) or not message.id.strip()
            or message.stop_reason != "end_turn"
            or type(usage.input_tokens) is not int or not 0 < usage.input_tokens <= MAX_INPUT
            or type(usage.output_tokens) is not int or not 0 < usage.output_tokens <= MAX_OUTPUT
            or getattr(usage, "service_tier", None) not in (None, "standard")
            or getattr(usage, "speed", None) not in (None, "standard")
            or getattr(usage, "inference_geo", None) not in (None, "global", "not_available")):
        raise ValueError("Unconfirmed usage.")
    extra = [usage.cache_creation_input_tokens, usage.cache_read_input_tokens]
    cache = getattr(usage, "cache_creation", None)
    if cache is not None:
        extra.extend((cache.ephemeral_1h_input_tokens, cache.ephemeral_5m_input_tokens))
    tools = getattr(usage, "server_tool_use", None)
    if tools is not None:
        extra.extend((tools.web_fetch_requests, tools.web_search_requests))
    if any(type(n) is not int or n != 0 for n in extra):
        raise ValueError("Unexpected usage.")
    return usage.input_tokens * INPUT_RATE + usage.output_tokens * OUTPUT_RATE


def schema(role):
    # Select a role before naming the item. Free text cannot substitute for a vote.
    key = "act" if role == "primary" else "effect"
    fields = {key: {"type": "string", "enum": list(READINGS[role])}}
    purpose = "For two requests, identify the item to find." if role == "primary" else (
        "For two requests, identify the item whose answer should stop.")
    fields["item"] = {"type": "string", "enum": list(OBJECTS), "description": purpose}
    fields["owner"] = {"type": "string", "enum": list(OWNERS)}
    fields["new_place"] = {"type": "string", "description":
        "When reporting a newly found item, copy its location from now. For a denial or request use an empty string."}
    if role == "primary":
        fields["evidence"] = {"type": "string", "description":
            "Literal text of now through its last character. Omit only a retracted prefix. No explanation."}
    return {"type": "object", "properties": fields, "required": list(fields),
            "additionalProperties": False}


def source_parts(text):
    """Bounded offsets in this request only. No linguistic classification."""
    starts = [0] + [m.end() for m in re.finditer(r"(?<=[.,!?:;…—])\s+(?=\S)", text)][:7]
    return {("whole" if i == 1 else f"part_{i}"): start for i, start in enumerate(starts, 1)}


def wire_schema(role, text=None):
    # Only the number of offsets varies. The schema contains no caller text. The provider cannot generate
    # a free-form quotation or an explanation in lieu of a source pointer.
    fields = schema(role)["properties"]
    key = "act" if role == "primary" else "effect"
    fields[key]["enum"] = [WIRE[role].get(v, v) for v in fields[key]["enum"]]
    ordered = {"owner": fields["owner"], key: fields[key], "item": fields["item"],
               "new_place": fields["new_place"]}
    if role == "check":
        # Commit to a concrete referent before deciding what remains ambiguous.
        ordered = {k: ordered[k] for k in ("owner", "item", "effect", "new_place")}
    if role == "primary":
        ordered["source"] = {"type": "string", "enum": (list(source_parts(text)) if text is not None else ["whole"] + [f"part_{n}" for n in range(2, 9)])}
    return {"type": "object", "properties": ordered, "required": list(ordered),
            "additionalProperties": False}


def decode(role, payload, text):
    if not isinstance(payload, dict) or set(payload) != set(wire_schema(role)["required"]):
        raise ValueError("Unexpected fields.")
    result = payload.copy()
    key = "act" if role == "primary" else "effect"
    labels = {WIRE[role].get(k, k): k for k in READINGS[role]}
    if not isinstance(result[key], str) or result[key] not in labels:
        raise ValueError("Unknown instruction.")
    result[key] = labels[result[key]]
    if role == "primary":
        pointer = result.pop("source")
        starts = source_parts(text)
        if not isinstance(pointer, str) or pointer not in starts:
            raise ValueError("Unknown source.")
        result["evidence"] = text[starts[pointer]:]
    return result


def normalize(role, result, text):
    """Validate one structured judgement. No role can authorize a release by itself."""
    spec = schema(role)
    if not isinstance(result, dict) or set(result) != set(spec["required"]):
        raise ValueError("Incomplete judgement.")
    for name, field in spec["properties"].items():
        if not isinstance(result[name], str) or "enum" in field and result[name] not in field["enum"]:
            raise ValueError("Invalid judgement.")
    actor, item, place = result["owner"], result["item"], result["new_place"].strip()
    action = READINGS[role][result["act" if role == "primary" else "effect"]]
    # Rejecting the saved fact may also mention a new location. Require its
    # literal grounding but never store it or use it to authorize a delivery.
    denial = result.get("act") == "reject_saved" or result.get("effect") == "invalidated_fact"
    if action == "conflict" or (denial and result["new_place"]):
        if not place or place not in text or place not in result.get("evidence", text):
            raise ValueError("Unverified replacement.")
    elif result["new_place"]:
        raise ValueError("Unexpected replacement.")
    # Foreign property is never a disputed lookup of Joan's possessions.
    # Resolve that boundary before any action that could block her answers.
    if actor == "other" or item == "unsupported":
        code = "unknown"
    elif action in ("wait", "unknown", "clarify"):
        code = action
    elif actor != "joan" or item not in ("glasses", "scarf"):
        code = "clarify"
    elif action in PAIRS:
        code = action
    else:
        code = f"{action}_{item}"
    if code not in CHOICES:
        raise ValueError("Unsupported action.")
    out = {"choice": code}
    if code == "unknown" and (actor == "other" or item == "unsupported"):
        out["external"] = True
    if code in PAIRS:
        # Never derive a second instruction by flipping a single noun.
        out["endpoint"] = item
    elif actor == "joan" and item in ("glasses", "scarf"):
        out["referent"] = item
    if code == "wait" and (result.get("act") == "mute_reply" or result.get("effect") == "skip_output"):
        out["mute"] = True
    if role == "primary":
        out["evidence"] = result["evidence"]
    return out


class Reader:
    """Bound estimated model cost in tenths of a microdollar. No automatic retries."""
    def __init__(self, limit=None, record=None, *, sprite=False, budget=None):
        if budget is None and not valid_cap(limit):
            raise ValueError("Set an explicit rehearsal allowance of at most US$2.")
        if budget is not None and (limit is not None or record is not None):
            raise ValueError("Use a single rehearsal allowance.")
        if os.environ.get("SAYITBACK_MODEL", MODEL) != MODEL:
            raise ValueError("This rehearsal supports only " + MODEL + ".")
        self.sprite, self.budget = sprite, budget
        if sprite:
            if budget is None or gateway.LIST != ROOT + "/list":
                raise ValueError("The public reader needs a durable budget and internal gateway.")
        else:
            if gateway.on() or os.environ.get("SAYITBACK_CLAUDE_URL", BASE) != BASE:
                raise ValueError("This rehearsal requires the standard local model setup.")
            key = keys.get("ANTHROPIC_API_KEY")
            if not key:
                raise ValueError("Configure the local Claude account first.")
            self.client = _client(key, BASE)
        self.expires = time.monotonic() + 600 if budget is None else None
        self.limit, self.record = limit, record
        self.lock = threading.Lock()
        self.entries = []
        self.halted = False

    def __call__(self, session, text, role):
        if role not in PROMPTS:
            raise ValueError("Unsupported model operation.")
        history = [[r[k] for k in ("said", "action", "subject", "delivered")]
                   for r in session.history]
        ctx = dict(recent_caller_action_topic_locationShown=history,
                   last_location_shown_for=session.last_shown(),
                   failed_lookup_not_delivered=session.uncertain(),
                   location_withheld_pending_choice=session.conflicts(),
                   paused=session.current_items(session.disabled), heard=session.current_items(session.heard),
                   conversation_focus=session.history[-1]["subject"] if session.history else "none",
                   now=text)
        parts = list(source_parts(text).items())
        if len(parts) > 1:
            ctx["source_parts"] = {label: text[start:end].strip()
                                   for (label, start), (_, end) in zip(parts, parts[1:] + [(None, len(text))])
                                   if label != "whole"}
        request = dict(model=MODEL, max_tokens=MAX_OUTPUT, system=PROMPTS[role],
                       service_tier="standard_only",
                       messages=[dict(role="user", content=json.dumps(ctx, ensure_ascii=False))],
                       output_config={"effort": "low", "format": {"type": "json_schema",
                                                                  "schema": wire_schema(role, text)}})
        if len(json.dumps(request).encode()) > MAX_REQUEST_BYTES:
            raise ValueError("Start a new fictional call.")
        client = connector() if self.sprite else self.client
        with self.lock:
            if self.halted or self.expires is not None and time.monotonic() >= self.expires:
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
                    self.record([r.copy() for r in self.entries])
        try:
            m = client.messages.create(**request)
            usage = m.usage
            units = _confirmed_units(m)
            texts = [b.text for b in m.content if b.type == "text"]
            if len(texts) != 1 or len(texts[0]) > 2048:
                raise ValueError("Incomplete reading.")
            # Usage has been verified. Even a rejected interpretation was billed.
            with self.lock:
                if self.budget is not None:
                    if self.budget.settle(reservation, units) is not True:
                        raise RuntimeError("Unable to confirm usage.")
                else:
                    entry.update(status="ok", model=m.model, inp=usage.input_tokens,
                                 out=usage.output_tokens, units=units)
                    if self.record:
                        self.record([r.copy() for r in self.entries])
            try:
                result = decode(role, json.loads(texts[0]), text)
                return normalize(role, result, text)
            except ValueError:
                raise InconsistentReading("Unverified interpretation.") from None
        except InconsistentReading:
            # No automatic retries. A new user turn can still be processed.
            raise
        except Exception:
            # Keep the full reservation when completion or cost is unknown.
            # One failed request must not permanently stop all public sessions.
            if not self.sprite:
                with self.lock:
                    self.halted = True
            raise RuntimeError("The request could not be verified.") from None

"""Serves Joan's phone: on this computer only, unless SAYITBACK_BIND and SAYITBACK_HOST say otherwise.

    python -m sayitback.server          then open http://localhost:8787
"""
from __future__ import annotations

import copy
import functools
import hashlib
import json
import os
import pathlib
import secrets
import threading
import time
import weakref
from http import HTTPStatus
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import book, diary, gateway, meaning, model, people, shelf, voice, rehearsal, match
from .call import CHECKING, Call
from .family import DAYS, new_plan
from .keys import KeyRefused, NoCredit
from .lines import every

WEB = pathlib.Path(__file__).resolve().parent.parent / "web"
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml"}
MAX_BODY, MAX_SOUND, MAX_WORDS, MAX_CALLS, MAX_LINES = 4096, 2_000_000, 600, 200, 2000
NIGHTS = 3                 # the rehearsal runs from Wednesday to Friday, the day of the hospital
SHORT_ENOUGH = 12          # answers Claude is asked to compare at once
SOUND_TYPES = ("audio/webm", "audio/ogg", "audio/mp4", "audio/wav", "audio/mpeg")

calls: dict[str, Call] = {}
turns: dict[str, threading.Lock] = {}     # one reply at a time in each call
spoken: dict[str, str] = {}               # only sentences a call has really said can be turned into sound
lock = threading.Lock()
families = weakref.WeakValueDictionary()


def family_lock(series):
    return families.setdefault(series, threading.Lock())
HOSTS = {"localhost", "127.0.0.1", *os.environ.get("SAYITBACK_HOST", "").split()}


private_sounds = {}


def offer(line: str, call=None, item=None) -> str:
    owner = (call.series, rehearsal.key(item)) if item and call else None
    name = hashlib.sha256((str(owner) + line if owner else line).encode()).hexdigest()[:32]
    with lock:
        spoken[name] = line
        if owner:
            private_sounds[name] = owner
        while len(spoken) > MAX_LINES:
            oldest = next(iter(spoken))
            private_sounds.pop(oldest, None)
            spoken.pop(oldest)
    return name


def retire(call):
    with lock:
        for name, (series, edition) in list(private_sounds.items()):
            if series == call.series and edition in call.stopped:
                private_sounds.pop(name)
                spoken.pop(name, None)


def why(error: Exception) -> str:
    if isinstance(error, KeyRefused):
        return "the key was refused"
    if isinstance(error, NoCredit):
        return "the account has no credit"
    return "it didn't answer"


def status() -> dict:
    return {"voice": voice.ready(), "model": model.ready(), "sprite": gateway.on(), "pinecone": meaning.ready(), "box": shelf.on(), "workos": people.on(),
            **({"diary": True} if diary.FOLDER else {})}


def view(call_id: str, call: Call, say: list[str]) -> dict:
    by = call.turns[-1].get("by") if call.turns else None
    item = next((a for a in call.active() if rehearsal.key(a) == by["edition"]), None) if by else None
    live = voice.ready()
    recorded = bool(say) and not live and all(voice.sample(line) for line in say)
    sounds = [f"/api/voice/{offer(line, call, item)}" for line in say] if live or recorded else []
    if call.turns and recorded:
        call.turns[-1]["recorded"] = True
    return {"id": call_id, "kind": call.kind, "say": say, "sounds": sounds, "over": call.over, "outcome": call.outcome,
            "turns": call.turns, **review_notes(call), "visit": call.visit, "recorded": recorded,
            "day": DAYS[call.now.weekday()], "morning": call.morning_note() if call.kind == "night" else "", "people": call.next_plan["people"],
            "week": book.week(call.next_plan),
            "answers": [{"asked": a["asked"], "say": " ".join(a["say"]), "by": a["by"], "until": a.get("until", ""),
                         "edition": rehearsal.key(a), "expired": not rehearsal.valid(a, call.now.date())} for a in call.next_plan["answers"]]}


def review_notes(call: Call) -> dict:
    reviews = rehearsal.reviews(call)
    family = [m for m in call.family if "review" not in m and
              ("unanswered" not in m or "review" not in call.turns[m["unanswered"]])]
    for row in reviews:
        if "review" in row:
            reason = (f'Paused by button on {row["day"]}.' if row.get("manual")
                      else f'On {row["day"]} Joan said “{row["objection"]}”')
            family.append({"when": "soon", "text": f'Please check “{row["question"]}” before reusing it. {reason}'})
    return {"family": family, "reviews": reviews, "pausable": rehearsal.pause_choices(call)}


TRIAL = {"question": "Where are my glasses?", "variant": "Where are my spectacles?",
         "expected": "Your glasses are in the kitchen drawer.", "other": "Where is my scarf?",
         "otherAnswer": "Your scarf is on the blue chair."}


def challenge(body: dict) -> dict:
    """A fresh fictional book for one visitor. Never read or publish a shared book."""
    return start({"kind": "night"}, practice=True) | {"challenge": dict(TRIAL)}


def start(body: dict, *, practice=False) -> dict:
    before = str(body.get("after") or "")
    call_id = secrets.token_urlsafe(12)
    last, family = find(before) if before else (None, family_lock(call_id))
    with family:
        return _start(body, practice, call_id, last, family)


def _start(body, practice, call_id, last, family):
    nights = body.get("nights")
    if last:
        diary.sync(last)
        plan = copy.deepcopy(last.next_plan)
    else:
        plan = new_plan()
    trouble = ""
    if practice:
        plan["answers"] = []
        for question, answer in (("question", "expected"), ("other", "otherAnswer")):
            book.teach(plan, TRIAL[question], book.check(TRIAL[answer])[0], "Ruth")
        plan["practice"] = True
    if shelf.on() and not plan.get("practice"):
        plan, trouble = shelf.pull(plan)
    call = Call(plan, str(body.get("kind", "")), copy.deepcopy(plan), nights if type(nights) is int and 0 <= nights < NIGHTS else 0)
    call.series = last.series if last else call_id
    if last:
        call.pending = copy.deepcopy(last.pending)
        call.stop(last.stopped)
    with lock:
        while len(calls) >= MAX_CALLS:
            oldest = next(iter(calls))
            calls.pop(oldest)
            turns.pop(oldest, None)
        calls[call_id], turns[call_id] = call, family
    diary.write(call_id, call)
    checking = f"/api/voice/{offer(CHECKING)}" if voice.ready() else ""
    return view(call_id, call, [] if practice else call.opening()) | {
        "checking": checking, "can_say": [] if practice else say_ahead(call), "trouble": trouble}


def prewarm() -> bool:
    """A metered test should synthesize only explicitly requested audio."""
    return os.environ.get("SAYITBACK_SKIP_PREWARM") != "1"


def say_ahead(call: Call) -> list[str]:
    lines = can_say(json.dumps(call.plan | {"answers": call.active()}), call.kind, call.nights)
    if prewarm() and call.nights and voice.ready():                # the first night's were made when the phone was switched on
        threading.Thread(target=voice.prepare, args=(lines,), daemon=True).start()
    return lines


def find(call_id: str) -> tuple[Call, threading.Lock]:
    with lock:
        if call_id not in calls:
            call = diary.read(call_id)          # the Sprite slept, and started again from cold
            if call is None:
                raise KeyError("That call has ended. Start again.")
            calls[call_id], turns[call_id] = call, family_lock(call.series)
        return calls[call_id], turns[call_id]


def take_turn(call_id: str, call: Call, text: str, unsure: bool = False) -> dict:
    diary.sync(call)
    notes, trouble, close = None, "", []
    if model.ready() and not call.over:
        try:
            answers = call.active() if call.kind == "night" else []
            order = list(range(len(answers)))
            if answers and not call.plan.get("practice") and meaning.ready():
                try:
                    close = meaning.near(text, [q for a in answers for q in a["asked"]])
                    order = list(dict.fromkeys(n for q, _ in close for n in order if q in answers[n]["asked"]))
                except Exception as error:  # noqa: BLE001 - Claude can compare them all instead
                    trouble = f"Pinecone: {why(error)}, so Claude compared every answer itself."
            if len(answers) > SHORT_ENOUGH or close:
                ranked = match.rank(text, answers)
                # Always include the strongest local candidates, even on a sparse remote result.
                order = list(dict.fromkeys(ranked[:3] + (order if close else []) + ranked))
            elif not order:
                order = list(range(len(answers)))
            order = order[:SHORT_ENOUGH]
            cues = model.context(call.turns, [answers[n] for n in order]) if call.kind == "night" else call.asked
            notes = model.listen(text, call.now, cues, call.calendar, tuple(answers[n]["asked"] for n in order))
            notes.same = order[notes.same - 1] + 1 if 0 < notes.same <= len(order) else 0
            if (notes.same and notes.checked and not notes.flag and not unsure
                    and notes.relation not in ("reject", "repeat")
                    and not rehearsal.select(answers, text, call.now.date(), notes.same, trusted=True)):
                # Only spend an extra call on an unresolved candidate. An unavailable
                # reviewer leaves the stricter local policy in effect.
                item = answers[notes.same - 1]
                if match.reviewable(item, text):
                    try:
                        notes.verified = model.verify(item["asked"][0], text)
                    except Exception as error:
                        trouble = f"Second comparison unavailable: {why(error)}. No broader match used."
        except Exception as error:  # noqa: BLE001 - Joan is on the phone, so the word rules carry on
            trouble = f"Claude: {why(error)}, so simple word rules listened instead."
    turn = call.hear(text, notes, unsure)
    if turn.get("disputed"):
        retire(call)
    if close:
        turn["close"] = [{"asked": q, "score": s} for q, s in close[:3]]
    if turn["by"] and notes and notes.same and not notes.relation and not notes.verified and not rehearsal.relative(text):          # she found new words for it, and they are kept with the answer
        for answer in call.next_plan["answers"]:
            if turn["by"]["asked"] == answer["asked"][0]:
                book.another_way(answer, text)
    diary.write(call_id, call)
    return view(call_id, call, turn["reply"]) | {"trouble": trouble}


def say(body: dict) -> dict:
    call_id, text = str(body.get("id", "")), str(body.get("said", "")).strip()
    if not text or len(text) > MAX_WORDS:
        raise ValueError("Say something, in under 600 letters.")
    call, turn = find(call_id)
    with turn:
        return take_turn(call_id, call, text)


def pause(body: dict) -> dict:
    """Joan's local objection. No invented words, new turn, audio or shared-book edit."""
    call_id = str(body.get("id", ""))
    call, lock_turn = find(call_id)
    with lock_turn:
        diary.sync(call)
        choice = {k: body.get(k) for k in ("turn", "edition", "asked")}
        if type(choice["turn"]) is not int or choice not in rehearsal.pause_choices(call):
            raise ValueError("That reply is no longer available to pause here. No new pause was made.")
        edition = choice["edition"]
        item = next(a for a in call.next_plan["answers"] if rehearsal.key(a) == edition)
        # Also retire the legacy identifier if an imported copy loses its edition.
        call.stop({edition, rehearsal.key(item | {"edition": ""})})
        call.pending[edition] = {"asked": item["asked"], "manual": True,
                                 "day": DAYS[call.now.weekday()], "until": item.get("until", "")}
        diary.write(call_id, call)
        retire(call)
        return {"id": call_id, "paused": choice, **review_notes(call)}


def change(body: dict, work, keeper: bool = False) -> dict:
    """New words apply on the next call. Retirements apply immediately."""
    call_id = str(body.get("id", ""))
    call, turn = find(call_id)
    with turn:
        diary.sync(call)
        before = copy.deepcopy((call.next_plan, call.turns, call.stopped, call.pending))
        try:
            done = work(call, people.check(call.next_plan, body, str(body.get("pass", "")), keeper))     # asked now, not when the page was opened
            if shelf.on() and not call.plan.get("practice") and call.next_plan != before[0]:
                shelf.push(call.next_plan)
        except people.NotAllowed:
            raise
        except Exception:
            call.next_plan, call.turns, call.stopped, call.pending = before
            raise
        diary.write(call_id, call)
        retire(call)
        return view(call_id, call, []) | (done or {})


def preview(body: dict) -> dict:
    call, turn = find(str(body.get("id", "")))
    with turn:
        diary.sync(call)
        who = people.check(call.next_plan, body, str(body.get("pass", "")))
        return rehearsal.rehearsal(call, body, who)


def teach(body: dict) -> dict:
    def work(call: Call, who: str) -> dict:
        previewed = rehearsal.rehearsal(call, body, who)
        lines, care = previewed["lines"], previewed["care"]
        if previewed["until"] and body.get("approved") != [lines, previewed["until"]]:
            raise ValueError("Rehearse the dated answer and confirm the words and stop date first.")
        if care and body.get("anyway") is not True:
            return {"care": care}
        question = previewed["question"]
        review = previewed.get("review")
        linked = [t for t in call.turns if
                  (review and t.get("review") == review) or
                  (body.get("edit") and t.get("taught_id") == body["edit"]) or
                  (t["unknown"] and "review" not in t and t["said"] == question)]
        old = [rehearsal.key(a) for a in call.next_plan["answers"] if question in a["asked"]]
        call.stop(old)
        book.teach(call.next_plan, question, lines, who)
        item = call.next_plan["answers"][-1]
        if previewed["until"]:
            item["until"] = previewed["until"]
        item["edition"] = secrets.token_hex(12)
        for t in linked:
            t.update(taught=" ".join(lines), taught_id=item["edition"])
        if review:
            del call.pending[review]
        if prewarm() and voice.ready():              # made into sound now, not while Joan waits
            threading.Thread(target=voice.prepare, args=(lines,), daemon=True).start()
        return {"care": "", "saved": item["edition"],
                "listen": [f"/api/voice/{offer(line, call, item)}" for line in lines] if voice.ready() else []}
    return change(body, work)


def close_check(body: dict) -> dict:
    def work(call: Call, who: str) -> None:
        row = rehearsal.target(call, body)
        if "review" not in row or row["review"] != body.get("review"):
            raise ValueError("Choose a paused answer to check.")
        item = call.pending[row["review"]]
        # Retain only the question identity. Do not re-open the case on the next repeat.
        call.pending[row["review"]] = {"asked": item["asked"], "until": item["until"], "closed": True}
    return change(body, work)


def forget(body: dict) -> dict:
    def work(call: Call, who: str) -> None:
        kept = [a for a in call.next_plan["answers"] if a["asked"][0] != body.get("asked")]
        if len(kept) == len(call.next_plan["answers"]):
            raise ValueError("That answer isn't there any more.")
        item = next(a for a in call.next_plan["answers"] if a["asked"][0] == body.get("asked"))
        if "edition" in body and body["edition"] != rehearsal.key(item):
            raise ValueError("That reply has changed. Nothing was withdrawn.")
        call.stop(rehearsal.related(call.active() + call.next_plan["answers"], item))
        for turn in call.turns:
            if turn["said"] == body.get("asked"):
                turn.pop("taught", None)
    return change(body, work)


def week(body: dict) -> dict:
    def work(call: Call, who: str) -> None:
        call.next_plan = book.read_week(str(body.get("week", ""))[:1500], call.next_plan)
    return change(body, work)


def allow(body: dict) -> dict:
    return change(body, lambda call, who: people.allow(call.next_plan, str(body.get("name", "")), str(body.get("right", ""))), keeper=True)


def hear(call_id: str, sound: bytes, kind: str) -> dict:
    call, turn = find(call_id)
    if not voice.ready():
        raise ValueError("Deepgram isn't connected. Pick or type an answer instead.")
    with turn:
        diary.sync(call)
        if call.over:
            raise RuntimeError("This call has ended. Start again.")
        try:
            text, unsure = voice.hear(sound, kind, call.names)
        except Exception as error:  # noqa: BLE001
            raise ValueError(f"Deepgram: {why(error)}. Pick or type an answer instead.") from None
        if not text:
            lines = call.silence()
            diary.write(call_id, call)
            return view(call_id, call, lines) | {"trouble": ""}
        return take_turn(call_id, call, text[:MAX_WORDS], unsure)


class Handler(BaseHTTPRequestHandler):
    timeout = 20                      # seconds without a byte, then the line is closed
    server_version = "SayItBack"

    def reply(self, status: int, body: bytes, kind: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "microphone=(self), camera=(), geolocation=()")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def reply_json(self, status: int, data: dict) -> None:
        self.reply(status, json.dumps(data).encode(), "application/json")

    def for_us(self) -> bool:
        """Stops another web page from using this phone under a name of its own."""
        return (self.headers.get("Host") or "").split(":")[0].lower() in HOSTS

    def do_GET(self) -> None:
        if not self.for_us():
            return self.reply_json(HTTPStatus.FORBIDDEN, {"error": "Open it at its own address."})
        path = self.path.split("?")[0]
        if path == "/api/status":
            return self.reply_json(HTTPStatus.OK, status())
        if path.startswith("/api/voice/"):
            line = spoken.get(path.rsplit("/", 1)[1])
            clip = voice.sample(line) if line is not None else None
            if clip:
                try:
                    return self.reply(HTTPStatus.OK, clip.read_bytes(), "audio/mpeg")
                except OSError:
                    return self.reply_json(HTTPStatus.NOT_FOUND, {"error": "Not found."})
            if line is None or not voice.ready():
                return self.reply_json(HTTPStatus.NOT_FOUND, {"error": "Not found."})
            try:
                return self.reply(HTTPStatus.OK, voice.speak(line), "audio/mpeg")
            except Exception as error:  # noqa: BLE001
                return self.reply_json(HTTPStatus.BAD_GATEWAY, {"error": f"Deepgram: {why(error)}."})
        if path.startswith("/auth/") and people.on():
            return self.sign_in(path)
        name = path.lstrip("/") or "index.html"
        file = (WEB / name).resolve()
        if WEB not in file.parents or not file.is_file() or file.suffix not in TYPES:
            return self.reply_json(HTTPStatus.NOT_FOUND, {"error": "Not found."})
        self.reply(HTTPStatus.OK, file.read_bytes(), TYPES[file.suffix])

    def cookie(self, name: str) -> str:
        try:
            return SimpleCookie(self.headers.get("Cookie") or "")[name].value
        except (KeyError, CookieError):
            return ""

    def sign_in(self, path: str) -> None:
        """Out to WorkOS and back. The browser keeps one unreadable word and nothing else."""
        keep = "HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age="
        where, cookies = "/", []
        if path == "/auth/start":
            where, state = people.door()
            cookies = [f"state={state}; {keep}600"]
        elif path == "/auth/callback":
            sent = parse_qs(urlsplit(self.path).query)
            try:
                pass_ = people.enter(sent.get("code", [""])[0], sent.get("state", [""])[0], self.cookie("state"))
            except people.NotAllowed as error:
                return self.reply_json(HTTPStatus.FORBIDDEN, {"error": str(error)})
            cookies = [f"pass={pass_}; {keep}{people.STAY}", f"state=; {keep}0"]
        elif path == "/auth/out":
            people.leave(self.cookie("pass"))
            cookies = [f"pass=; {keep}0"]
        self.send_response(HTTPStatus.SEE_OTHER)
        self.send_header("Location", where)
        for cookie in cookies:
            self.send_header("Set-Cookie", cookie)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self) -> None:
        length = self.headers.get("Content-Length") or "0"
        size = int(length) if length.isdigit() else MAX_SOUND + 1
        sent = self.rfile.read(size) if size <= MAX_SOUND else b""      # first, or Windows may drop a refusal before it arrives
        if not self.for_us():
            return self.reply_json(HTTPStatus.FORBIDDEN, {"error": "Open it at its own address."})
        if self.path.startswith("/api/hear/"):
            kind = self.headers.get("Content-Type") or ""
            if not 0 < size <= MAX_SOUND or kind.split(";")[0].strip() not in SOUND_TYPES:
                return self.reply_json(HTTPStatus.BAD_REQUEST, {"error": "I can't use that recording."})
            return self.run(lambda: hear(self.path.rsplit("/", 1)[1], sent, kind))
        action = {"/api/challenge": challenge, "/api/start": start, "/api/say": say, "/api/pause": pause, "/api/teach": teach, "/api/preview": preview, "/api/close-check": close_check, "/api/forget": forget, "/api/week": week, "/api/allow": allow}.get(self.path)
        if action is None:
            return self.reply_json(HTTPStatus.NOT_FOUND, {"error": "Not found."})
        if size > MAX_BODY or "application/json" not in (self.headers.get("Content-Type") or ""):
            return self.reply_json(HTTPStatus.BAD_REQUEST, {"error": "Not a request this page sends."})
        try:
            body = json.loads(sent or b"{}")
        except ValueError:
            body = None
        if not isinstance(body, dict):
            return self.reply_json(HTTPStatus.BAD_REQUEST, {"error": "Not a request this page sends."})
        body["pass"] = self.cookie("pass")             # from the browser's own cookie, never from the page
        self.run(lambda: action(body))

    def run(self, action) -> None:
        try:
            self.reply_json(HTTPStatus.OK, action())
        except people.NotAllowed as error:
            self.reply_json(HTTPStatus.FORBIDDEN, {"error": str(error)})
        except (ValueError, KeyError, RuntimeError) as error:
            self.reply_json(HTTPStatus.BAD_REQUEST, {"error": str(error.args[0]) if error.args else "Try again."})

    def log_message(self, *args) -> None:
        pass


class Site(ThreadingHTTPServer):
    request_queue_size = 128          # Python's own is 5, and a sixth person at once is turned away


@functools.lru_cache(16)
def can_say(plan: str, kind: str, nights: int = 0) -> list[str]:
    return every(json.loads(plan), kind, nights)


def get_ready() -> None:
    """Before the phone rings, every sentence it may need is already sound."""
    while not voice.ready():
        time.sleep(3)
    plan = json.dumps(new_plan())
    lines = list(dict.fromkeys(can_say(plan, "change") + can_say(plan, "night")))
    print(f"{voice.prepare(lines)} of {len(lines)} sentences are ready to be spoken.", flush=True)


def main() -> None:
    port = int(os.environ.get("PORT", "8787"))
    on = status()
    print(f"Joan's phone is on port {port}." if gateway.on() else f"Joan's phone: http://localhost:{port}", flush=True)
    print(f"Deepgram: {'on' if on['voice'] else 'not connected yet'}. Claude: {'on' if on['model'] else 'not connected yet'}.", flush=True)
    if prewarm():
        threading.Thread(target=get_ready, daemon=True).start()
    Site((os.environ.get("SAYITBACK_BIND", "127.0.0.1"), port), Handler).serve_forever()


if __name__ == "__main__":
    main()

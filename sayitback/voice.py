"""Deepgram: says the sentences slowly, and turns Joan's voice into words."""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import threading
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from . import gateway, keys

BASE = os.environ.get("SAYITBACK_DEEPGRAM_URL", "https://api.deepgram.com")
VOICE = os.environ.get("SAYITBACK_VOICE", "flux-florence-en")
SPEED = os.environ.get("SAYITBACK_SPEED", "0.85")
CACHE = pathlib.Path(os.environ.get("SAYITBACK_CACHE", pathlib.Path(__file__).resolve().parent.parent / ".cache")) / "voice"
SURE_ENOUGH = 0.6
_lock, _gates = threading.Lock(), {}
WORDS_THAT_MATTER = ("monday tuesday wednesday thursday friday saturday sunday today tomorrow "
                     "one two three four five six seven eight nine ten eleven twelve half quarter").split()


# Enabled only by the local, keyless rehearsal. No browser or network fetch.
PREVIEW: pathlib.Path | None = None


def sample(text: str) -> pathlib.Path | None:
    if PREVIEW is None:
        return None
    path = PREVIEW / (hashlib.sha256(text.encode()).hexdigest() + ".mp3")
    return path if path.is_file() and not path.is_symlink() else None


def ready() -> bool:
    return bool(gateway.door("deepgram") if gateway.on() else keys.get("DEEPGRAM_API_KEY"))


def _post(path: str, query: list[tuple[str, str]], body: bytes, kind: str, key: str) -> bytes:
    base, headers = BASE, {"Authorization": f"Token {key}", "Content-Type": kind}
    if gateway.on():                                   # Fly adds the key, after the request has left this Sprite
        base, headers = gateway.door("deepgram"), {"Content-Type": kind}
        if not base:
            raise keys.KeyRefused
    request = urllib.request.Request(f"{base}{path}?{urllib.parse.urlencode(query)}", data=body, method="POST", headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=15) as answer:
            return answer.read()
    except urllib.error.HTTPError as error:
        error.close()
        if error.code in (401, 403):
            raise keys.KeyRefused from None
        if error.code == 402:
            raise keys.NoCredit from None
        raise RuntimeError(f"Deepgram answered {error.code}") from None


def fetch_speech(text: str, key: str) -> bytes:
    # mip_opt_out: a family's plans are not training data.
    query = [("model", VOICE), ("speed", SPEED), ("encoding", "mp3"), ("mip_opt_out", "true")]
    sound = _post("/v2/speak", query, json.dumps({"text": text}).encode(), "application/json", key)
    if len(sound) < 200:
        raise RuntimeError("Deepgram sent no sound")
    return sound


def speak(text: str) -> bytes:
    """The same sentence is only ever made once, even when two people ask for it together."""
    file = CACHE / (hashlib.sha256(f"{VOICE}|{SPEED}|{text}".encode()).hexdigest() + ".mp3")
    with _lock:
        gate = _gates.setdefault(file, threading.Lock())
    with gate:
        if file.is_file():
            return file.read_bytes()
        sound = fetch_speech(text, keys.get("DEEPGRAM_API_KEY"))
        CACHE.mkdir(parents=True, exist_ok=True)
        part = file.with_suffix(".part")
        part.write_bytes(sound)
        part.replace(file)
        return sound


def prepare(lines: list[str]) -> int:
    """Makes sentences before they are needed: Deepgram takes two or three seconds for each. Returns how many are ready."""
    stop = threading.Event()

    def make(line: str) -> bool:
        if stop.is_set():
            return False
        try:
            return bool(speak(line))
        except (keys.KeyRefused, keys.NoCredit):
            stop.set()                      # the rest would fail in the same way
        except Exception:  # noqa: BLE001 - it will be tried again when Joan needs it
            pass
        return False

    with ThreadPoolExecutor(4) as pool:
        return sum(pool.map(make, lines))


def hear(sound: bytes, kind: str, names: list[str]) -> tuple[str, bool]:
    """Her words, and whether a day or a number in them was hard to make out. The sound is not kept."""
    query = [("model", "nova-3"), ("language", "en-GB"), ("punctuate", "true"), ("mip_opt_out", "true")]
    if names:
        query.append(("redact_usage", "true"))
        query += [("keyterm", name) for name in names]  # Only names, no expected answers.
    data = json.loads(_post("/v1/listen", query, sound, kind, keys.get("DEEPGRAM_API_KEY")))
    channels = data.get("results", {}).get("channels") or [{}]
    best = (channels[0].get("alternatives") or [{}])[0]
    unsure = any(w.get("confidence", 1) < SURE_ENOUGH for w in best.get("words", [])
                 if str(w.get("word", "")).lower() in WORDS_THAT_MATTER)
    return str(best.get("transcript", "")).strip(), unsure

"""Keeps the keys in your own user folder, outside this project.

    python -m sayitback.keys                     Deepgram and Claude
    python -m sayitback.keys WORKOS_API_KEY      only if the family signs in with WorkOS

It asks for each key without showing it, tries it once, and saves it only if the
service accepts it. Press Enter to skip one. Nothing is printed but the result.
"""
from __future__ import annotations

import getpass
import json
import os
import pathlib
import sys

FILE = pathlib.Path(os.environ.get("SAYITBACK_KEYS", pathlib.Path.home() / ".sayitback" / "keys.json"))
SHORTEST = 20
NAMES = {"DEEPGRAM_API_KEY": "Deepgram", "ANTHROPIC_API_KEY": "Claude"}
MORE = {"WORKOS_API_KEY": "WorkOS"}


class NoCredit(Exception):
    """The key is fine but the account has nothing to spend."""


class KeyRefused(Exception):
    """The service doesn't accept this key."""


def saved() -> dict:
    try:
        return json.loads(FILE.read_text("utf8"))
    except (OSError, ValueError):
        return {}


def get(name: str) -> str:
    return os.environ.get(name) or saved().get(name, "")


def save(name: str, value: str) -> None:
    FILE.parent.mkdir(parents=True, exist_ok=True)
    data = saved() | {name: value}
    FILE.write_text(json.dumps(data), "utf8")
    try:
        FILE.chmod(0o600)
    except OSError:
        pass


def attempt(name: str, value: str) -> str:
    """Uses the key once, for a fraction of a cent. Returns ok, no_credit, refused or a plain reason."""
    from . import model, people, voice
    from .family import CALL_AT
    try:
        if name == "DEEPGRAM_API_KEY":
            voice.fetch_speech("Hello Joan.", value)
        elif name == "WORKOS_API_KEY":
            people.attempt(value)
        else:
            model.ask("friday at ten", CALL_AT, "", value)
        return "ok"
    except NoCredit:
        return "no_credit"
    except KeyRefused:
        return "refused"
    except Exception as error:  # noqa: BLE001 - said in plain words, never with the key
        return type(error).__name__


def main() -> None:
    if not (sys.stdin.isatty() and sys.stdout.isatty()):     # Windows calls an empty input a terminal too
        sys.exit("Run this in your own terminal, so that only you type the keys.")
    wanted = {n: s for n, s in (NAMES | MORE).items() if n in sys.argv[1:]} if sys.argv[1:] else NAMES
    if not wanted:
        sys.exit("I know these: " + ", ".join(NAMES | MORE))       # never what was typed, it could be a key
    print("Paste each key and press Enter. It won't show as you paste. Enter alone skips it.\n")
    for name, service in wanted.items():
        value = getpass.getpass(f"{service} key: ").strip()
        if not value:
            print(f"  {service}: skipped.\n")
            continue
        if len(value) < SHORTEST or not value.isprintable():
            print("  That didn't paste. Rerun this, and paste with a right-click.\n")
            continue
        print(f"  Trying it with {service}...")
        result = attempt(name, value)
        if result == "refused":
            print(f"  {service} didn't accept that key. Not saved. Copy it again and rerun this.\n")
            continue
        save(name, value)
        if result == "ok":
            print(f"  {service}: works. Saved.\n")
        elif result == "no_credit":
            print(f"  {service}: the key is right, but the account has no credit. Saved. Add credit, then rerun this.\n")
        else:
            print(f"  {service}: saved, but I couldn't check it ({result}).\n")
    print(f"Kept in {FILE}. Delete that file to forget them.")


if __name__ == "__main__":
    from sayitback import keys      # the same copy that voice.py and model.py use, so refusals are recognised
    keys.main()

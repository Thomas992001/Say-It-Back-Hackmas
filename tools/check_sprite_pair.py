"""Check the recorded Sprite pair offline. No credentials or model calls.

Use --history in a full Git clone to read the measured commit instead of
the checkout. These checks detect drift from the published observations.
They cannot independently authenticate an event on a private machine.
"""
import argparse
from datetime import datetime, timedelta
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
COMMIT = "b54611d64428132c4568338df1c1c4fbe4d44054"
MANIFEST = "1553425c6fdc7e0a0cb5f86ceb832527e114c7ba41ebb27fa74fec94b5e479bf"
RECEIPT = "c472dace3532f6bc045b698f49ee9d73e1bda2b0920ed56e388be7599f33a1a6"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_runtime(pair, history):
    files = pair["sha256"]
    manifest = "".join(f"{digest}  {path}\n" for path, digest in sorted(files.items()))
    require(pair["source"] == COMMIT and len(files) == 36, "Wrong build or file count")
    require(sha(manifest.encode()) == pair["runtime"] == MANIFEST, "Manifest mismatch")
    require(pair["local_rules"]["runtime"] == MANIFEST, "Different rules build")
    for path, digest in files.items():
        if history:
            data = subprocess.check_output(
                ["git", "cat-file", "blob", f"{COMMIT}:{path}"], cwd=ROOT,
                env=dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL=""),
            )
        else:
            data = (ROOT / path).read_bytes()
        require(sha(data) == digest, f"Runtime mismatch in {path}")


def expected(pause):
    question = "Where are my spectacles?"
    drawer = ["Your glasses are in the kitchen drawer."]
    if pause:
        choice = "The kitchen drawer is empty. Please stop saying that."
        answer = ["I'll stop saying that.", "I'll ask Ruth to check."]
        after = ["I don't know that one. I'll ask Ruth."]
    else:
        choice = "No. I don't want you to stop saying that."
        answer = ["I'll keep that answer."]
        after = drawer
    return [
        (question, drawer, "Ruth"),
        ("One moment, let me check.", ["Take your time."], None),
        (choice, answer, None),
        (question, after, None if pause else "Ruth"),
        ("Where is my scarf?", ["Your scarf is on the blue chair."], "Ruth"),
    ]


def check_turns(pair):
    service = dict(sprite=True, model=True, diary=True, voice=False)
    require(pair["service"] == pair["verified_after"] == service, "Service mismatch")
    require(pair["same_sprite"] and pair["distinct_calls"] and pair["verified"], "Call isolation")
    live, local = pair["arms"], pair["local_rules"]["arms"]
    require(set(live) == set(local) == {"keep", "pause"}, "Missing or extra call")
    end = datetime.fromisoformat(pair["stage_verified_utc"])
    for key, cold_ms in (("keep", 5499.7), ("pause", 7216.9)):
        pause = key == "pause"
        require(len(live[key]) == len(local[key]) == 5, f"{key} turn count")
        for i, (words, reply, author) in enumerate(expected(pause)):
            where = f"{key} turn {i + 1}"
            cloud = live[key][i]
            require(cloud["request"] == "say" and cloud["private"] and cloud["code"] == 200, where)
            require(cloud["state"] == ("cold" if i == 3 else "running"), where)
            require(0 < cloud["headers_ms"] <= cloud["body_ms"], where)
            if i == 3:
                require(cloud["body_ms"] == cold_ms, where)
            start = datetime.fromisoformat(cloud["utc"])
            require(start > end, f"Time order at {where}")
            end = start + timedelta(milliseconds=cloud["body_ms"])
            for listener, row in (("claude", cloud), ("rules", local[key][i])):
                label = f"{where} ({listener})"
                disputed = pause and i == 2
                require(row["listener"] == listener and row["ok"] is True, label)
                require(row["trouble"] is False and row["woke"] is False, label)
                require(row["recovered_turns"] == i and row["said"] == words, label)
                require(row["reply"] == reply and row["by"] == author, label)
                require(row["disputed"] is disputed and row["unknown"] is (pause and i == 3), label)
                require(row["target"] == ("Where are my glasses?" if disputed else None), label)
    final = pair["final"]
    require(final["state"] == "cold" and final["turns"] == 10, "Final state")
    require(datetime.fromisoformat(final["utc"]) > end, "Final timestamp")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", action="store_true", help="read measured blobs from local Git")
    args = parser.parse_args()
    raw = (ROOT / "docs" / "sprite-pair.json").read_bytes()
    require(sha(raw) == RECEIPT, "The published Sprite receipt changed")
    pair = json.loads(raw)
    check_turns(pair)
    check_runtime(pair, args.history)
    source = f"commit {COMMIT}" if args.history else "the working tree"
    print(f"36 measured files match {source}.")
    print("The Sprite and local rules records agree on 10 fixed text turns.")
    print("Recorded Sprite cold responses: keep 5499.7 ms, pause 7216.9 ms.")
    print("Both calls retained the scarf answer. No cloud request made.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"Sprite pair check failed: {error}")

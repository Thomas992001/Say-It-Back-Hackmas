"""Offline consistency check. This does not contact Fly or reproduce a network benchmark."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import zipfile

base = Path(__file__).resolve().parents[1]
web = base / "docs"
sys.path.insert(0, str(base))
sys.path.insert(0, str(web))
import rehearse


def read(name):
    return json.loads((web / name).read_bytes())


def verify_files():
    def sha(blob):
        return hashlib.sha256(blob).hexdigest()
    dist = read("runtime/distribution.json")
    for file, expected in dist["runtime"].items():
        assert sha((web / "runtime" / file).read_bytes()) == expected, file
    with zipfile.ZipFile(web / "core.zip") as package:
        assert len(package.namelist()) == len(dist["core"])
        for file, expected in dist["core"].items():
            assert package.read(file) == (base / file).read_bytes()
            assert sha(package.read(file)) == expected, file
    for text, name in read("voice/lines.json").items():
        assert name == sha(text.encode()) + ".mp3" and (web / "voice" / name).stat().st_size > 200
    print("Browser runtime, Python rules and fictional voice inventory match.")


def check_recording(number):
    entries = read(f"field{number}.json")
    opening, original, objection, retry, other, info = entries
    assert all(r["private"] and r["code"] == 200 for r in entries)
    assert all(r["listener"] == "claude" and not r["trouble"] for r in entries[1:-1])
    assert info["status"]["sprite"] and info["status"]["model"] and not info["status"]["voice"]
    assert original["reply"] == [rehearse.ANSWER] and objection["disputed"]
    assert opening["state"] == retry["state"] == "cold"
    assert retry["recovered_turns"] == 2 and retry["unknown"] and not retry["by"]
    assert "drawer" not in " ".join(retry["reply"]).lower()
    assert other["by"] == "Ruth" and other["reply"] == [rehearse.OTHER]
    print(f"Recorded run {number} · first response after the interruption {retry['body_ms']} ms")
    rehearse.rehearsal(dict(action="start"))
    replay = rehearse.rehearsal(dict(action="answer", words=objection["said"]))
    assert replay["passed"] == [True, True]
    assert rehearse.rehearsal(dict(action="tomorrow"))["passed"] == [True, True]
    rehearse.rehearsal(dict(action="start"))
    control = rehearse.rehearsal(dict(action="answer", words="The scarf isn't there."))
    assert not control["paused"] and "checks" not in control


def check_comparison():
    """Keep the local experiment and the historical Fly receipts distinct."""
    trial = read("timelines.json")
    assert trial["verified"] and trial["fresh_reader_process"] and trial["distinct_calls"]
    assert trial["status"]["model"] and not trial["status"]["sprite"] and not trial["status"]["voice"]
    for key, turns in trial["arms"].items():
        first, wait, choice, after, other = turns
        assert all(t["listener"] == "claude" and not t["trouble"] and not t["woke"] for t in turns)
        assert first["said"] == after["said"] and first["reply"] == [rehearse.ANSWER]
        assert choice["disputed"] == (key == "pause") and wait["reply"] == ["Take your time."]
        assert choice["phase"] == "writer" and after["phase"] == "reader" and after["recovered_turns"] == 3
        assert other["reply"] == [rehearse.OTHER] and other["by"] == "Ruth"
        assert after["unknown"] == (key == "pause")
        assert (after["reply"] == [rehearse.ANSWER]) == (key == "keep")
        phone = rehearse.new_night()
        assert rehearse.ask(phone, first["said"])["lines"] == first["reply"]
        assert rehearse.ask(phone, wait["said"])["lines"] == wait["reply"]
        assert rehearse.ask(phone, choice["said"])["paused"] == choice["disputed"]
        assert rehearse.ask(phone, after["said"])["lines"] == after["reply"]
        assert rehearse.ask(phone, other["said"])["lines"] == other["reply"]
    assert set(trial["arms"]) == {"keep", "pause"}
    print("Local Claude transcripts and replays agree on the two decisions.")


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Please run without -O so the assertions run.")
    verify_files()
    check_comparison()
    for i in (1, 2):
        check_recording(i)
    print("Both stored traces and local replays agree on the objection. The scarf control stayed active.")
    if "--history" in sys.argv:
        manifest = read("runtime.json")
        for f, digest in manifest["sha256"].items():
            data = subprocess.check_output(["git", "show", manifest["source"] + ":" + f], cwd=base)
            assert hashlib.sha256(data).hexdigest() == digest, f
        print("All recorded runtime files match the historical source commit.")

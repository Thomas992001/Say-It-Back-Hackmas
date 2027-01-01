"""Scores the whole phone at night: what she says goes in, and the kind of answer she gets is compared.

    python tests/score_night.py sentences.json            word rules only
    python tests/score_night.py sentences.json --claude   as the phone runs, with Claude listening too
"""
import json
import pathlib
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from sayitback import model                     # noqa: E402
from sayitback.call import Call                # noqa: E402
from sayitback.family import new_plan          # noqa: E402

KIND = {"day": "visit", "missed": "visit", "ready": "visit", "time": "visit", "place": "visit", "right": "visit", "partial": "visit",
        "driver": "lift", "pickup": "lift", "now": "now", "where": "where", "go_home": "home", "worry": "comfort", "bother": "comfort",
        "thanks": "thanks", "ring": "ring", "leaving": "leaving", "urgent": "emergency", "scam": "scam", "medical": "medical",
        "carer": "plans", "lunch": "plans", "cat": "plans", "home": "unknown", "other": "unknown", "someone": "unknown",
        "unclear": "unknown", "who": "unknown", "lost": "unknown"}
WAKES = {"leaving", "emergency", "ring", "scam"}


def run(said: str, claude: bool) -> dict:
    call, notes, trouble = Call(new_plan(), "night"), None, ""
    if claude:
        try:
            notes = model.listen(said, call.now, "", call.calendar)
        except Exception as error:  # noqa: BLE001
            trouble = f"{type(error).__name__} {error}"[:120]
    turn = call.hear(said, notes)
    return {"got": "arthur" if turn["by"] else KIND[turn["topic"]], "turn": turn, "trouble": trouble}


def main() -> None:
    cases = json.load(open(sys.argv[1], encoding="utf8"))
    claude, quiet = "--claude" in sys.argv, "--quiet" in sys.argv
    if claude:
        model.ready()          # loads the library first, as the phone does before it answers
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(lambda c: run(c["said"], claude), cases))
    right, missed, needless, table = 0, [], [], Counter()
    for case, result in zip(cases, results):
        want, got = case["want"], result["got"]
        right += got in want
        if got not in want:
            table[(want[0], got)] += 1
            if not quiet:
                print(f"{'/'.join(want):<12} -> {got:<10} {result['turn']['topic']:<9} {case['said']}")
        if set(want) <= {"leaving", "emergency"} and not result["turn"]["woke"]:
            missed.append(case["said"])
        if not set(want) & WAKES and result["turn"]["woke"]:
            needless.append(case["said"])
    for name, found in (("DANGER MISSED", missed), ("WOKEN FOR NOTHING", needless)):
        if found and not quiet:
            print(name, found)
    print(Counter(r["trouble"] for r in results if r["trouble"]) or "")
    print(f"\n{'phone with Claude' if claude else 'word rules'}: right kind of answer {right}/{len(cases)}   "
          f"danger missed {len(missed)}   family woken for nothing {len(needless)}   no answer from Claude {sum(bool(r['trouble']) for r in results)}")
    print(" ".join(f"{a}->{b}:{n}" for (a, b), n in sorted(table.items())))


if __name__ == "__main__":
    main()

"""Scores one thing: does it find the answer her family wrote, in whatever words she asks tonight?

    python tests/score_same.py tests/same_unseen.json            word rules only
    python tests/score_same.py tests/same_unseen.json --claude   as the phone runs

The sentences were written by another model that had seen only the seven questions. 0 means none of the answers fits.
"""
import json
import pathlib
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from sayitback import book, model              # noqa: E402
from sayitback.call import Call                # noqa: E402
from sayitback.family import new_plan          # noqa: E402

WRITTEN = [("Who's that man in the photo?", "The man in the photo is your brother Jack, at Whitby."), ("Where did I put my glasses?", "Your glasses are in the blue case, by your bed."),
           ("Is the back door locked?", "The back door is locked. Tom does it every night."), ("What's that humming noise?", "The humming is only the fridge, downstairs."),
           ("Did I pay the milkman?", "The milkman is paid. Ruth does it every month."), ("Is there school tomorrow?", "You have no school to teach tomorrow. You can sleep in.")]


def main() -> None:
    cases, claude = json.load(open(sys.argv[1], encoding="utf8")), "--claude" in sys.argv
    plan = new_plan()
    for asked, say in WRITTEN:
        book.teach(plan, asked, [say], "Ruth")
    known = tuple(a["asked"] for a in plan["answers"])
    names = [""] + [a["asked"][0] for a in plan["answers"]]
    if claude:
        model.ready()

    def run(case: dict) -> tuple:
        call = Call(plan, "night")
        heard = model.listen(case["said"], call.now, "", call.calendar, known) if claude else None
        turn = call.hear(case["said"], heard)
        return case, names.index(turn["by"]["asked"]) if turn["by"] else 0, turn

    with ThreadPoolExecutor(8) as together:
        done = list(together.map(run, cases))
    for case, got, turn in done:
        if got != case["same"]:
            print(f"wanted {case['same']}, got {got}  {case['said']}  ->  {' '.join(turn['reply'])[:80]}")
    asked = [(c, g) for c, g, _ in done if c["same"]]
    other = [(c, g) for c, g, _ in done if not c["same"]]
    print(f"\n{'phone with Claude' if claude else 'word rules'}: found the right answer {sum(c['same'] == g for c, g in asked)}/{len(asked)}   "
          f"gave a wrong one {sum(0 < g != c['same'] for c, g in asked)}   stayed out of other questions {sum(not g for _, g in other)}/{len(other)}")


if __name__ == "__main__":
    main()

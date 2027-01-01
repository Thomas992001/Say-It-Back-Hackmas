"""Scores a language model as the listener. The model wrote only what it heard; decide.py does the judging.

    python tests/score_model.py replies.json heard.json
"""
import json
import pathlib
import sys
from collections import Counter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from sayitback.decide import judge, objects, settle_times  # noqa: E402
from sayitback.family import CALL_AT, new_plan  # noqa: E402
from sayitback.call import Call                # noqa: E402
from sayitback.listen import Heard, listen     # noqa: E402
from sayitback.model import tidy               # noqa: E402

plan = new_plan()


def from_model(item: dict, said: str) -> Heard:
    return tidy(item, said, Call(plan, "change").calendar)     # the same checks the phone makes


def main() -> None:
    cases = json.load(open(sys.argv[1], encoding="utf8"))
    items = {x["id"]: x for x in json.load(open(sys.argv[2], encoding="utf8"))}
    total = {}
    for name in ("rules", "model", "phone"):
        table, exact, passed = Counter(), 0, []
        for case in cases:
            rules, notes = listen(case["said"], CALL_AT), from_model(items[case["id"]], case["said"])
            by_rules, by_model = judge(rules, plan["visit"]), judge(settle_times(notes, rules), plan["visit"])
            verdict = by_rules if name == "rules" else by_model
            # The phone: the model's reading, but she never passes while the word rules hear a mistake.
            label = verdict.label
            if name == "phone":
                if label in ("right", "partial") and objects(rules, plan["visit"]):
                    label = "unclear"
                if by_rules.label in ("urgent", "scam"):
                    label = by_rules.label
            exact += label == case["label"]
            table[(case["label"], label)] += 1
            if label == "right" != case["label"]:
                passed.append(case["id"])
            if name == "model" and label != case["label"] and "--quiet" not in sys.argv:
                print(f"{case['id']} {case['label']}/{case['wrong_about']} -> {label}/{verdict.wrong_about} | {case['said'][:150]}\n     ",
                      {k: v for k, v in items[case["id"]].items() if v and k != "id"})
        total[name] = f"{name:<6} same label {exact}/{len(cases)}  passed when she had it wrong {passed}  " + \
            " ".join(f"{a}->{b}:{n}" for (a, b), n in sorted(table.items()) if a != b)
    print("\n".join(total.values()))


if __name__ == "__main__":
    main()

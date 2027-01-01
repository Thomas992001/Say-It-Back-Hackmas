"""Scores the listener on replies written by someone who had not seen it.

    python tests/score.py tests/replies_dev.json
"""
import json
import pathlib
import sys
from collections import Counter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from sayitback.decide import judge            # noqa: E402
from sayitback.family import CALL_AT, new_plan  # noqa: E402
from sayitback.listen import listen           # noqa: E402

visit = new_plan()["visit"]
cases = json.load(open(sys.argv[1], encoding="utf8"))
show = "--quiet" not in sys.argv
table, exact, passed_wrong = Counter(), 0, []
for case in cases:
    heard = listen(case["said"], CALL_AT)
    verdict = judge(heard, visit)
    table[(case["label"], verdict.label)] += 1
    same = verdict.label == case["label"] and (case["label"] != "wrong" or verdict.wrong_about == case["wrong_about"])
    if case["label"] == "question" and same:
        same = heard.question == case["asks_about"] or {heard.question, case["asks_about"]} == {"pickup", "time"}
    exact += same
    if verdict.label == "right" and case["label"] != "right":
        passed_wrong.append(case["id"])
    if not same and show:
        print(f"{case['id']:>3} {case['label']}/{case['wrong_about'] or case['asks_about']} -> "
              f"{verdict.label}/{verdict.wrong_about or heard.question}  | {case['said']}")
        print("      ", {k: v for k, v in heard.as_dict().items() if v and k not in ("said", "polite")})
print(f"\nexact {exact}/{len(cases)}   passed as understood when they had not: {len(passed_wrong)} {passed_wrong}")
print("  ".join(f"{a}->{b}:{n}" for (a, b), n in sorted(table.items()) if a != b))

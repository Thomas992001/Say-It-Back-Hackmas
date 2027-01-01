"""Use the real call and two fictional, locally taught answers."""
from copy import deepcopy
from sayitback import book, rehearsal
from sayitback.call import Call
from sayitback.family import new_plan

FACTS = {"glasses": ("Where are my glasses?", "Your glasses are in the kitchen drawer."),
         "scarf": ("Where is my scarf?", "Your scarf is on the blue chair.")}


def make():
    p = new_plan()
    p.update(answers=[], practice=True)
    for question, line in FACTS.values():
        book.teach(p, question, book.check(line)[0], "Ruth")
    return Call(p, "night", deepcopy(p))


def saved(base, item, tomorrow=False):
    rows = base.next_plan["answers"] if tomorrow else base.active()
    found = [r for r in rows if r["asked"] and r["asked"][0] == FACTS[item][0]]
    return found[0] if len(found) == 1 else None


def edition(base, item):
    pair = []
    for tomorrow in (False, True):
        r = saved(base, item, tomorrow)
        if not r or not rehearsal.valid(r, base.now.date()) or r["say"] != [FACTS[item][1]]:
            return None
        pair.append((rehearsal.key(r), tuple(r["say"]), r["by"], r.get("until")))
    return pair[0] if pair[0] == pair[1] else None

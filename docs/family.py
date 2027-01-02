"""One fictional household per browser worker. All language decisions live in core.zip."""
import copy
import json

from sayitback import book, rehearsal
from sayitback.call import Call
from sayitback.family import DAYS, new_plan


def fresh():
    plan = new_plan()
    for question, answer in [
        ("Where are my keys?", "Your keys are in the red bowl."),
        ("Where are my glasses?", "Your glasses are in the kitchen drawer."),
        ("Where is my scarf?", "Your scarf is on the blue chair."),
    ]:
        book.teach(plan, question, [answer], "Ruth")
    return Call(plan, "night", copy.deepcopy(plan))


class Household:
    def __init__(self):
        self.ask = fresh()
        self.visit = Call(copy.deepcopy(self.ask.plan), "change")
        self.approval = None
        self.revision = 0
        self.first_current_turn = 0

    def view(self):
        a, v = self.ask, self.visit
        return dict(
            rev=self.revision, visit=a.plan["visit"], week=book.week(a.plan).splitlines()[3:],
            day=DAYS[a.now.weekday()], night=a.nights,
            turns=a.turns[-1:] if len(a.turns) > self.first_current_turn else [],
            changes=v.turns[-1:], outcome=v.outcome, ended=v.over,
            notes=a.morning_note(), family=a.family + v.family, reviews=rehearsal.reviews(a),
            pauses=rehearsal.pause_choices(a),
            answers=[dict(question=x["asked"][0], edition=rehearsal.key(x),
                          reply=x["say"], until=x.get("until", "")) for x in a.active()],
        )

    def update_plan(self, data):
        a = self.ask
        day, pickup, time = data["day"], data["pickup"], data["time"]
        if (day not in DAYS[2:] or pickup not in ("8:00", "8:30", "9:00", "9:15", "9:30")
                or time not in ("10:00", "10:30", "11:00", "11:30")):
            raise ValueError("Choose a morning pickup and visit.")
        before = a.plan["visit"]
        fields = book.week(a.next_plan).splitlines()
        fields[0] = f"Visit: {day} {time} am, {before['where']}"
        fields[2] = f"Lift: {before['driver']}, {pickup} am"
        plan = book.read_week("\n".join(fields), a.next_plan)
        if plan["visit"] != before:
            plan["visit"]["old_day"] = before["day"]
        a.next_plan = plan
        # Call.visit points at the original dictionary. Update it in place so the
        # plan card, ordinary replies and readback all see the same appointment.
        a.plan["visit"].update(plan["visit"])
        self.first_current_turn = len(a.turns)
        # Do not carry a partial confirmation into a changed appointment.
        self.visit = Call(copy.deepcopy(plan), "change")

    def pause(self, edition):
        a = self.ask
        if not any(x["edition"] == edition for x in rehearsal.pause_choices(a)):
            raise ValueError("Ask again before pausing this answer.")
        item = next(x for x in a.active() if rehearsal.key(x) == edition)
        a.stop({edition, rehearsal.key(item | {"edition": ""})})
        a.pending[edition] = dict(asked=item["asked"], manual=True, day=DAYS[a.now.weekday()],
                                  until=item.get("until", ""))

    def advance(self):
        old = self.ask
        self.first_current_turn = 0
        self.ask = Call(copy.deepcopy(old.next_plan), "night", copy.deepcopy(old.next_plan),
                        nights=min(old.nights + 1, 2))
        self.ask.pending = copy.deepcopy(old.pending)
        self.ask.stop(old.stopped)

    def preview(self, data):
        self.approval = None
        row = rehearsal.reviews(self.ask)[data["index"]]
        request = dict(turn=row["turn"], say=data["say"])
        if row.get("review"):
            request["review"] = row["review"]
        trial = rehearsal.rehearsal(self.ask, request, "Ruth")
        self.approval = (request, trial)
        return self.view() | dict(preview=trial)

    def approve(self, data):
        a = self.ask
        if not self.approval or self.approval[0]["say"] != data["say"]:
            raise ValueError("Preview these exact words first.")
        request, trial = self.approval
        if rehearsal.rehearsal(a, request, "Ruth") != trial:
            raise ValueError("This answer changed. Preview it again.")
        question = trial["question"]
        plan = copy.deepcopy(a.next_plan)
        book.teach(plan, question, trial["lines"], "Ruth")
        item = plan["answers"][-1]
        item["edition"] = f"trial-{self.revision}"
        if trial["until"]:
            item["until"] = trial["until"]
        a.next_plan = plan
        if request.get("review"):
            del a.pending[request["review"]]
        self.advance()
        self.ask.hear(question)

    def run(self, data):
        op = data["op"]
        if op == "open":
            return self.view()
        if data.get("rev") != self.revision:
            raise ValueError("The page has changed. Choose again.")
        a = self.ask
        if op == "preview":
            return self.preview(data)
        if op == "reset":
            revision = self.revision
            self.__init__()
            self.revision = revision
        elif op in ("ask", "change"):
            words = data["words"].strip()
            if not 0 < len(words) <= 200:
                raise ValueError("Use up to 200 characters.")
            call = a if op == "ask" else self.visit
            if call.over:
                raise ValueError("Start another appointment check first.")
            call.hear(words)
        elif op == "retry":
            self.visit = Call(copy.deepcopy(a.plan), "change")
        elif op == "plan":
            self.update_plan(data)
        elif op == "pause":
            self.pause(data["edition"])
        elif op == "approve":
            self.approve(data)
        elif op == "withdraw":
            edition = data["edition"]
            item = next((x for x in a.active() if rehearsal.key(x) == edition), None)
            if not item:
                raise ValueError("That answer has changed.")
            a.stop(rehearsal.related(a.active() + a.next_plan["answers"], item))
        elif op == "next" and a.nights < 2:
            self.advance()
        else:
            raise ValueError("Please choose another action.")
        self.approval = None
        self.revision += 1
        return self.view()


house = Household()


def handle_json(payload):
    try:
        return json.dumps(house.run(json.loads(payload)))
    except (ValueError, book.Unclear) as error:
        return json.dumps({"error": str(error)})

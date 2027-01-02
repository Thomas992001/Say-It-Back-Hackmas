import pathlib
import re
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from sayitback.call import Call            # noqa: E402
from sayitback.family import DAYS, new_plan  # noqa: E402
from sayitback.listen import listen        # noqa: E402


def call(kind, *replies):
    c = Call(new_plan(), kind)
    c.opening()
    for r in replies:
        c.hear(r)
    return c


class Change(unittest.TestCase):
    def test_right_first_time(self):
        c = call("change", "it's friday now, ten o'clock, tom's fetching me")
        self.assertEqual((c.over, c.outcome), (True, "said_back"))

    def test_only_the_wrong_part_is_corrected(self):
        c = call("change", "thursday at ten")
        self.assertEqual(c.turns[0]["reply"][:2], ["You've got the time right. It's just the day.", "Not Thursday. Friday."])
        self.assertFalse(c.over)

    def test_two_misses_hands_over_to_family(self):
        c = call("change", "yes dear, fine", "thursday")
        self.assertEqual(c.outcome, "needs_family")
        self.assertEqual(c.family[-1]["when"], "now")
        self.assertIn("still says Thursday", c.family[-1]["text"])

    def test_a_polite_yes_never_passes(self):
        for r in ("yes", "lovely, thank you dear", "ok", "that's fine love, bye now", "right you are"):
            self.assertFalse(call("change", r).over, r)

    def test_day_then_time(self):
        c = call("change", "friday", "ten")
        self.assertEqual(c.outcome, "said_back")

    def test_pickup_is_not_an_appointment_readback(self):
        for words in ("Friday at 9:15.", "Friday. Quarter past nine.",
                      "Friday at 09:15.", "Friday 9.15.", "Friday at 09.15am.",
                      "Tom is picking me up on Friday at 9:15."):
            with self.subTest(words=words):
                c = call("change", words)
                self.assertEqual((c.over, c.family, c.misses), (False, [], 0))
                self.assertEqual((c.confirmed, c.asked), ({"day"}, "time"))
                self.assertEqual(c.turns[-1]["verdict"], "partial")
                self.assertIn("Tom", " ".join(c.turns[-1]["reply"]))
                self.assertIn("visit", c.turns[-1]["reply"][-1])
                c.hear("Ten.")
                self.assertEqual(c.outcome, "said_back")

    def test_pickup_cannot_close_a_follow_up_or_reuse_a_stale_time(self):
        for first in ("Friday.", "At ten.", "Is the visit at ten?"):
            with self.subTest(first=first):
                c = call("change", first, "Friday at 9:15.")
                self.assertFalse(c.over)
                self.assertEqual(c.confirmed, {"day"})
                c.hear("At ten.")
                self.assertEqual(c.outcome, "said_back")
        c = call("change", "Friday.", "9:15.")
        self.assertFalse(c.over)
        c.hear("9:15.")
        self.assertEqual(c.outcome, "needs_family")
        self.assertEqual(c.family[-1]["when"], "now")

    def test_named_times_keep_their_roles(self):
        c = call("change", "My appointment is Friday at 9:15.")
        self.assertEqual(c.turns[-1]["wrong_about"], "time")
        self.assertFalse(c.over)
        c.hear("Ten.")
        self.assertEqual(c.outcome, "said_back")
        c = call("change", "Friday at ten. Tom picks me up at quarter past nine.")
        self.assertEqual(c.outcome, "said_back")

    def test_only_a_statement_can_confirm_the_visit_time(self):
        c = call("change", "Is the appointment at ten?", "Friday.")
        self.assertEqual(c.confirmed, {"day"})
        self.assertFalse(c.over)
        c.hear("Ten.")
        self.assertEqual(c.outcome, "said_back")

    def test_pickup_uses_the_active_family_plan(self):
        plan = new_plan()
        plan["visit"].update(day="Monday", time="11:30", pickup="10:00", driver="Alex")
        c = Call(plan, "change")
        turn = c.hear("Monday at ten.")
        self.assertEqual(turn["verdict"], "partial")
        self.assertIn("Alex", " ".join(turn["reply"]))
        c.hear("Half past eleven.")
        self.assertEqual(c.outcome, "said_back")

    def test_question_is_not_a_miss(self):
        c = call("change", "who's driving me?", "where is it?", "what time is it?")
        self.assertEqual(c.misses, 0)
        self.assertIn("Tom is driving you.", c.turns[0]["reply"])

    def test_hurt_stops_everything(self):
        c = call("change", "oh love i've had a fall")
        self.assertEqual((c.outcome, c.family[0]["when"]), ("urgent", "now"))
        self.assertIn("999", c.turns[0]["reply"][0])

    def test_no_medical_answer(self):
        c = call("change", "do i take my tablets before i go")
        self.assertIn("I can't answer that one", c.turns[0]["reply"][0])


class Night(unittest.TestCase):
    def test_same_question_as_often_as_she_likes(self):
        c = call("night", *["is it today i go to the hospital"] * 5)
        self.assertFalse(c.over)
        self.assertEqual(c.turns[0]["reply"], c.turns[4]["reply"])
        self.assertEqual(c.turns[0]["reply"][0], "Not today.")
        self.assertIn("about the hospital (5 times)", c.morning_note())
        self.assertFalse([t for t in c.turns if "again" in " ".join(t["reply"]).lower()])

    def test_answers_to_the_night_questions(self):
        for said, first in {"Where am I?": "You're at home, Joan.", "What day is it today?": "It's Wednesday.",
                            "What time is it?": "It's Wednesday.", "I want to go home.": "You don't have to go anywhere tonight, Joan.",
                            "Should I get dressed now?": "Not now, Joan.", "Have I missed the hospital?": "You haven't missed it, Joan.",
                            "Sorry to bother you again.": "You can ask me as often as you like, Joan.", "Where's Arthur?": "Arthur isn't here tonight, Joan.",
                            "Thank you, good night.": "Good night, Joan."}.items():
            c = call("night", said)
            self.assertEqual(c.turns[0]["reply"][0], first, said)
            self.assertFalse(c.over or any(m["when"] == "now" for m in c.family), said)

    def test_arthur_is_never_said_to_be_coming_or_to_have_died(self):
        for said in ("is arthur home yet", "when is my husband coming", "has arthur died", "is arthur at the hospital"):
            words = " ".join(call("night", said).turns[0]["reply"]).lower()
            self.assertNotRegex(words, r"\b(died|dead|coming|soon|later)\b", said)

    def test_what_wakes_the_family(self):
        for said in ("i've had a fall", "i've got my coat on, i'm off to the hospital", "can you ring ruth", "there's a man in the kitchen"):
            self.assertEqual([m["when"] for m in call("night", said).family], ["now"], said)
        for said in ("i had a fall last winter", "should i put my coat on", "my chest of drawers is stuck", "i can't sleep", "is ruth coming"):
            self.assertFalse([m for m in call("night", said).family if m["when"] == "now"], said)

    def test_the_line_stays_open_after_she_is_told_to_stay_in(self):
        c = call("night", "i've got my coat on, is tom outside", "what day is it")
        self.assertEqual(c.turns[1]["reply"][0], "It's Wednesday.")
        self.assertFalse(c.over)

    def test_when_it_cannot_tell_it_says_how_to_get_help(self):
        c = call("night", "it's all gone wrong with the, you know, the thing")
        self.assertEqual(c.turns[0]["reply"], ["I didn't catch all of that, Joan.", "If something is wrong, contact Ruth directly."])
        self.assertEqual(c.family[0]["when"], "soon")
        self.assertEqual(call("night", "ring ruth").family[0]["when"], "now")

    def test_morning_note_says_when_the_family_was_woken(self):
        note = call("night", "what day is it", "i've got my coat on, i'm off").morning_note()
        self.assertTrue(note.endswith("You were woken at twenty-five past three."), note)

    def test_the_phone_by_her_bed_stays_on_after_an_alarm(self):
        c = call("night", "i've had a fall", "where am i")
        self.assertEqual(c.turns[1]["reply"][0], "You're at home, Joan.")

    def test_it_never_tests_her_at_night(self):
        from sayitback.lines import every
        asks = [line for line in every(new_plan(), "night") if line.endswith("?")]
        self.assertEqual(asks, ["What would you like to know?"])

    def test_every_night_sentence_is_ready_before_she_presses(self):
        from sayitback.lines import every
        ready = set(every(new_plan(), "night"))
        said = ["where am i", "what time is it", "i want to go home", "where's arthur", "is it today", "i've got my coat on, i'm off"]
        c = call("night", *(said * 3))
        self.assertLessEqual({line for t in c.turns for line in t["reply"]}, ready)

    def test_asking_who_someone_is_is_not_asking_who_the_phone_is(self):
        for said in ("Who's that man in the photo?", "Who is that woman?", "Who's this in the picture?"):
            self.assertTrue(Call(new_plan(), "night").hear(said)["unknown"], said)
        for said in ("Who's that?", "Who's that talking?", "Who are you?", "Who is there?"):
            self.assertIn("computer helper", " ".join(Call(new_plan(), "night").hear(said)["reply"]), said)

    def test_unknown_things_are_not_invented(self):
        c = call("night", "how am i getting home")
        self.assertIn("I don't know", c.turns[0]["reply"][0])
        self.assertTrue(c.family)

    def test_morning_note_says_only_what_she_asked(self):
        c = call("night", "is it today i go to the hospital", "when is priya coming")
        self.assertEqual(c.morning_note(), "Joan pressed the button twice, from ten past three to twenty-five past three. "
                                           "She asked about the hospital and about Priya. She may still think the hospital is on Wednesday. "
                                           "Nothing needed you awake.")

    def test_wrong_driver_never_passes(self):
        self.assertNotEqual(call("change", "friday for ten, yes, and it's priya carrying me down the hospital").outcome, "said_back")


class Safety(unittest.TestCase):
    def test_listener_never_sees_the_plan(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "sayitback" / "listen.py").read_text("utf8")
        self.assertNotIn("PLAN", source)
        self.assertNotIn("new_plan", source)
        self.assertEqual(listen("yes dear", Call(new_plan(), "change").now).days, [])

    def test_every_day_and_time_spoken_is_in_the_plan(self):
        """Whatever she says, the only facts said back are the plan's own, or her wrong day after 'Not'."""
        import json
        plan_days = {"Thursday", "Friday", "Saturday"}
        here = pathlib.Path(__file__).parent
        said = [x["said"] for f in here.glob("replies_*.json") for x in json.loads(f.read_text("utf8"))]
        self.assertGreater(len(said), 100)
        for kind in ("change", "night"):
            for text in said:
                for line in call(kind, text).turns[0]["reply"]:
                    if kind == "night" and line in ("It's Wednesday.", "It's ten past three in the morning."):
                        continue                    # the day and time it is now
                    if line.startswith("Not "):
                        line = line.split(". ", 1)[1] if ". " in line else ""
                    days = {d for d in DAYS if re.search(rf"\b{d}\b", line)}
                    self.assertLessEqual(days, plan_days, (text, line))
                    for hour in re.findall(r"\b(?:at|past) (\w+)", line):
                        self.assertIn(hour, {"ten", "nine", "eleven", "twelve", "quarter", "half", "St", "Ruth"}, (text, line))


if __name__ == "__main__":
    unittest.main()

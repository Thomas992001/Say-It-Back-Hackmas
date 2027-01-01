"""Check what the caller actually hears after she replaces a subject."""
import unittest

from sayitback.call import Call
from sayitback.family import new_plan
from sayitback.listen import Heard


class RepairContext(unittest.TestCase):
    def test_corrected_subject_wins_over_guess_and_wrong_time(self):
        plan = new_plan()
        plan["carer"].update(who="June", day="Tuesday", time="8:30")
        for correction, follow, fact in (
            ("Sorry, I mean lunch.", "And who with?", "with Ruth"),
            ("No, I meant the pickup, not the appointment.", "At ten then?", "quarter past nine"),
            ("I meant the lift not the appointment", "Thursday?", "quarter past nine"),
            ("Not the hospital, June.", "Is that Thursday at eleven?", "half past eight"),
            ("No, the cat instead.", "And who?", "Mrs Ali"),
        ):
            for model in (False, True):
                with self.subTest(correction=correction, model=model):
                    c = Call(plan, "night")
                    c.hear("When is the hospital?")
                    for q in (correction, follow):
                        t = c.hear(q, Heard(q, question="day", relation="follow") if model else None)
                        self.assertIn(fact, " ".join(t["reply"]))
                        self.assertNotIn("hospital", " ".join(t["reply"]))

    def test_change_from_car_to_visit(self):
        c = Call(new_plan(), "night")
        c.hear("When is Tom coming?")
        self.assertIn("ten o'clock", c.hear("And the appointment itself?")["reply"][0])
        self.assertIn("St Mary", c.hear("And where exactly?")["reply"][0])
        self.assertEqual("now", c.hear("What time is it now?")["topic"])

    def test_missing_time_and_unknown_event_cannot_become_appointments(self):
        for first, second in (("Who is feeding the cat?", "At ten then?"),
                              ("When is lunch?", "What time does lunch finish?"),
                              ("When is the hospital?", "No, I meant the dentist.")):
            for model in (False, True):
                with self.subTest(first=first, model=model):
                    c = Call(new_plan(), "night")
                    c.hear(first)
                    for q in (second, "And what time?"):
                        t = c.hear(q, Heard(q, question="time", relation="follow") if model else None)
                        self.assertTrue(t["unknown"], t["reply"])
                        self.assertNotIn("hospital", " ".join(t["reply"]))

    def test_family_and_alarm_still_own_their_turns(self):
        c = Call(new_plan(), "night")
        c.hear("When is lunch?")
        self.assertEqual("Arthur", c.hear("Where's Arthur?")["by"]["about"])
        self.assertTrue(c.hear("I've just fallen. No, I meant the car.")["woke"])

    def test_named_event_and_time_then_calendar_comparison(self):
        for day, link in (("Friday", "same day"), ("Thursday", "next day"), ("Saturday", "next day")):
            for query in ("Is my eye test a different day from that?", "Is the hospital the day after that?"):
                plan = new_plan()
                plan["carer"].update(who="June", day=day, time="8:30")
                c = Call(plan, "night")
                self.assertIn("your home", c.hear("Do I go over to June's tomorrow or does she come to me?")["reply"][0])
                self.assertIn("half past eight", c.hear("Nine-ish? Wait, what time did we actually say?")["reply"][0])
                lines = c.hear(query, Heard("", question="interval"))["reply"]
                self.assertIn(link, " ".join(lines))
                self.assertIn("hospital" if day == "Saturday" else "June", lines[0])

    def test_unknown_time_prevents_comparison_but_not_a_subject_change(self):
        for follow in ("Will that be before Tom arrives?", "Would she be done by the time my lift comes?"):
            c = Call(new_plan(), "night")
            c.hear("Who feeds the cat?")
            self.assertTrue(c.hear("What time will she be here?")["unknown"])
            self.assertTrue(c.hear(follow, Heard("", question="pickup"))["unknown"])
            self.assertIn("Tom", c.hear("Who is picking me up?")["reply"][0])

    def test_lunch_place_and_time_despite_an_unsupported_guess(self):
        plan = new_plan()
        plan["lunch"].update(who="Anne", time="1:00")
        c = Call(plan, "night")
        c.hear("What are we doing with Anne this week?")
        self.assertIn("Anne's home", " ".join(c.hear("Hers or mine?", Heard("", question="unsupported"))["reply"]))
        self.assertIn("one o'clock", c.hear("Was it noon or a bit later?")["reply"][0])

    def test_destination_is_not_current_location(self):
        c = Call(new_plan(), "night")
        c.hear("Am I still going for my eyes on Tuesday?", Heard("", question="now"))
        self.assertIn("St Mary", c.hear("Where do I need to go for that?")["reply"][0])
        self.assertIn("quarter past nine", " ".join(c.hear("When do I go in? Sorry, when is Tom collecting me?")["reply"]))
        self.assertEqual(c.hear("Where am I?")["topic"], "where")

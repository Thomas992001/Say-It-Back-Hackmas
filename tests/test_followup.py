"""An unnamed time may refer back exactly one turn. A new event must stay teachable.

Check both rule routing and an independently wrong model topic. Only accept
replies naming the intended event without answering for an unrelated one.
"""
import unittest

from sayitback.call import Call
from sayitback.family import new_plan
from sayitback.followup import resolve
from sayitback.listen import Heard


class Followup(unittest.TestCase):
    def test_compare_from_calendar(self):
        plan = new_plan()
        for first in ("Thursday", "Saturday"):
            plan["carer"]["day"] = first
            c = Call(plan, "night")
            t = c.hear("Which comes first, Priya or the eye clinic?",Heard("",question="unsupported"))
            self.assertIn("Friday", " ".join(t["reply"]))
            self.assertIn(first, " ".join(t["reply"]))
            self.assertIn("Priya" if first == "Thursday" else "hospital", t["reply"][0])
            t = c.hear("Which one is the same day as the cat?", Heard("",question="cat"))
            self.assertIn("hospital",t["reply"][0])

    def test_unique_visitor_overrides_unsupported_but_not_an_alert(self):
        c = Call(new_plan(), "night")
        self.assertEqual(c.hear("Who am I seeing tomorrow?",Heard("",question="unsupported"))["topic"],"carer")
        self.assertEqual(c.hear("Is she coming here?")["topic"],"carer")
        self.assertTrue(c.hear("Who am I seeing tomorrow? I've just fallen.")["woke"])
        d = Call(new_plan(), "night")
        self.assertIn("don't know", d.hear("What's the number on her house?")["reply"][0])
        self.assertIn("catch", d.hear("What's the number on her house?", unsure=True)["reply"][0])

    def test_known_visit_relative_to_lift(self):
        c = Call(new_plan(), "night")
        c.hear("Who's driving me?",Heard("",question="driver"))
        t=c.hear("What time's the visit the day before?", Heard("",question="previous_day"))
        self.assertIn("eleven", t["reply"][0])
        self.assertNotIn("hospital"," ".join(t["reply"]))

    def test_follow_up_about_different_day_and_home(self):
        for lunch_day, phrase in (("Saturday","next day"),("Friday","same day")):
            plan = new_plan()
            plan["lunch"]["day"]=lunch_day
            c = Call(plan, "night")
            c.hear("Where is the hospital?",Heard("",question="place"))
            t=c.hear("Are we having lunch that same day?",Heard("",question="lunch"))
            self.assertIn(phrase," ".join(t["reply"]))
        c=Call(new_plan(),"night")
        t=c.hear("Do I need to get ready for Priya in a few hours?",Heard("",question="ready"))
        self.assertIn("tomorrow"," ".join(t["reply"]))
        self.assertIn("your home", c.hear("Do I go anywhere to see her?",Heard("",question="unsupported"))["reply"][0])
        self.assertTrue(c.hear("Is she coming to lunch at Ruth's?",Heard("",question="unsupported"))["unknown"])

    def test_ordinary_questions_are_not_requests_to_get_ready(self):
        for question in ("What do I take in my tea?", "What do I finish up with when I practise?"):
            self.assertTrue(Call(new_plan(),"night").hear(question)["unknown"])
        self.assertEqual(Call(new_plan(),"night").hear("Do I have to get up?")["topic"],"ready")

    def test_event_survives_one_short_question(self):
        cases = [
            ("What time is my hospital appointment?", "Oh, sorry, I meant what time am I being picked up for it?", "time", "pickup", "quarter past nine"),
            ("When’s Priya coming over?", "Is that tomorrow or the day after?", "day", "carer", "Thursday"),
            ("When’s Priya coming over?", "And what time is she due here?", "time", "carer", "eleven"),
            ("Who am I having lunch with?", "Is that before or after noon, and by how much?", "time", "lunch", "half past twelve"),
            ("Who is picking me up?", "And when is that?", "day", "pickup", "quarter past nine"),
        ]
        for first, second, guessed, topic, words in cases:
            for notes in (None, Heard(second, question=guessed, same=1)):
                with self.subTest(first=first, model=notes is not None):
                    call = Call(new_plan(), "night")
                    call.hear(first)
                    turn = call.hear(second, notes)
                    self.assertEqual(turn["topic"], topic)
                    self.assertIn(words, " ".join(turn["reply"]))
                    self.assertNotIn("hospital", " ".join(turn["reply"]).lower())

    def test_new_event_is_teachable(self):
        for text in ("When is the coffee morning?", "Who cancelled tomorrow's choir practice?",
                     "Is the book club still on Thursday?", "What time is my train?",
                     "What day is my appointment at the dentist?",
                     "When is the car picking me up for the opera?"):
            for notes in (None, Heard(text, question="day")):
                with self.subTest(text=text, model=notes is not None):
                    call = Call(new_plan(), "night")
                    call.hear("When is Priya coming?")
                    self.assertTrue(call.hear(text, notes)["unknown"])
                    self.assertTrue(call.hear("Is that tomorrow?", Heard("", question="day", same=1))["unknown"])

    def test_clock_and_named_events_are_new_topics(self):
        for text, topic in (("What time is it?", "now"), ("When is the hospital?", "day"),
                            ("When is Tom coming?", "pickup"), ("When is lunch?", "lunch")):
            call = Call(new_plan(), "night")
            call.hear("When is Priya coming?")
            self.assertEqual(call.hear(text)["topic"], topic, text)

    def test_alarm_is_unconditional(self):
        call = Call(new_plan(), "night")
        heard = Heard("And when is that?", flag="urgent", question="day")
        resolve(heard.said, heard, [{"topic": "lunch"}], call.plan, call.now)
        self.assertEqual((heard.flag, heard.question), ("urgent", "day"))

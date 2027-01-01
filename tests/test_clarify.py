"""Offline routing checks. No inference about what a speaker actually said."""
import datetime as dt
import unittest

from sayitback.clarify import prompt, route
from sayitback.family import NIGHT_AT, new_plan


class Clarification(unittest.TestCase):
    def setUp(self):
        self.plan = new_plan()
        self.now = NIGHT_AT
        self.calendar = [{"topic": "cat"}, {"topic": "other", "unknown": True,
                                            "said": "And what time would she do that?"}]
        self.pickup = "clarify:pickup"
        self.visitor = "clarify:visitor:Thursday"

    def ask(self, words, turns=()):
        return route(words, list(turns), self.plan, self.now)

    def test_repair_is_a_question_even_with_an_explicit_appointment(self):
        for words, turns in (
            ("What time is my appointment? Sorry, I mean my left.", [{"topic": "place"}]),
            ("When's the eye test? Or rather, my left.", []),
            ("What time's my clinic appointment — no, I meant my left!", [{"unknown": True}]),
            ("Sorry, I meant my left.", [{"topic": "time"}]),
        ):
            self.assertEqual(self.ask(words, turns), self.pickup, words)
        self.assertIn("picked up", prompt(self.pickup))

    def test_dated_arrival_needs_a_new_explicit_day(self):
        for words in ("I'm tomorrow. Sorry. He's coming around to my men.",
                      "I am Thursday, I meant they're calling round to my...",
                      "I’m Thursday. Actually she’s coming over to my er.",
                      "I'll tomorrow, or rather he is calling round to..."):
            self.assertEqual(self.ask(words, self.calendar), self.visitor, words)
        self.assertIn("Thursday", prompt(self.visitor))
        for topic in (self.visitor, self.pickup):
            self.assertEqual(prompt(topic).count("?"), 1)
            self.assertNotRegex(prompt(topic), r"Priya|Tom|eleven|nine|\d")

    def test_recheck_the_current_plan_without_fixed_days_or_names(self):
        self.now = dt.datetime(2027, 1, 10, 3, 15)  # Sunday
        self.plan["carer"].update(day="Monday", who="Val", time="8:25")
        words = "I'm tomorrow. Sorry, she's coming over to my..."
        topic = self.ask(words, self.calendar)
        self.assertEqual(topic, "clarify:visitor:Monday")
        self.assertIn("Monday", prompt(topic))
        self.assertEqual(self.ask("Yes, tomorrow please", [{"topic": topic}]), "carer")
        self.plan["carer"]["day"] = "Tuesday"
        self.assertEqual(self.ask("Yes", [{"topic": topic}]), "other")
        self.assertEqual(self.ask(words, self.calendar), "")
        self.assertEqual(self.ask(words.replace("tomorrow", "the day after tomorrow"), self.calendar),
                         "clarify:visitor:Tuesday")

    def test_conflicting_or_missing_entries_never_license_an_answer(self):
        words = "I'm tomorrow. Sorry, they're coming round."
        for event in ("lunch", "cat", "visit"):
            self.plan = new_plan()
            self.plan[event]["day"] = "Thursday"
            self.assertEqual(self.ask(words, self.calendar), "", event)
            self.assertEqual(self.ask("Yes", [{"topic": self.visitor}]), "other", event)
        self.plan = new_plan()
        self.plan["carer"].pop("who")
        self.plan["visit"].pop("pickup")
        self.assertEqual(self.ask(words, self.calendar), "")
        self.assertEqual(self.ask("When is the appointment? Sorry, my left"), "")
        for topic in (self.visitor, self.pickup):
            self.assertEqual(self.ask("Yep", [{"topic": topic}]), "other")

    def test_only_an_immediate_confirmation_can_select_the_fact(self):
        for topic, answer in ((self.pickup, "pickup"), (self.visitor, "carer")):
            turns = [{"topic": topic}]
            for words in ("Yes", "Yes, please!", "Yeah, that's right", "That’s what I meant.", "Aye"):
                self.assertEqual(self.ask(words, turns), answer, words)
            for words in ("No.", "No thanks", "Nope", "That's not what I meant", "Maybe",
                          "No, I didn't mean that", "No, not the lift", "No, on Friday", "Yes, Saturday"):
                self.assertEqual(self.ask(words, turns), "other", words)
            for other in ("lost", "lunch", "other", "now"):
                self.assertEqual(self.ask("Yes", turns + [{"topic": other}]), "")
            for flag in ("unsure", "unknown", "woke"):
                self.assertEqual(self.ask("Yes", [{"topic": topic, flag: True}]), "other")
            self.assertEqual(self.ask("Yes", [{"topic": topic, "by": {"about": "someone"}}]), "")
        self.assertEqual(self.ask("Yes, on Friday", [{"topic": self.pickup}]), "pickup")
        self.assertEqual(self.ask("Yes"), "")
        self.assertEqual(prompt("clarify:visitor:Not a weekday"), "")
        self.assertEqual(prompt("pickup"), "")

    def test_real_questions_and_changes_of_subject_go_to_the_listener(self):
        for words in ("No, I meant lunch.", "Yes, but who feeds the cat?", "When's my lift?",
                      "Who's coming round to mine tomorrow?", "Oh sorry, when's the appointment?",
                      "What time is my appointment? Sorry, I meant my lift.", "I don't need a lift.",
                      "I'm sorry, who's coming over?", "Tomorrow, sorry, she's coming round to mine.",
                      "Tomorrow, sorry, nobody's coming.", "I'm tomorrow. Sorry, he's not coming over.",
                      "I'm Thursday or Friday. Sorry, she's coming over.", "I'm tomorrow. Sorry, Max is coming over.",
                      "I left the keys on my left.", "I meant my left eye.", "Where's Arthur?", "Yes, call Ruth."):
            for turns in (self.calendar, [{"topic": self.pickup}], [{"topic": self.visitor}]):
                self.assertEqual(self.ask(words, turns), "", words)

    def test_known_destinations_and_new_people_are_not_garbled_speech(self):
        self.plan["family"].append("Max")
        self.plan["carer"]["who"] = "Ada"
        for destination in ("mine", "my house", "my flat", "my home", "my mum", "my dad", "my aunt",
                            "my wife", "my Max", "my Ada", "my arm", "my eyes", "my bank", "my gate",
                            "my other address", "52 West Street", "my side", "my aid", "my front door"):
            words = f"I'm tomorrow. Sorry, he's coming around to {destination}."
            self.assertEqual(self.ask(words, self.calendar), "", words)
        self.assertEqual(self.ask("Tomorrow, sorry, he's coming around to my...", self.calendar), "")
        self.assertEqual(self.ask("I'm tomorrow, he's coming around to my...", self.calendar), "")

    def test_no_weak_or_stale_antecedents(self):
        for words in ("I meant my left", "I'm tomorrow. Sorry, he's coming round."):
            for turns in ([], [{"topic": "where"}], [{"topic": "time", "by": {"about": "family"}}],
                          [{"topic": "time", "unknown": True}], [{"topic": "urgent", "woke": True}],
                          [{"topic": "time"}, {"unknown": True, "said": "What time does school end?"}],
                          self.calendar + [{"unknown": True, "said": "And when?"}]):
                self.assertEqual(self.ask(words, turns), "", (words, turns))

    def test_body_parts_danger_and_contact_requests_are_never_confirmations(self):
        for words in ("What time's my appointment? I mean my left arm's gone numb.",
                      "What time's my appointment? I mean my left. I fell.", "Sorry, my left eye hurts.",
                      "I can't feel my left.", "I'm tomorrow, sorry, he's coming round for my bank card.",
                      "Yes. I can't breathe.", "No, ring my daughter.", "Yes, I left the front door open.",
                      "Yes, but I don't know him.", "No, I've taken two lots of pills."):
            for turns in (self.calendar, [{"topic": "time"}], [{"topic": self.pickup}], [{"topic": self.visitor}]):
                self.assertEqual(self.ask(words, turns), "", words)

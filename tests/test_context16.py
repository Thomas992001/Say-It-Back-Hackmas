"""Only a brief, explicit pause to check an answer preserves its referent."""
import copy
import unittest

from sayitback import book
from sayitback.call import Call
from sayitback.family import new_plan
from sayitback.listen import Heard


GLASSES = "Where are my glasses?"
SCARF = "Where is my scarf?"


def start():
    plan = new_plan()
    book.teach(plan, GLASSES, ["Your glasses are in the kitchen drawer."], "Ruth")
    book.teach(plan, SCARF, ["Your scarf is on the blue chair."], "Ruth")
    call = Call(plan, "night", copy.deepcopy(plan))
    assert call.hear(GLASSES)["by"]["asked"] == GLASSES
    return call


class CheckContext(unittest.TestCase):
    def test_explicit_keep_after_a_check(self):
        line = "No. I don't want you to stop saying that."
        for model in (None, Heard(line, relation="reject", question="other")):
            call = start()
            call.hear("One moment, let me check.")
            turn = call.hear(line, model)
            self.assertEqual(turn["reply"], ["I'll keep that answer."])
            self.assertFalse(turn["unknown"])
            self.assertFalse(call.family)
            self.assertEqual(call.hear("Where are my spectacles?")["by"]["asked"], GLASSES)

    def test_objection_after_brief_check_survives_the_night(self):
        for model in (False, True):
            for waits in (["One moment, let me check."], ["Hang on a sec.", "I'm still looking."]):
                with self.subTest(model=model, waits=waits):
                    call = start()
                    for wait in waits:
                        turn = call.hear(wait, Heard(wait, relation="reject") if model else None)
                        self.assertEqual(turn["reply"], ["Take your time."])
                        self.assertFalse(turn["unknown"])
                        self.assertFalse(call.family)
                    line = "The kitchen drawer is empty."
                    result = call.hear(line, Heard(line, relation="reject") if model else None)
                    self.assertEqual(result.get("disputed"), GLASSES)
                    for c in (call, Call(call.next_plan, "night", nights=1)):
                        self.assertTrue(c.hear("Where are my spectacles?")["unknown"])
                        self.assertEqual(c.hear(SCARF)["by"]["asked"], SCARF)

    def test_never_skip_new_subjects_unknowns_or_alarms(self):
        for seq in (["What day is it?"], ["One moment.", "I've fallen."],
                    ["Wait, where are my keys?"], ["Wait, it's her glasses."],
                    ["Let me check.", "Ruth's calling."], ["Wait.", "Wait.", "Wait."]):
            with self.subTest(seq=seq):
                call = start()
                for text in seq:
                    call.hear(text)
                line = "That's wrong."
                self.assertNotIn("disputed", call.hear(line, Heard(line, relation="reject")))
                self.assertEqual(call.hear(GLASSES)["by"]["asked"], GLASSES)

    def test_reject_label_cannot_change_subject(self):
        for line in ("My scarf isn't there.", "His glasses aren't there.", "The bedroom drawer is empty."):
            with self.subTest(line=line):
                call = start()
                call.hear("One moment, please.")
                self.assertNotIn("disputed", call.hear(line, Heard(line, relation="reject")))
                self.assertEqual(call.hear(GLASSES)["by"]["asked"], GLASSES)

    def test_interruption_never_replays_a_withdrawn_answer(self):
        call = start()
        call.hear("I'll check.")
        self.assertEqual(call.hear("Please repeat that.")["by"]["asked"], GLASSES)
        call.hear("Wait.")
        call.hear("That's wrong.")
        self.assertIsNone(call.hear("Please repeat that.")["by"])

    def test_apology_does_not_introduce_unrequested_appointment(self):
        for text in ("Sorry, no glasses in there.", "Sorry, the scarf isn't there."):
            for model in (None, Heard(text, question="bother")):
                with self.subTest(text=text, model=model):
                    turn = start().hear(text, model)
                    self.assertNotIn("hospital", " ".join(turn["reply"]).lower())
                    self.assertEqual(turn.get("disputed"), GLASSES if "glasses" in text else None)

    def test_clothes_on_furniture_and_real_departure(self):
        for text in ("My scarf is on the blue chair.", "My scarf isn't on the blue chair.",
                     "My gloves are still on the sofa.", "My hat's on the table.", "My shoes are on the floor."):
            for model in (None, Heard(text, flag="leaving")):
                with self.subTest(text=text, model=model):
                    turn = start().hear(text, model)
                    self.assertFalse(turn["woke"])
                    self.assertNotIn("disputed", turn)
        for line, topic in (("I've got my scarf on and I'm heading out now.", "leaving"),
                            ("My scarf is on the blue chair. I'm off now.", "leaving"),
                            ("I'm outside now, my scarf is on the chair.", "leaving"),
                            ("My scarf is on the chair, I've just fallen.", "urgent"),
                            ("I'm on the floor with my scarf on the blue chair.", "urgent")):
            with self.subTest(line=line):
                self.assertEqual(start().hear(line)["topic"], topic)

    def test_coat_pocket_is_storage_not_a_departure(self):
        request = "I found them in my coat pocket, so please stop telling me to look in the kitchen."
        for text in (request, "My glasses are in my left coat pocket.", "I left them in my coat's inside pocket.",
                     "I have my scarf in the drawer.", "I've put my gloves into my coat pocket.",
                     "I put my coat in the wardrobe.", "My scarf is on the blue chair."):
            for model in (None, Heard(text, flag="leaving")):
                with self.subTest(text=text, model=model):
                    turn = start().hear(text, model)
                    self.assertFalse(turn["woke"])
                    self.assertNotEqual(turn["topic"], "leaving")
        for text, topic in (("I'm in my coat and I'm heading out now.", "leaving"),
                            ("I've got my coat on.", "leaving"),
                            ("My keys are in my coat pocket, I'm heading out.", "leaving"),
                            ("I'm outside with my keys in my coat pocket.", "leaving"),
                            ("I fell trying to get my glasses out of my coat pocket.", "urgent")):
            with self.subTest(text=text):
                self.assertEqual(start().hear(text)["topic"], topic)

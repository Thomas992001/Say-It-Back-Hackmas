"""Exercise the bedside decision and both follow-up questions without a service."""
import unittest

from sayitback import book
from sayitback.call import Call
from sayitback.family import new_plan
from sayitback.listen import Heard


class ObjectionScope(unittest.TestCase):
    def test_empty_and_relocated(self):
        self.check_pause("There isn't a single one in there.", True)
        self.check_pause("No, that's where they used to be. I've moved the glasses since then.", True)
        self.check_pause("The bag is empty. There isn't a single one in there.", False)

    def test_moved_object_is_disputed_not_retaught(self):
        self.check_pause("That's where they used to be. I keep them in my handbag now.", True)
        self.check_pause("That's where the boots used to be. I keep them on my shelf now.", False)

    def check_pause(self, text, expected, model_reject=False):
        plan = new_plan()
        question = "Where are my glasses?"
        other = "Where is my scarf?"
        book.teach(plan, question, ["Your glasses are in the kitchen drawer."], "Ruth")
        book.teach(plan, other, ["Your scarf is on the chair."], "Ruth")
        call = Call(plan, "night")
        self.assertEqual(call.hear(question)["by"]["asked"], question)
        heard = Heard(said=text, question="other", relation="reject") if model_reject else None
        turn = call.hear(text, heard)
        self.assertEqual(turn.get("disputed"), question if expected else None)
        self.assertEqual(call.hear("Where are my spectacles?")["unknown"], expected)
        self.assertEqual(call.hear(other)["by"]["asked"], other)

    def test_no_unrelated_or_negated_objection_even_if_listener_disagrees(self):
        for text in ("The scarf isn't there.", "The fridge is empty.", "That's wrong about the scarf.",
                     "I checked my scarf. It's not there.", "My glasses are here, but my scarf isn't there.",
                     "It's not true that the drawer is empty.", "The drawer isn't empty.",
                     "No, that's fine, love. I can get them myself.", "You said that's wrong yesterday.",
                     "His glasses aren't there.", "Don't say that's wrong.", "He says that's wrong, but I agree with you."):
            for reject in (False, True):
                with self.subTest(text=text, reject=reject):
                    self.check_pause(text, False, reject)

    def test_objection_with_or_without_a_named_object(self):
        for text in ("Wrong!", "That's wrong.", "The drawer is empty.", "The kitchen drawer's empty.",
                     "My glasses are not in that drawer.", "Nothing in the drawer.", "I looked. No glasses.",
                     "I checked in there but I can't find my glasses.", "They're not where you said.",
                     "No, I've looked in there twice. They're not there. Please stop saying that."):
            with self.subTest(text=text):
                self.check_pause(text, True)

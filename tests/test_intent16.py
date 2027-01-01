"""Conservative objections to an individual, approved family answer."""
import unittest

from sayitback.rehearsal import disposition, rejection_refers_to


class AnswerIntent(unittest.TestCase):
    answer = dict(asked=["Where are my glasses?"], say=["Your glasses are in the kitchen drawer."])

    def check(self, expected, *sentences):
        for said in sentences:
            with self.subTest(said=said):
                self.assertEqual(disposition(said, self.answer), expected)
                for hint in (False, True):
                    self.assertEqual(rejection_refers_to(said, self.answer, model_reject=hint), expected == "pause")

    def test_explicit_objections_with_extra_context(self):
        self.check("pause",
                   "Stop telling me they're in the kitchen drawer.",
                   "Quit telling me to look in there.",
                   "I've looked twice and all I see is cutlery.",
                   "I've looked there twice. Please stop.",
                   "Stop. Please, stop.",
                   "I emptied it this morning. They are not in there.",
                   "No glasses in the kitchen drawer.",
                   "Sorry, no glasses in there.",
                   "Please don't say that again.")

    def test_preserve_the_last_correction(self):
        self.check("keep",
                   "No. I don't want you to stop saying that.",
                   "I'm not asking you to stop.",
                   "I thought the drawer was empty, but I just found them in it.",
                   "I thought the drawer was empty, but I found my glasses in it.",
                   "That was wrong yesterday, but today the glasses are right there.",
                   "Please stop saying that, actually keep it.",
                   "That's wrong. Wait, I found my spectacles.")
        self.check("pause", "They were right there. But now the drawer is empty.")

    def test_wrong_drawer_is_not_enough(self):
        self.check("keep",
                   "The kitchen drawer has my glasses. The bedroom drawer is empty.",
                   "The bedroom drawer is empty.",
                   "My glasses aren't in the living room drawer.",
                   "The scarf drawer is empty.",
                   "The other drawer is empty.")

    def test_questions_and_reported_speech(self):
        self.check("uncertain", "Why did you stop saying that?", "Did I ask you to stop saying that?",
                   "I'm not sure you should stop saying that.")
        self.check("keep", "I never asked you to stop saying that.")
        self.check("pause", "Don't keep telling me that.", "Would you please stop saying that?")
        self.check("uncertain", "The kitchen drawer is empty? Are you sure?",
                   "What happens when the drawer is empty?",
                   "I thought it was empty.")
        self.check("keep", "She said the kitchen drawer is empty.",
                   "I did not say the answer is wrong.", 'He wrote "Stop telling me that."')

    def test_relocated_item_and_final_instruction(self):
        self.check("pause",
                   "I found them in my coat pocket, so please stop telling me to look in the kitchen.",
                   "Actually, they're on my bedside table now.",
                   "They're in my handbag instead.")
        self.check("keep",
                   "My keys are on my bedside table now.",
                   "Actually, they're in the kitchen drawer now.",
                   "I found them in my coat pocket, so please stop talking about the scarf.")

    def test_indirect_objections(self):
        self.check("pause",
                   "I'd rather you didn't tell me that again.",
                   "I pulled it all the way out. There's nothing in it.",
                   "You were wrong about the glasses.",
                   "I've looked in there twice already. Nothing.",
                   "I've had a look. No luck.")
        self.check("keep", "You were wrong about the keys.", "I checked the bag. Nothing.")

    def test_chair_objection_only_affects_scarf(self):
        scarf = dict(asked=["Where is my scarf?"], say=["Your scarf is on the blue chair."])
        for words in ("That's funny, I'm sitting in that chair and there's no scarf here.",
                      "There's nothing on the chair."):
            with self.subTest(words=words):
                self.assertEqual(disposition(words, scarf), "pause")
                self.check("keep", words)

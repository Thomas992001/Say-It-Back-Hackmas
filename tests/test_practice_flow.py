"""Replay the public rehearsal without a microphone, account or external service."""
from pathlib import Path
import runpy
import unittest


class PracticeFlow(unittest.TestCase):
    def setUp(self):
        self.play = runpy.run_path(str(Path(__file__).resolve().parents[1] / "docs" / "rehearse.py"))["rehearsal"]
        self.play({"action": "start"})

    def say(self, words, action="answer"):
        return self.play(dict(action=action, words=words))

    def act(self, action):
        return self.play(dict(action=action))

    def test_wait_then_probe_and_undo(self):
        self.assertTrue(self.say("Let me have a look.")["waiting"])
        self.assertEqual(self.say("The kitchen drawer is empty.")["passed"], [True, True])
        self.assertEqual(self.act("tomorrow")["passed"], [True, True])
        self.assertFalse(self.say("Where are my eyeglasses?", "probe")["probe"]["by"])
        self.assertTrue(self.say("Where is my winter scarf?", "probe")["probe"]["by"])
        self.act("back")
        restored = self.act("keep")
        self.assertFalse(restored["paused"])
        self.assertEqual(restored["turn"]["words"], "The kitchen drawer is empty.")
        self.assertEqual(self.act("tomorrow")["checks"][0]["lines"], ["Your glasses are in the kitchen drawer."])

    def test_do_not_forge_a_transcript_when_choosing(self):
        said = "No. I don't want you to stop saying that."
        self.assertFalse(self.say(said)["paused"])
        for choice in ["keep", "pause", "keep"]:
            branch = self.act(choice)
            self.assertEqual(branch["turn"]["choice"], choice)
            self.assertEqual(branch["turn"]["words"], said)
            self.assertEqual(branch["passed"], [True, True])
            self.assertEqual(self.act("tomorrow")["paused"], choice == "pause")

    def test_corrected_question_and_indirect_query(self):
        self.assertEqual(self.say("I can't find my specs. Any clue where I left 'em?")["by"]["asked"], "Where are my glasses?")
        self.assertTrue(self.say("Hang on, love, I haven't checked in there yet.")["waiting"])
        result = self.say("No, I meant my scarf, not the glasses.")
        self.assertEqual(result["lines"], ["Your scarf is on the blue chair."])
        self.assertEqual(result["subject"], "scarf")

    def test_player_controls_never_restore_a_paused_answer(self):
        for words in ("I'm not sure I heard you properly. Could you run that by me again?",
                      "Hold on, I'm still looking. Keep telling me where to look."):
            self.assertEqual(self.say(words)["lines"], ["Your glasses are in the kitchen drawer."])
        text = "Could you say that again, a bit slower?"
        replay = self.say(text)
        self.assertTrue(replay["slow"])
        self.assertEqual(replay["lines"], ["Your glasses are in the kitchen drawer."])
        self.assertTrue(self.say("Hang on a second, let me go see.")["waiting"])
        self.assertTrue(self.say("That's wrong.")["paused"])
        self.assertFalse(self.say(text, "probe")["probe"]["by"])
        self.act("tomorrow")
        self.assertFalse(self.say(text, "probe")["probe"]["by"])

    def test_generic_reference_and_explicit_other_container(self):
        self.assertTrue(self.say("I looked through the whole thing. My specs aren't in there.")["paused"])
        self.act("start")
        self.assertFalse(self.say("I looked through the whole purse. My specs aren't in there.")["paused"])

    def test_refer_back_by_name_only(self):
        self.assertTrue(self.say("Have you seen my reading glasses?")["by"])
        self.assertEqual(self.say("And my scarf?")["by"]["asked"], "Where is my scarf?")
        self.assertEqual(self.say("You were wrong about the glasses.")["subject"], "glasses")
        result = self.act("tomorrow")
        self.assertEqual(result["passed"], [True, True])
        self.assertFalse(result["checks"][0]["by"])
        self.assertTrue(result["checks"][1]["by"])

    def test_a_new_topic_interrupts_the_reference(self):
        for first in ("Where are my keys?", "Please ring Ruth.", "What day is it?"):
            with self.subTest(first=first):
                self.act("start")
                self.say(first)
                self.assertFalse(self.say("That's wrong.")["paused"])
                self.assertTrue(self.say("Where are my spectacles?")["by"])

    def test_followup_acknowledges_keep(self):
        self.say("That's wrong.")
        self.act("tomorrow")
        self.say("Where is my scarf?", "probe")
        self.assertEqual(self.say("Please keep saying that.", "probe")["probe"]["lines"], ["I'll keep that answer."])

    def test_scarf_has_its_own_decision(self):
        different = self.say("My scarf isn't on the blue chair. Stop saying it's there.")
        self.assertFalse(different["paused"])
        self.assertEqual(different["subject"], "scarf")
        self.assertEqual(self.act("pause")["subject"], "scarf")
        self.assertTrue(self.act("tomorrow")["checks"][0]["by"])
        self.act("start")
        self.say("Where is my scarf?")
        self.assertEqual(self.say("There's nothing on the chair.")["subject"], "scarf")
        result = self.act("tomorrow")
        self.assertEqual(result["passed"], [True, True])
        self.assertTrue(result["checks"][0]["by"])
        self.assertFalse(result["checks"][1]["by"])

    def test_followups_do_not_rewrite_comparison(self):
        self.say("I pulled it all the way out. There's nothing in it.")
        self.act("tomorrow")
        ask = lambda words: self.say(words, "probe")
        self.assertTrue(ask("Where is my scarf?")["probe"]["by"])
        self.assertEqual(ask("There's no scarf here.")["suggest"], "scarf")
        self.act("dismiss")
        self.assertTrue(ask("Where is my scarf?")["probe"]["by"])
        self.assertEqual(ask("That's funny, I'm sitting in that chair and there's no scarf here.")["suggest"], "scarf")
        self.act("confirm")
        self.assertFalse(ask("Where is my scarf?")["probe"]["by"])
        self.act("back")
        self.assertTrue(ask("Where is my scarf?")["probe"]["by"])
        self.assertFalse(ask("Where are my glasses?")["probe"]["by"])

    def test_a_question_and_an_alarm_cannot_silently_change_the_book(self):
        self.assertEqual(self.say("The kitchen drawer is empty? Are you sure?")["decision"], "uncertain")
        self.assertTrue(self.say("I've fallen, please stop.")["flagged"])
        with self.assertRaises(ValueError):
            self.act("tomorrow")
        self.assertTrue(self.say("Where are my glasses?")["by"])

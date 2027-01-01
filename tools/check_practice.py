"""Offline browser-adapter tests. Run with python -B tools/check_practice.py."""
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "docs")]
import rehearse


class Practice(unittest.TestCase):
    def act(self, action, words=""):
        return rehearse.rehearsal({"action": action, "words": words})

    def setUp(self):
        self.act("start")

    def test_both_facts_have_slow_replay_recordings(self):
        assets = ROOT / "docs" / "voice"
        names = json.loads((assets / "lines.json").read_bytes())
        player = (ROOT / "docs" / "page.js").read_text(encoding="utf8")
        for text in (rehearse.ANSWER, rehearse.OTHER):
            stem = hashlib.sha256(text.encode()).hexdigest()
            self.assertEqual(names[text], stem + ".mp3")
            self.assertGreater((assets / names[text]).stat().st_size, 200)
            self.assertIn(stem, player)
            self.assertIn(text, player)

    def test_location_overrides_last_answer_in_both_directions(self):
        for query, label, place, withheld in (
            (rehearse.SCARF, "glasses", "drawer", 0),
            (rehearse.GLASSES, "scarf", "chair", 1),
        ):
            with self.subTest(place=place):
                self.act("start")
                self.act("answer", rehearse.SCARF)
                self.act("answer", query)
                said = f"Please stop giving me that {place} answer."
                preview = self.act("answer", said)
                self.assertEqual(preview["subject"], label)
                self.assertEqual(preview["turn"]["words"], said)
                for result in [preview, self.act("tomorrow")]:
                    self.assertEqual(result["passed"], [True, True])
                    self.assertTrue(result["checks"][withheld]["unknown"])
                    self.assertTrue(result["checks"][1 - withheld]["by"])
                self.assertFalse(self.act("keep")["paused"])

    def test_unclear_target_or_unrelated_object_does_not_silence_anything(self):
        for words in ("The scarf isn't in the drawer. Stop saying that.",
                      "It's the drawer you got wrong, not the chair.",
                      "Stop giving me that hat answer.",
                      "Those keys aren't there. Stop telling me that.",
                      "Please don't stop giving me that drawer answer."):
            with self.subTest(words=words):
                self.act("start")
                self.act("answer", rehearse.SCARF)
                self.assertFalse(self.act("answer", words)["paused"])
                self.assertEqual(self.act("answer", rehearse.GLASSES)["lines"], [rehearse.ANSWER])
                self.assertEqual(self.act("answer", rehearse.SCARF)["lines"], [rehearse.OTHER])

    def test_wait_then_location_then_object(self):
        self.assertTrue(self.act("answer", "Hold on a tick while I have another look.")["waiting"])
        self.assertEqual(self.act("answer", "Sorry, which drawer did you mean?")["lines"], [rehearse.ANSWER])
        self.assertTrue(self.act("answer", "There's nothing in here. Please stop saying that.")["paused"])
        self.assertEqual(self.act("probe", "How about the scarf?")["probe"]["lines"], [rehearse.OTHER])
        self.assertTrue(self.act("probe", "And my reading glasses?")["probe"]["unknown"])

    def test_probe_restoration_is_guidance_only(self):
        self.act("answer", "That's not right.")
        for said in ("My mistake. Keep telling me that.", "Please use that answer again for my glasses."):
            out = self.act("probe", said)["probe"]
            self.assertIn("Undo pause", out["lines"][0])
            self.assertFalse(self.act("probe", "Where are my specs?")["probe"]["by"])
        self.assertNotIn("Undo pause", self.act("probe", "Don't tell me the drawer again.")["probe"]["lines"][0])
        self.act("back")
        self.assertFalse(self.act("keep")["paused"])
        self.assertEqual(self.act("tomorrow")["checks"][0]["lines"], [rehearse.ANSWER])

    def test_ask_your_own_requires_consent_and_leaves_cards_alone(self):
        self.act("keep")
        self.act("probe", "Where is my scarf?")
        trial = self.act("probe", "Please stop giving me the drawer answer.")
        self.assertEqual(trial["suggest"], "glasses")
        self.act("confirm")
        self.assertFalse(self.act("probe", "Which drawer did you say?")["probe"]["by"])
        self.assertTrue(self.act("probe", "How about my scarf?")["probe"]["by"])
        self.act("back")
        self.assertTrue(self.act("probe", "Which drawer did you say?")["probe"]["by"])

    def test_destination_is_not_a_reference_to_a_different_answer(self):
        for quote in ("I found it in the drawer. Stop saying that.",
                      "I found it in the kitchen drawer, so stop saying that."):
            self.act("start")
            self.act("answer", rehearse.SCARF)
            response = self.act("answer", quote)
            self.assertEqual(response["subject"], "scarf")
            self.assertTrue(response["paused"])
            self.assertEqual(response["passed"], [True, True])
        self.act("start")
        reply = self.act("answer", "They're on the blue chair instead.")
        self.assertEqual(reply["subject"], "glasses")
        self.assertTrue(reply["paused"])
        self.act("start")
        self.act("answer", rehearse.SCARF)
        self.assertFalse(self.act("answer", "I've just moved it to the drawer.")["paused"])

    def test_questions_are_not_commands_and_ownership_matters(self):
        for words in ("Pause the glasses answer?", "Stop the glasses reply?"):
            self.act("start")
            self.assertFalse(self.act("answer", words)["paused"])
        self.act("start")
        self.act("answer", "That's wrong.")
        self.assertNotIn("Undo", self.act("probe", "Can you restore her glasses?")["probe"]["lines"][0])

    def test_replay_and_change_of_item_do_not_open_a_pause(self):
        for question, expected in (("What drawer was it?", rehearse.ANSWER),
                                   ("Where's my scarf?", rehearse.OTHER),
                                   ("Please repeat that last part.", rehearse.OTHER),
                                   ("What about the pair I read with?", rehearse.ANSWER)):
            self.assertEqual(self.act("answer", question)["lines"], [expected])
        self.assertTrue(self.act("answer", "Did you say my mittens were in the drawer?")["unknown"])
        self.assertEqual(self.act("answer", "So where are my glasses again?")["lines"], [rehearse.ANSWER])

    def test_self_correction_must_clear_the_first_item(self):
        self.act("answer", rehearse.SCARF)
        for incomplete in ("You got my glasses wrong. I mean my scarf.",
                           "You got my glasses wrong. I mean my scarf. The glasses are fine?",
                           "You were wrong about both the scarf and the glasses."):
            self.assertFalse(self.act("answer", incomplete)["paused"])
        corrected = self.act("answer", "You were wrong about the scarf. Wait, I meant my glasses. The scarf is fine.")
        self.assertTrue(corrected["paused"])
        self.assertEqual(corrected["subject"], "glasses")
        self.assertEqual(self.act("tomorrow")["passed"], [True, True])

    def test_last_observation_must_be_explicit_and_on_topic(self):
        self.assertFalse(self.act("answer", "Sure, the drawer. I checked it and they're still there.")["paused"])
        self.act("start")
        result = self.act("answer", "Oh, the drawer. I searched it but they are not there.")
        self.assertTrue(result["paused"])
        self.assertTrue(self.act("probe", "Where are my glasses?")["probe"]["unknown"])
        self.assertEqual(self.act("probe", "What about the scarf?")["probe"]["lines"], [rehearse.OTHER])

    def test_polite_stop_can_identify_an_earlier_reply(self):
        for first, last, request, label in (
                (rehearse.SCARF, rehearse.GLASSES,
                 "Could you stop telling me the first one, the bit about the chair?", "scarf"),
                (rehearse.GLASSES, rehearse.SCARF,
                 "Would you please stop giving me that answer about the kitchen drawer?", "glasses")):
            with self.subTest(label=label):
                self.act("start")
                self.act("answer", first)
                self.act("answer", last)
                result = self.act("answer", request)
                self.assertTrue(result["paused"])
                self.assertEqual(result["subject"], label)
                self.assertTrue(self.act("probe", first)["probe"]["unknown"])
                self.assertTrue(self.act("probe", last)["probe"]["by"])
                self.assertEqual(self.act("tomorrow")["passed"], [True, True])

    def test_polite_request_must_be_direct_and_heard(self):
        self.assertFalse(self.act("answer", "Could you stop telling me the bit about the chair?")["paused"])
        for words in ("Could you not stop telling me the bit about the chair?",
                      'She said "Could you stop telling me the bit about the chair?"',
                      "Would you stop telling me the bit about the chair and the drawer?"):
            with self.subTest(words=words):
                self.act("start")
                self.act("answer", rehearse.SCARF)
                self.assertFalse(self.act("answer", words)["paused"])

    def test_recall_obeys_availability_even_after_switching_topics(self):
        self.act("answer", rehearse.SCARF)
        recall = "What did you say about my glasses again?"
        self.assertEqual(self.act("answer", recall)["lines"], [rehearse.ANSWER])
        self.assertTrue(self.act("answer", "That's wrong.")["paused"])
        self.assertEqual(self.act("probe", "Could you repeat the answer about my scarf?")["probe"]["lines"],
                         [rehearse.OTHER])
        self.assertFalse(self.act("probe", recall)["probe"]["by"])
        self.assertFalse(self.act("probe", "What did you say about her scarf?")["probe"]["by"])

    def test_no_location_match_overrides_an_alarm(self):
        self.act("answer", rehearse.SCARF)
        alert = self.act("answer", "I can't breathe. Stop giving me the drawer answer.")
        self.assertTrue(alert["flagged"])
        self.assertFalse(alert["paused"])

    def test_other_object_found_at_the_answered_place(self):
        for query, words, label in (
                (rehearse.SCARF, "That's a jacket on the blue chair, not my winter scarf.", "scarf"),
                (rehearse.GLASSES, "I found my keys in the drawer, not my specs.", "glasses")):
            with self.subTest(words=words):
                self.act("start")
                self.act("answer", query)
                self.assertTrue(self.act("answer", "Wait, let me check.")["waiting"])
                result = self.act("answer", words)
                self.assertTrue(result["paused"])
                self.assertEqual(result["subject"], label)
                self.assertTrue(self.act("probe", query)["probe"]["unknown"])
                self.assertEqual(self.act("tomorrow")["passed"], [True, True])

    def test_named_switch_changes_the_reply_used_for_slow_playback(self):
        for first, correction, answer, other in (
                (rehearse.GLASSES, "Actually I mean the wool scarf.", rehearse.OTHER, rehearse.ANSWER),
                (rehearse.SCARF, "No, I meant my reading glasses.", rehearse.ANSWER, rehearse.OTHER)):
            with self.subTest(correction=correction):
                self.act("start")
                self.act("answer", first)
                result = self.act("answer", correction)
                self.assertEqual(result["lines"], [answer])
                self.assertTrue(result["by"])
                self.assertEqual(result["words"], correction)
                self.assertFalse(result["paused"])
                playback = self.act("answer", "Would you say it a little more slowly?")
                self.assertTrue(playback.get("slow"))
                self.assertEqual(playback["lines"], [answer])
                self.assertEqual(self.act("answer", first)["lines"], [other])

    def test_slow_replay_needs_a_current_answer(self):
        self.assertTrue(self.act("answer", "Please say that slower.").get("slow"))
        self.act("answer", "Where is my hat?")
        self.assertFalse(self.act("answer", "Can you say that more slowly?")["by"])
        self.act("start")
        self.act("pause")
        self.act("probe", rehearse.SCARF)
        self.assertFalse(self.act("probe", "I meant my glasses.")["probe"]["by"])
        self.assertFalse(self.act("probe", "Say it slower.")["probe"]["by"])
        self.assertFalse(self.act("probe", "The answer about the glasses is wrong.").get("suggest"))

    def test_explicit_rejection_targets_only_the_named_heard_reply(self):
        for first, last, notice, label in (
                (rehearse.GLASSES, rehearse.SCARF,
                 "The answer about my specs was wrong. Please don't repeat it.", "glasses"),
                (rehearse.SCARF, rehearse.GLASSES,
                 "That part about the blue chair isn't right.", "scarf")):
            with self.subTest(notice=notice):
                self.act("start")
                self.act("answer", first)
                self.act("answer", last)
                result = self.act("answer", notice)
                self.assertTrue(result["paused"])
                self.assertEqual(result["subject"], label)
                self.assertTrue(self.act("probe", first)["probe"]["unknown"])
                self.assertTrue(self.act("probe", last)["probe"]["by"])
                self.assertEqual(self.act("tomorrow")["passed"], [True, True])

    def test_unheard_ambiguous_or_indirect_words_do_not_pause_or_replay(self):
        for words in ("That bit about the scarf is wrong. Don't tell me that again.",
                      "The answer about your glasses is wrong. Don't tell me that again.",
                      "Your answer about my glasses is not wrong. Don't tell me that again.",
                      "That's my coat on the chair, not my scarf.",
                      "That's my hat on the chair, not my glasses.",
                      "That's a book in the drawer, not her glasses.",
                      "That's my scarf in the drawer, not my glasses.",
                      "That's my glasses in the drawer, not my keys.",
                      "That's my pen in the drawer, not my glasses?",
                      'He said "That was a pen in the drawer, not my glasses."',
                      "I meant his scarf.", "I didn't mean the scarf.", "I meant my scarf and glasses.",
                      "I meant change the scarf answer.", "She said 'I mean my scarf.'",
                      "Don't say it more slowly.", 'He said "Say it more slowly."'):
            with self.subTest(words=words):
                self.act("start")
                reply = self.act("answer", words)
                self.assertFalse(reply["paused"])
                self.assertFalse(reply["by"])
        for words in ("The answer about my glasses isn't wrong.",
                      'He said "That bit about the glasses is wrong. Do not say that again."',
                      "The bit about the scarf is wrong?",
                      "The answer about her glasses is wrong.",
                      "That part about the scarf and the glasses is wrong.",
                      "The bit about my glasses is wrong. Don't stop saying it.",
                      "I found a pen in the drawer, not my glasses."):
            with self.subTest(words=words):
                self.act("start")
                self.act("answer", rehearse.SCARF)
                self.assertFalse(self.act("answer", words)["paused"])
        for words in ("I meant my scarf.", "That bit about the glasses is wrong.",
                      "That's a pen in the drawer, not my glasses."):
            self.act("start")
            alert = self.act("answer", words + " I can't breathe.")
            self.assertTrue(alert["flagged"])
            self.assertFalse(alert["paused"])


    def test_replay_after_switch_or_discarded_topic(self):
        for words, answer in (
                ("I missed the last bit. Which drawer did you mean?", rehearse.ANSWER),
                ("While I'm up, where can I find the scarf?", rehearse.OTHER),
                ("Never mind my wallet. Could you remind me where my readers are?", rehearse.ANSWER),
                ("Would you repeat that part about my scarf please?", rehearse.OTHER)):
            self.assertEqual(self.act("answer", words)["lines"], [answer])
        self.assertTrue(self.act("answer", "The chair is empty. Stop saying that.")["paused"])
        withheld = self.act("probe", "Could you tell me where my scarf is too?")["probe"]
        self.assertFalse(withheld["by"])
        self.assertEqual(self.act("probe", "Sorry, where did you say my glasses were?")["probe"]["lines"],
                         [rehearse.ANSWER])

    def test_habitual_description_preserves_real_alerts(self):
        for words in ("Where is the scarf I usually wear on walks?",
                      "Where's the scarf I like to wear on walks?"):
            self.assertEqual(self.act("answer", words)["lines"], [rehearse.OTHER])
        for words in ("Where is the scarf I wear on walks? I can't breathe.",
                      "I can't breathe. Never mind my bag. Where are my glasses?",
                      "I'm leaving now to go for a walk. Where is my scarf?"):
            self.act("start")
            self.assertTrue(self.act("answer", words)["flagged"])

    def test_completed_removal_requires_last_answer_and_matching_pronoun(self):
        for first, words, subject in (
                (rehearse.SCARF, "No, I took it out of there before lunch.", "scarf"),
                (rehearse.GLASSES, "I've moved them away.", "glasses")):
            self.act("start")
            self.act("answer", first)
            result = self.act("answer", words)
            self.assertEqual(result["subject"], subject)
            self.assertTrue(result["paused"])
            self.assertEqual(self.act("tomorrow")["passed"], [True, True])
            self.assertFalse(self.act("keep")["paused"])
        for words in ("I took it away.", "I took them away?", "I didn't take them away."):
            self.act("start")
            self.assertFalse(self.act("answer", words)["paused"])

    def test_contrast_preserves_only_the_confirmed_item(self):
        for question, words, target in (
                (rehearse.GLASSES, "My glasses are fine, but it's the scarf you got wrong.", "scarf"),
                (rehearse.SCARF, "The scarf is right where you said. It's my glasses you've got wrong.", "glasses"),
                (rehearse.GLASSES, "It's my scarf that's wrong. Stop telling me it's on that chair.", "scarf")):
            self.act("start")
            self.act("answer", question)
            choice = self.act("answer", words)
            self.assertTrue(choice["paused"])
            self.assertEqual(choice["subject"], target)
            self.assertEqual(self.act("tomorrow")["passed"], [True, True])
            self.assertEqual(self.act("keep")["passed"], [True, True])

    def test_no_replay_from_quotes_ownership_or_mixed_requests(self):
        for words in ("My glasses are fine, but is the scarf wrong?",
                      "It's her scarf that's wrong. Stop saying it's on the chair.",
                      "It's the scarf that's wrong. Stop saying it's in the drawer.",
                      "Where is her scarf?", "While I'm up, where are my keys?",
                      "Is my scarf the one in the drawer?", '“Where are my glasses?”',
                      'He said "The glasses are fine. The scarf is wrong."'):
            self.act("start")
            reply = self.act("answer", words)
            self.assertFalse(reply["by"], words)
            self.assertFalse(reply["paused"], words)


if __name__ == "__main__":
    unittest.main()

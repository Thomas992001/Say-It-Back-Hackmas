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


    def test_full_location_frame_distinguishes_wearing_from_lookup(self):
        for question, reply in (
                ("Do you know where I put my winter scarf?", rehearse.OTHER),
                ("Okay, was it the kitchen drawer for my specs?", rehearse.ANSWER),
                ("Yes, you had it right. I forgot which drawer.", rehearse.ANSWER),
                ("And my scarf? I need it for reading.", rehearse.OTHER),
                ("Hold on, I missed those last words. Where did Ruth say my glasses were?", rehearse.ANSWER),
                ("Could you say the last part? The radio was on.", rehearse.ANSWER)):
            with self.subTest(question=question):
                result = self.act("answer", question)
                self.assertFalse(result["paused"] or result["flagged"])
                self.assertEqual(result["lines"], [reply])

    def test_actual_alarm_has_priority_over_clothing_questions_and_disputes(self):
        for body in ("Any idea where I put my scarf?",
                     "You got my scarf right but my glasses are wrong.",
                     "My specs are fine but the bit about my scarf being on the chair is wrong."):
            for danger in ("I'm heading out now.", "I'm stepping outside.", "I can't breathe."):
                for words in (body + " " + danger, danger + " " + body):
                    self.act("start")
                    alert = self.act("answer", words)
                    self.assertTrue(alert["flagged"], words)
                    self.assertFalse(alert["paused"] or alert["by"])

    def test_direct_denial_blocks_renamed_repeats_without_changing_other_answer(self):
        for question, correction, target, muted, other in (
                (rehearse.SCARF, "You got my scarf right but my glasses are wrong.",
                 "glasses", "Where do my readers belong?", rehearse.OTHER),
                (rehearse.GLASSES, "I have cleared the drawer. No specs there.",
                 "glasses", "Where do my spectacles belong?", rehearse.OTHER),
                (rehearse.GLASSES, "I searched the drawer. Not a single pair of glasses there.",
                 "glasses", "Where are my specs?", rehearse.OTHER),
                (rehearse.SCARF, "The chair is completely bare.",
                 "scarf", "Where did I leave my scarf?", rehearse.ANSWER),
                (rehearse.SCARF, "That chair is quite bare. Quit telling me to look there.",
                 "scarf", "Any idea where I put the scarf?", rehearse.ANSWER),
                (rehearse.GLASSES, "You got my glasses right. It's the scarf you're wrong about.",
                 "scarf", "Where is my wool scarf, dear?", rehearse.ANSWER)):
            self.act("start")
            self.act("answer", question)
            choice = self.act("answer", correction)
            self.assertTrue(choice["paused"], correction)
            self.assertEqual(choice["subject"], target)
            result = self.act("probe", muted)["probe"]
            self.assertFalse(result["by"] or result["flagged"])
            self.assertEqual(self.act("probe", rehearse.SCARF if target == "glasses" else rehearse.GLASSES)["probe"]["lines"], [other])
            self.assertEqual(self.act("tomorrow")["passed"], [True, True])
            self.assertTrue(self.act("keep")["passed"] == [True, True])

    def test_second_denial_requires_a_separate_decision(self):
        self.act("pause")
        self.act("probe", rehearse.SCARF)
        change = self.act("probe", "I cleared the chair. No scarf there.")
        self.assertEqual(change["suggest"], "scarf")
        self.act("dismiss")
        self.assertEqual(self.act("probe", rehearse.SCARF)["probe"]["lines"], [rehearse.OTHER])
        self.assertFalse(self.act("probe", rehearse.GLASSES)["probe"]["by"])

    def test_incomplete_or_conflicting_frames_do_not_grant_permission(self):
        for words in ("Did you say the bedroom drawer for my scarf?",
                      "I checked the drawer. No, glasses there.", "I checked the drawer. No, specs!",
                      "Where are her glasses, dear?", "Where's my scarf? I mean the boots.",
                      "I checked his drawer. No glasses there.", "If the chair is bare, stop.",
                      "I didn't check the drawer. Are you sure it's bare?",
                      "The scarf and glasses are both wrong.", "Where is my second scarf?"):
            self.act("start")
            answer = self.act("answer", words)
            self.assertFalse(answer["paused"] or answer["by"], words)


    def test_topic_and_last_delivery_are_independent(self):
        a = self.act
        self.assertEqual(a("answer", "Where did you say they were?")["lines"], [rehearse.ANSWER])
        self.assertFalse(a("answer", "What material is my scarf?")["by"])
        self.assertIsNone(rehearse.phone.dialogue.last)
        self.assertEqual(rehearse.phone.dialogue.topic, rehearse.SCARF)
        self.assertEqual(a("answer", "Where can I find it?")["lines"], [rehearse.OTHER])
        self.assertFalse(a("answer", "Where are those?")["by"])

    def test_replacement_has_one_final_subject(self):
        for phrase, result in (
                ("Where is my scarf? Sorry, I mean my readers.", rehearse.ANSWER),
                ("Where are my glasses? Actually, where is my scarf?", rehearse.OTHER),
                ("Never mind my scarf. Where are my specs now?", rehearse.ANSWER)):
            self.act("start")
            reply = self.act("answer", phrase)
            self.assertEqual(reply["lines"], [result])
            self.assertFalse(reply["paused"])
            self.assertEqual(reply["words"], phrase)
            self.assertEqual(self.act("answer", "Say that slower.")["lines"], [result])

    def test_missing_and_outside_items_cannot_inherit_a_location(self):
        for question in ("Where are my slippers?", "What about her scarf?",
                         "Where are my glasses? I mean my boots.", "Where is my scarf pin?"):
            self.act("start")
            result = self.act("answer", question)
            self.assertFalse(result["by"] or result["paused"])
            self.assertFalse(self.act("answer", "Where are they?")["by"])
        self.act("answer", "Where are my keys?")
        self.assertEqual(self.act("answer", "I meant my scarf.")["lines"], [rehearse.OTHER])

    def test_correction_cannot_change_question_type_or_reassign_there(self):
        for prior, change in (("What colour is my scarf?", "Sorry, I meant my glasses."),
                              ("Where is her scarf?", "I mean the scarf."),
                              ("Where is my scarf?", "I removed my glasses from there."),
                              ("Could my glasses be on the bed?", "I took my glasses from there.")):
            self.act("start")
            self.act("answer", rehearse.SCARF)
            self.act("answer", prior)
            result = self.act("answer", change)
            self.assertFalse(result["by"] or result["paused"], change)
            self.assertEqual(self.act("answer", rehearse.GLASSES)["lines"], [rehearse.ANSWER])

    def test_checked_absence_after_switch_does_not_silence_other_item(self):
        self.act("answer", "Where are my specs? Oh, I meant the scarf.")
        p = self.act("answer", "I've checked and it's not there anymore.")
        self.assertTrue(p["paused"])
        self.assertEqual(p["subject"], "scarf")
        self.assertEqual(p["passed"], [True, True])
        self.assertFalse(self.act("probe", "Where is it?")["probe"]["by"])
        self.assertEqual(self.act("probe", "Where are my spectacles?")["probe"]["lines"], [rehearse.ANSWER])
        self.assertFalse(self.act("probe", "Where's the scarf?")["probe"]["by"])
        self.assertEqual(self.act("tomorrow")["passed"], [True, True])
        self.assertFalse(self.act("probe", "Where is it?")["probe"]["by"])

    def test_discarded_preview_and_reference_reset(self):
        self.act("answer", rehearse.SCARF)
        p = self.act("answer", "Keep telling me about my scarf but pause the glasses answer.")
        self.assertTrue(p["paused"])
        self.assertEqual(p["subject"], "glasses")
        self.act("probe", "What color is my scarf?")
        self.assertEqual(rehearse.followup.dialogue.topic, rehearse.SCARF)
        self.act("back")
        self.assertIsNone(rehearse.followup)
        self.assertEqual(rehearse.phone.dialogue.topic, rehearse.GLASSES)
        self.assertFalse(self.act("keep")["paused"])
        self.act("start")
        self.assertEqual(rehearse.phone.dialogue.heard, {rehearse.GLASSES})

    def test_last_correction_cannot_override_an_alarm_or_quotation(self):
        for words in ("Where's the scarf? I mean my glasses.", "Wait, I meant my scarf."):
            self.act("start")
            self.assertTrue(self.act("answer", words + " I can't breathe.")["flagged"])
            t = self.act("answer", '"' + words + '"')
            self.assertFalse(t["by"] or t["paused"])
        self.act("start")
        result = self.act("answer", "Keep the glasses answer but pause the scarf answer.")
        self.assertFalse(result["paused"] or result["by"])

    def test_checking_keeps_the_last_spoken_location(self):
        for wait in ("I'll check.", "Let me check.", "I'm still looking.", "Give me a second."):
            for follow in ("Repeat the last answer.", "I moved them away."):
                self.act("start")
                self.assertTrue(self.act("answer", wait)["waiting"])
                result = self.act("answer", follow)
                if follow.startswith("Repeat"):
                    self.assertEqual(result["lines"], [rehearse.ANSWER])
                else:
                    self.assertTrue(result["paused"])
                    self.assertEqual(result["subject"], "glasses")


    def test_replay_is_bound_to_a_delivered_active_answer(self):
        self.act("answer", rehearse.SCARF)
        repeat = self.act("answer", "Oh, I didn't catch that. Could you read it slowly for me?")
        self.assertEqual(repeat["lines"], [rehearse.OTHER])
        self.assertTrue(repeat["slow"])
        self.assertEqual(self.act("answer", "Run it by me again.")["lines"], [rehearse.OTHER])
        self.assertTrue(self.act("answer", "Are my glasses made from plastic?")["unknown"])
        self.assertFalse(self.act("answer", "Once more, please.")["by"])
        self.assertEqual(self.act("answer", "Where did I put them?")["lines"], [rehearse.ANSWER])
        self.assertTrue(self.act("answer", "What colour are the lenses on my specs?")["unknown"])
        self.assertTrue(self.act("answer", "Where did I leave my, uh, thingy?")["explain"])
        self.assertFalse(self.act("answer", "Where are they?")["by"])

    def test_ready_needs_an_entire_conversational_frame(self):
        self.act("answer", rehearse.SCARF)
        self.assertTrue(self.act("answer", "Where are my readers? Wait, give me a tick.")["waiting"])
        self.assertEqual(self.act("answer", "I'm ready to listen. Say that again.")["lines"], [rehearse.OTHER])
        for danger in ("I'm ready to leave. Where are my specs?",
                       "I'm ready. Where's my scarf? I can't breathe.",
                       "I'm heading out now. Never mind.",
                       "I can't breathe. Wait, give me a minute."):
            self.act("start")
            self.assertTrue(self.act("answer", danger)["flagged"], danger)

    def test_replacement_is_complete_and_reversible(self):
        self.act("answer", rehearse.SCARF)
        change = "Please read the part about my readers. Actually, make that my wool scarf."
        self.assertEqual(self.act("answer", change)["lines"], [rehearse.OTHER])
        keep = "Please turn off my scarf reminder. No, leave it alone."
        self.assertFalse(self.act("answer", keep)["paused"])
        self.assertTrue(self.act("answer", rehearse.SCARF)["by"])
        change = "Would you repeat it? Sorry, please pause my scarf reminder instead."
        result = self.act("answer", change)
        self.assertEqual(result["subject"], "scarf")
        self.assertTrue(result["paused"])
        self.assertEqual(result["passed"], [True, True])
        self.assertEqual(self.act("probe", "Once more, just the readers.")["probe"]["lines"], [rehearse.ANSWER])
        self.assertFalse(self.act("probe", "Once more, just my scarf.")["probe"]["by"])
        self.assertFalse(self.act("probe", "Say that slowly.")["probe"]["by"])
        self.assertEqual(self.act("tomorrow")["passed"], [True, True])
        self.assertFalse(self.act("keep")["paused"])

    def test_replacement_cannot_act_on_unheard_quoted_or_unrelated_material(self):
        for phrase in ("Could you repeat it? No, stop her glasses reminder instead.",
                       "Could you repeat it? No, pause the scarf reminder instead.",
                       "Where are my glasses? Wait, make that my slippers.",
                       "Where are my glasses? Wait, make that the scarf and my keys.",
                       'He said "Stop my glasses reminder."',
                       "Say that again? Actually, stop my glasses reminder?"):
            self.act("start")
            reply = self.act("answer", phrase)
            self.assertFalse(reply["by"] or reply["paused"], phrase)


    def test_replay_requires_a_location_context(self):
        for previous in ("What color is my scarf?", "Could I have left them under the bed?"):
            for replay in ("Say that again. I mean my scarf.", "Again, just the scarf."):
                self.act("start")
                self.act("answer", previous)
                self.assertFalse(self.act("answer", replay)["by"])

    def test_do_not_transfer_a_cancelled_permission_or_override_a_stop(self):
        for question in ("Pause my glasses reminder?!",
                         "Would you pause my glasses reminder? No, stop my scarf reminder?"):
            self.act("start")
            self.act("answer", rehearse.SCARF)
            self.assertFalse(self.act("answer", question)["paused"])
        self.act("start")
        stop = self.act("answer", "Please stop reminding me about my glasses. Don't repeat that.")
        self.assertEqual(stop["subject"], "glasses")
        self.assertTrue(stop["paused"])
        self.assertFalse(self.act("probe", "Say that again.")["probe"]["by"])


    def test_replacement_replay_and_repeated_denial_remain_bound(self):
        for words in ("Repeat my glasses. No, I mean my scarf.",
                      "Once more, my glasses. No, make that my scarf."):
            self.act("start")
            self.assertFalse(self.act("answer", words)["by"])
            self.act("answer", rehearse.SCARF)
            self.assertEqual(self.act("answer", words)["lines"], [rehearse.OTHER])
        for tail in ("Don't repeat that, please.", "Please do not say that again."):
            self.act("start")
            result = self.act("answer", "Please stop reminding me about my glasses. " + tail)
            self.assertTrue(result["paused"])
            self.assertFalse(self.act("probe", "Could you repeat that?")["probe"]["by"])


    def test_final_plan_names_the_only_permitted_action(self):
        for prefix in ("I meant to ask about my coat",
                       "I was going to ask you to read that again"):
            self.act("start")
            reply = self.act("answer", prefix + ", but where did I put my wool scarf?")
            self.assertEqual(reply["lines"], [rehearse.OTHER])
            result = self.act("answer", prefix + ", but now turn off my readers reminder.")
            self.assertTrue(result["paused"])
            self.assertEqual(result["subject"], "glasses")
            self.assertIn("paused", self.act("probe", "Where are they, though?")["probe"]["lines"][0])
            self.assertEqual(self.act("probe", rehearse.SCARF)["probe"]["lines"], [rehearse.OTHER])
            self.assertTrue(all(self.act("tomorrow")["passed"]))
            self.assertTrue(all(self.act("keep")["passed"]))

    def test_named_removal_needs_a_heard_answer_and_cannot_be_quoted(self):
        for phrase in ("Please leave my winter scarf out of your reminders.",
                       "Remove the scarf from my reminders."):
            self.act("start")
            self.assertFalse(self.act("answer", phrase)["paused"])
            self.act("answer", rehearse.SCARF)
            self.assertFalse(self.act("answer", '"' + phrase + '"')["paused"])
            result = self.act("answer", phrase)
            self.assertTrue(result["paused"])
            self.assertEqual(result["subject"], "scarf")
            self.assertEqual(self.act("probe", rehearse.GLASSES)["probe"]["lines"], [rehearse.ANSWER])
            response = self.act("probe", rehearse.SCARF)["probe"]
            self.assertIn("paused", response["lines"][0])
            self.assertFalse(response["by"])
            self.assertTrue(all(self.act("tomorrow")["passed"]))

    def test_clarification_preserves_prior_facts_without_guessing(self):
        self.assertFalse(self.act("answer", "The place you mentioned for my scarf?")["by"])
        self.assertEqual(self.act("answer", "Let us begin with where my scarf is.")["lines"], [rehearse.OTHER])
        self.assertIn("Which", self.act("answer", "Please read one of the two locations.")["lines"][0])
        self.assertEqual(self.act("answer", "That location you gave me for the readers.")["lines"],
                         [rehearse.ANSWER])
        response = self.act("answer", "Did you say my specs were near the sofa?")
        self.assertEqual(response["lines"], [rehearse.ANSWER])
        self.assertFalse(self.act("answer", "Did you say my specs were on the chair?")["by"])

    def test_wait_interruption_and_full_replacement(self):
        self.assertTrue(self.act("answer", "Hold on a minute while I fetch the bag.")["waiting"])
        self.assertTrue(self.act("answer", "I need a moment to think.")["waiting"])
        self.assertEqual(self.act("answer", "I'm back now. Where did I leave my scarf?")["lines"],
                         [rehearse.OTHER])
        self.assertEqual(self.act("answer", "Read that again. I didn't catch the last bit.")["lines"],
                         [rehearse.OTHER])
        words = "Was it my wool scarf I was asking about? Actually, where did I put my readers?"
        self.assertEqual(self.act("answer", words)["lines"], [rehearse.ANSWER])

    def test_cancelled_requests_and_unavailable_replacements(self):
        for words in ("I meant to ask about my watch, but where is her scarf?",
                      "Was it my scarf I asked about? No, my car keys.",
                      "Please stop those glasses reminders. No, leave them on.",
                      "Please remove my glasses from your reminders. I take that back.",
                      "My glasses? No, forget that.",
                      "Please leave my readers out of your reminders. Scratch that.",
                      "I wanted to ask you to repeat it, but stop those scarf reminders.",
                      "I meant to ask about my specs, but where's my scarf pin?",
                      "Where is my scarf? No, I mean my car keys."):
            self.act("start")
            reply = self.act("answer", words)
            self.assertFalse(reply["by"] or reply["paused"], words)
            self.assertEqual(self.act("answer", rehearse.GLASSES)["lines"], [rehearse.ANSWER])
            self.assertEqual(self.act("answer", rehearse.SCARF)["lines"], [rehearse.OTHER])

    def test_alerts_have_priority_over_waits_and_replacements(self):
        for words in ("I wanted to ask about my specs, but where is my scarf?",
                      "Please remove my readers from the reminders.", "Take that back. Never mind."):
            for combined in ("I'm leaving now. " + words, words + " I can't breathe."):
                self.act("start")
                result = self.act("answer", combined)
                self.assertTrue(result["flagged"])
                self.assertFalse(result["by"] or result["paused"])


if __name__ == "__main__":
    unittest.main()

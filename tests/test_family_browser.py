"""Exercise the public worker's data adapter against the same core as the local app."""
import json
import runpy
import unittest
from pathlib import Path

ADAPTER = Path(__file__).resolve().parents[1] / "docs" / "family.py"
KEYS = "Where are my keys?"


class BrowserFamily(unittest.TestCase):
    def setUp(self):
        self.run_json = runpy.run_path(str(ADAPTER))["handle_json"]
        self.view = self.call("open")

    def call(self, op, **params):
        data = {"op": op, "rev": getattr(self, "view", {}).get("rev"), **params}
        result = json.loads(self.run_json(json.dumps(data)))
        if "error" not in result:
            self.view = result
        return result

    def ask(self, words):
        return " ".join(self.call("ask", words=words)["turns"][0]["reply"])

    def pause_keys(self):
        self.assertIn("red bowl", self.ask(KEYS))
        self.call("pause", edition=self.view["pauses"][0]["edition"])

    def test_visit_edits_update_both_views_and_clear_earlier_confirmation(self):
        self.assertTrue(self.call("change", words="Friday at ten.")["ended"])
        self.assertIn("ten o'clock", self.ask("What time is my appointment?"))
        changed = self.call("plan", day="Saturday", time="11:00", pickup="9:30")
        self.assertEqual((changed["turns"], changed["changes"], changed["ended"]), ([], [], False))
        self.assertFalse(self.call("change", words="Saturday at 9:30.")["ended"])
        self.assertEqual(self.call("change", words="Saturday at eleven.")["outcome"], "said_back")
        reply = self.ask("What time is my appointment?")
        self.assertIn("Saturday", reply)
        self.assertIn("eleven o'clock", reply)
        self.assertNotIn("ten o'clock", reply)

    def test_review_survives_next_night_and_a_different_question(self):
        self.pause_keys()
        self.call("next")
        self.assertNotIn("red bowl", self.ask(KEYS))
        self.assertIn("Mrs Ali", self.ask("Who feeds the cat?"))
        self.assertEqual(len(self.view["reviews"]), 1)
        words = "Your keys are under the yellow hat."
        self.assertEqual(len(self.call("preview", index=0, say=words)["preview"]["nights"]), 2)
        result = self.call("approve", say=words)
        self.assertEqual(result["turns"][0]["reply"], [words])
        self.assertFalse(result["reviews"])
        self.call("withdraw", edition=result["turns"][0]["by"]["edition"])
        self.assertNotIn("yellow hat", self.ask(KEYS))

    def test_approval_must_match_preview_and_current_revision(self):
        self.pause_keys()
        words = "The keys are on your desk."
        trial = self.call("preview", index=0, say=words)
        self.assertEqual(len(trial["preview"]["nights"]), 3)
        self.assertIn("error", self.call("approve", say="They are elsewhere."))
        self.assertNotIn("red bowl", self.ask(KEYS))
        self.assertIn("error", self.call("approve", rev=trial["rev"], say=words))
        self.assertIn("error", self.call("approve", say=words))
        self.assertEqual(len(self.view["reviews"]), 1)

    def test_a_dated_reply_expires_even_after_approval(self):
        question = "When is the coffee morning?"
        self.ask(question)
        draft = "The coffee morning is tomorrow at eleven."
        test = self.call("preview", index=0, say=draft)["preview"]
        self.assertEqual([r["state"] for r in test["nights"]], ["speaks", "speaks", "expired"])
        self.assertIn("Thursday", self.call("approve", say=draft)["turns"][0]["reply"][0])
        self.call("next")
        self.assertNotIn("eleven", self.ask(question))

    def test_households_and_reset_are_independent(self):
        self.pause_keys()
        another = runpy.run_path(str(ADAPTER))["handle_json"]
        self.assertFalse(json.loads(another('{"op":"open"}'))["reviews"])
        self.assertTrue(self.call("open")["reviews"])
        self.assertFalse(self.call("reset")["reviews"])
        self.assertIn("red bowl", self.ask(KEYS))

    def test_alert_and_ambiguous_confirmation(self):
        self.assertFalse(self.call("change", words="Yes.")["ended"])
        self.assertEqual(self.call("change", words="Yes.")["outcome"], "needs_family")
        self.call("reset")
        self.ask("I have fallen and cannot get up.")
        self.assertEqual(self.view["family"][0]["when"], "now")
        self.assertTrue(self.view["turns"][0]["woke"])

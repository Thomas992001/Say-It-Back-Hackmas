"""Offline checks for the two-item rehearsal. Never contacts a provider."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from showcase.door import Call


def ask(call, text, choice="ask_scarf", quote=None, check=None):
    def read(s, message, role):
        if role == "primary":
            return {"choice": choice, "evidence": quote or text}
        return {"choice": check or choice}
    return call.dispatch(dict(token=call.token, op="ask", text=text), read)[0]


class DecisionTests(unittest.TestCase):
    def test_discarded_words_and_disagreement(self):
        for ending in ("No, my keys.", "Actually, please wait.", "I meant my glasses."):
            c = Call()
            r = ask(c, "My scarf? " + ending, quote="My scarf?")
            self.assertFalse(r["checked"])
            self.assertIsNone(c.preview)
        self.assertFalse(ask(Call(), "Where is my scarf?", check="wait")["checked"])

    def test_joint_error_withholds_until_an_item_click(self):
        c = Call()
        r = ask(c, "My scarf? No, I meant the keys.")
        self.assertNotIn("chair", str(r))
        self.assertNotIn("scarf", c.s.heard)
        self.assertEqual(r["action"], "review")
        self.assertFalse(c.click("reveal", "glasses", c.token)["delivered"])
        self.assertFalse(c.click("reveal", "scarf", c.token)["delivered"])

    def test_moving_on_expires_a_choice(self):
        c = Call()
        ask(c, "Where is my scarf?")
        old = c.token
        ask(c, "Never mind.", "wait")
        self.assertFalse(c.click("reveal", "scarf", old)["delivered"])
        self.assertFalse(c.click("reveal", "scarf", c.token)["delivered"])

    def test_new_edition_not_selected(self):
        c = Call()
        ask(c, "Where is my scarf?")
        c.s.base.plan["answers"][1]["edition"] = "new"
        self.assertFalse(c.click("reveal", "scarf", c.token)["delivered"])

    def test_pause_night_restore(self):
        c = Call()
        ask(c, "Stop the glasses answer.", "pause_glasses")
        c.click("night", None, c.token)
        self.assertIn("paused", ask(c, "My glasses?", "ask_glasses")["reply"])
        ask(c, "Where is my scarf?")
        self.assertTrue(c.click("reveal", "scarf", c.token)["delivered"])
        ask(c, "Please bring back the glasses answer.", "restore_glasses")
        old = c.token
        ask(c, "Never mind.", "keep_glasses")
        self.assertEqual(c.click("confirm", None, old)["paused"], ["glasses"])
        ask(c, "Restore the glasses.", "restore_glasses")
        self.assertFalse(c.click("confirm", None, c.token)["paused"])


if __name__ == "__main__":
    unittest.main()

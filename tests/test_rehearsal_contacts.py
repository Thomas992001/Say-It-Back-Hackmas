import unittest
from sayitback.call import Call
from sayitback.family import new_plan


class RehearsalContactTests(unittest.TestCase):
    def test_request_stays_inside_the_rehearsal(self):
        for words in ("Please ring Ruth.", "I've just had a fall.", "Someone wants my PIN."):
            with self.subTest(words=words):
                phone = Call(new_plan(), "night")
                turn = phone.hear(words)
                self.assertTrue(turn["woke"])
                lines = " ".join(turn["reply"])
                self.assertNotIn("I'm ringing", lines)
                self.assertNotIn("I'm telling", lines)
                self.assertRegex(lines, "practice phone|No one was contacted")

    def test_withdraw_a_request_in_one_breath(self):
        phone = Call(new_plan(), "night")
        self.assertFalse(phone.hear("Ring Ruth. No, don't call her.")["woke"])
        self.assertFalse(any(t["when"] == "now" for t in phone.family))

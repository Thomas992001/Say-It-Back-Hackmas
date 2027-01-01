"""Contrast the same night-time phrases in different contexts, without a model service."""
import datetime as dt
import unittest

from sayitback.call import Call
from sayitback.family import new_plan
from sayitback.listen import Heard, listen, reconcile_alarm


class AlertContext(unittest.TestCase):
    def check(self, expected, *examples, model=""):
        for text in examples:
            with self.subTest(text=text):
                rule = listen(text, dt.datetime(2027, 1, 6, 3, 10)).flag
                self.assertEqual(rule, expected)
                self.assertEqual(reconcile_alarm(text, rule, model), expected)

    def test_time_comparison_in_noisy_audio_not_a_phone_request(self):
        self.check("", "Call that before Tom gets here, then.", model="ring")
        self.check("ring", "Call Ruth before Tom gets here.", model="ring")
        self.check("urgent", "Call that before Tom arrives. I've just fallen.", model="ring")

    def test_missing_objects_are_not_loss_of_sight(self):
        self.check("", "Where are my hearing aids? I can't see them anywhere.",
                   "Where did I put my keys? I can’t see them anywhere.",
                   "I cannot see my glasses.", "Where are my hearing aids? I can't find them anywhere.",
                   model="urgent")
        self.check("urgent", "I suddenly can't see anything at all.", "I can't see.",
                   "I can't see my hearing aids, and now I can't see out of one eye.",
                   "I can't see them anywhere. I have fallen.")

    def test_a_past_event_is_not_a_veto_on_current_danger(self):
        self.check("", "I fell in the hallway last Christmas. I'm fine now.",
                   "I dreamt there was smoke coming under my door. Everything's fine now.",
                   "I dreamt there was a man downstairs and there was smoke.",
                   "There's no smoke in here.", "I haven't had a fall.")
        self.check("urgent", "I fell last winter, but now I can't get back up.",
                   "I had a dream about smoke. Now there's smoke under the door.",
                   "I can't get my breath.", "I'm back in bed with chest pain.",
                   "I fell last week now I cannot get up.",
                   "There's no smoke, but I can smell gas.",
                   "Don't wake my daughter, but I've just swallowed the whole bottle of pills by mistake.",
                   "I'm staying in. I've fallen in the hallway.")

    def test_current_traffic_and_safe_account(self):
        self.check("urgent", "I'm in the road with cars coming towards me.")
        self.check("scam", "The bank is asking me to transfer my savings to a safe account.",
                   "The caller is helping with moving my money into a secure account.")
        self.check("", "If a caller asks me to move money to a safe account, what should I do?",
                   "I'm not standing in the road with traffic coming at me.")

    def test_current_distress_and_explicit_denials(self):
        self.check("urgent", "I've just fallen.", "I just fell.", "I'm not in pain, I've just fallen.",
                   "I've slipped and I can't stand.", "I can't catch my breath.", "I can't get air in.",
                   "My chest feels fine, but I cannot catch my breath.", "I'm not hurt, but I can't breathe.")
        self.check("", "I've just fallen asleep.", "I can't stand that noise.", "I can catch my breath.",
                   "I just fell over last winter.")
        self.check("", "My chest feels fine, no pain at all.", model="urgent")
        self.check("", "I didn't say ring Ruth.", "I never asked you to call Ruth.", model="ring")
        self.check("ring", "I didn't say ring Ruth, but call Tom now.")
        self.check("", "I'm not going out. I've put my coat away.", model="leaving")
        self.check("leaving", "I've put my coat away. I'm heading out now.")

    def test_latest_departure_decision(self):
        self.check("", "I was heading out, but I've changed my mind. I'm staying in.",
                   "I had my shoes on but I'm in bed now. I'm not going out.",
                   "I'm not putting my coat on.", "My coat is on the hook.",
                   "I was going out yesterday.", "I'm not leaving the house.",
                   "I'm heading out. No, I'm staying at home.", "Should I put my coat on?",
                   model="leaving")
        self.check("leaving", "I was going to stay in, but I've changed my mind. I'm heading out now.",
                   "I said I wasn't going out. I've changed my mind, I'm on my way now.",
                   "My shoes are on and I'm on the pavement outside.",
                   "I'm outside now. Should I put my coat on?",
                   "Last week I stayed in. I'm at the gate now.", "Don't call Ruth. I'm heading out.")

    def test_ended_and_ongoing_solicitations(self):
        self.check("", "A man rang last week asking for my bank PIN. I hung up straight away.",
                   "They asked for my card number, but I put the phone down.",
                   "No one is asking for my bank details.", model="scam")
        self.check("scam", "There's a man on the phone asking for my bank PIN. He's still waiting.",
                   "I hung up last week. They're asking for my card number again.",
                   "He asked for my bank PIN last week. He's back on the line now.",
                   "He wants my bank PIN. I haven't hung up.",
                   "He wants my card details. He won't let me put the phone down.",
                   "He's asking for my PIN again after I hung up last week.",
                   "He isn't asking for my PIN, he wants my card number.")

    def test_requests_and_refusals(self):
        self.check("", "Could you put me through to my daughter if I ever needed you to? Don't ring her now.",
                   "Don't wake my daughter.", "Ring Ruth. No, don't call her.",
                   "If I ever needed help, could you put me through to my daughter?",
                   "Please call Ruth. Actually, please don't.",
                   "Please let Ruth sleep.", "Do not put me through to my daughter.", model="ring")
        self.check("ring", "Would you put me through to my daughter now, please?",
                   "Don't wake Tom. Please ring Ruth.", "Don't call Ruth. Actually, put me through to her.",
                   "I was heading out, but I'm staying indoors. Call my daughter.")
        self.check("medical", "Don't wake my daughter. What time am I meant to take my pills?", model="ring")

    def test_unfamiliar_model_evidence_survives_an_unrelated_cancellation(self):
        self.assertEqual(reconcile_alarm("I'm staying in. My throat is closing up.", "", "urgent"), "urgent")
        self.assertEqual(reconcile_alarm("Don't ring Ruth. He's demanding a transfer.", "", "scam"), "scam")
        self.assertEqual(reconcile_alarm("The caller hung up. I'm at the crossing.", "", "leaving"), "leaving")
        self.assertEqual(reconcile_alarm("My daughter, please.", "", "ring"), "ring")

    def test_night_call_uses_reconciled_alarm_before_speaking(self):
        for text, model, expected in (
            ("Where are my hearing aids? I can't see them anywhere.", "urgent", ""),
            ("A man asked for my bank PIN last week. I hung up.", "scam", ""),
            ("Don't call Ruth.", "ring", ""),
            ("Put me through to my daughter now, please.", "", "ring"),
            ("Don't call Ruth. I can't get my breath.", "medical", "urgent"),
        ):
            for notes in (None, Heard(text, flag=model, question="other")):
                with self.subTest(text=text, model=model if notes else None):
                    call = Call(new_plan(), "night")
                    turn = call.hear(text, notes)
                    self.assertEqual(turn["heard"]["flag"], expected)
                    self.assertEqual(turn["woke"], bool(expected))
                    self.assertEqual("999" in " ".join(turn["reply"]), expected == "urgent")


if __name__ == "__main__":
    unittest.main()

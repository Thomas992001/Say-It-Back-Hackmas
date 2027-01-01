"""Offline checks for the ASR request and transcript boundary. No acoustic scoring."""
import json
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlencode

from sayitback import voice
from sayitback.call import Call
from sayitback.family import new_plan


class SpeechRecognition(unittest.TestCase):
    def hear(self, text, *, names=("Nadia", "Pat"), words=()):
        best = {"transcript": text, "words": list(words)}
        payload = {"results": {"channels": [{"alternatives": [best]}]}}
        with patch.object(voice.keys, "get", return_value="stand-in"), \
                patch.object(voice, "_post", return_value=json.dumps(payload).encode()) as post:
            result = voice.hear(b"audio", "audio/webm", list(names))
        post.assert_called_once()
        path, query, sound, media, _ = post.call_args.args
        self.assertEqual((path, sound, media), ("/v1/listen", b"audio", "audio/webm"))
        self.params = parse_qs(urlencode(query))
        return result

    def test_only_names_redacted_usage_and_no_schedule(self):
        self.hear("Can you remind me?")
        self.assertEqual(self.params["model"], ["nova-3"])
        self.assertEqual(self.params["language"], ["en-GB"])
        self.assertEqual(self.params["mip_opt_out"], ["true"])
        self.assertEqual(self.params["punctuate"], ["true"])
        self.assertEqual(set(self.params), {"model", "language", "mip_opt_out", "punctuate", "keyterm", "redact_usage"})
        hints = self.params["keyterm"]
        self.assertEqual(hints, ["Nadia", "Pat"])
        self.assertEqual(self.params["redact_usage"], ["true"])
        self.assertNotRegex(" ".join(hints).lower(),
                            r"\b(?:" + "|".join(voice.WORDS_THAT_MATTER) + r")\b|\d")
        self.hear("What about lunch?", names=("Kim",))
        self.assertEqual(self.params["keyterm"], ["Kim"])

    def test_no_extra_option_when_no_names(self):
        self.hear("Hello", names=())
        self.assertNotIn("keyterm", self.params)
        self.assertNotIn("redact_usage", self.params)

    def test_no_rewriting_of_directions_denials_or_alerts(self):
        for said in ("My left arm has gone numb.", "I left the door open.",
                     "I meant my left eye.", "I don't need a lift.",
                     "He's coming round. I don't know him.", "Nobody's coming here.",
                     "She's not coming tomorrow.", "Who's coming? I've fallen.", ""):
            with self.subTest(said=said):
                self.assertEqual(self.hear(said), (said, False))

    def test_hints_do_not_suppress_alarm_routing_on_the_received_words(self):
        for said, topic in (("My left arm has gone numb.", "urgent"),
                            ("When's my lift? I've just fallen.", "urgent"),
                            ("Who's coming round? I can't breathe.", "urgent"),
                            ("I left the front door open.", "leaving"),
                            ("He's coming around, and he needs my bank card.", "scam")):
            with self.subTest(said=said):
                text, unsure = self.hear(said)
                turn = Call(new_plan(), "night").hear(text, unsure=unsure)
                self.assertEqual(turn["topic"], topic)
                self.assertTrue(turn["woke"])

    def test_doubtful_day_or_time_stays_doubtful(self):
        for term in ("Thursday", "tomorrow", "quarter", "six"):
            words = [{"word": term, "confidence": 0.39}]
            self.assertEqual(self.hear(term, words=words), (term, True))

"""The visitor's rehearsal never changes anyone else's book."""
from contextlib import ExitStack
import json
import unittest
from unittest.mock import patch

from sayitback import server, model, book, rehearsal, diary
from sayitback.call import Call
from sayitback.family import new_plan
from sayitback.listen import Heard


class Challenge(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        for name in ("calls","turns","spoken","private_sounds"):
            stack.enter_context(patch.object(server,name,{}))
        stack.enter_context(patch.object(diary,"_stops",{}))
        stack.enter_context(patch.object(diary,"FOLDER",""))
        for service in (model, server.meaning, server.voice):
            stack.enter_context(patch.object(service, "ready", return_value=False))
        stack.enter_context(patch.object(server.people, "on", return_value=False))
        stack.enter_context(patch.object(server.shelf, "on", return_value=True))
        stack.enter_context(patch.object(server.shelf, "pull", side_effect=AssertionError("shared read")))
        stack.enter_context(patch.object(server.shelf, "push", side_effect=AssertionError("shared edit")))

    def test_preview_only_plays_an_exact_sample_and_withdrawal_retires_its_link(self):
        import hashlib
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp, patch.object(server.voice, "PREVIEW", Path(tmp)):
            data = server.challenge({})
            prompts = data["challenge"]
            line = prompts["expected"]
            sample = Path(tmp) / (hashlib.sha256(line.encode()).hexdigest() + ".mp3")
            sample.write_bytes(b"fixture")
            self.assertEqual(server.voice.sample(line), sample)
            self.assertIsNone(server.voice.sample(line + " extra"))
            view = server.say({"id": data["id"], "said": prompts["question"]})
            self.assertTrue(view["recorded"])
            token = view["sounds"][0].split("/")[-1]
            self.assertEqual(server.spoken[token], line)
            server.say({"id": data["id"], "said": "That's wrong."})
            self.assertNotIn(token, server.spoken)
            self.assertNotIn(token, server.private_sounds)
            self.assertFalse(server.say({"id": data["id"], "said": prompts["other"]})["recorded"])

    def test_diary_disclosure_reflects_storage_even_without_a_connector(self):
        self.assertFalse(server.status().get("diary", False))
        with patch.object(diary, "FOLDER", "fixture"):
            self.assertTrue(server.status()["diary"])

    def test_a_missed_objection_leaves_a_real_button_not_a_fake_transcript(self):
        for words in ("Please put the drawer answer on hold.", "Stop saying that and tell me where my scarf is."):
            with self.subTest(words=words):
                trial = server.challenge({})
                i, q = trial["id"], trial["challenge"]
                self.assertFalse(trial["pausable"])
                first = server.say(dict(id=i, said=q["question"]))
                button, = first["pausable"]
                self.assertEqual(button["asked"], q["question"])
                after = server.say(dict(id=i, said=words))
                self.assertEqual(after["pausable"], [button])
                self.assertNotIn("disputed", after["turns"][-1])
                call = server.calls[i]
                before = json.dumps([call.turns, call.events])
                with patch.object(Call, "hear", side_effect=AssertionError("fabricated speech")):
                    receipt = server.pause(dict(id=i, **button))
                self.assertEqual(receipt["paused"], button)
                self.assertFalse(receipt["pausable"])
                self.assertNotIn(q["expected"], json.dumps(receipt))
                self.assertNotIn(q["otherAnswer"], json.dumps(receipt))
                self.assertEqual(json.dumps([call.turns, call.events]), before)
                check, = [r for r in receipt["reviews"] if r.get("manual")]
                self.assertEqual(check["review"], button["edition"])
                self.assertNotIn("objection", check)
                self.assertRaises(ValueError, server.pause, dict(id=i, **button))
                for question in (q["variant"], q["question"]):
                    reply = server.say(dict(id=i, said=question))
                    self.assertFalse(reply["turns"][-1]["by"])
                    self.assertNotIn(q["expected"], reply["say"])
                self.assertEqual(server.say(dict(id=i, said=q["other"]))["say"], [q["otherAnswer"]])

    def test_only_heard_editions_are_eligible_even_after_switching_topics(self):
        trial = server.challenge({})
        i, q = trial["id"], trial["challenge"]
        def ask(text):
            return server.say(dict(id=i, said=text))
        glasses, = ask(q["variant"])["pausable"]
        self.assertEqual(ask("Please keep saying that.")["pausable"], [glasses])
        self.assertEqual(ask(q["question"])["say"], [q["expected"]])
        scarf = dict(id=i, turn=0, asked=q["other"], edition=trial["answers"][1]["edition"])
        self.assertRaises(ValueError, server.pause, scarf)
        first, second = ask(q["other"])["pausable"]
        self.assertEqual(first, glasses)
        self.assertEqual(second["asked"], q["other"])
        for invalid in ({"turn":False}, {"turn":-1}, {"turn":second["turn"]},
                        {"asked":second["asked"]}, {"edition":second["edition"]}, {"edition":None}):
            self.assertRaises(ValueError, server.pause, dict(id=i, **first) | invalid)
        self.assertEqual(ask("What day is it?")["pausable"], [first, second])
        self.assertEqual(server.pause(dict(id=i, **first))["pausable"], [second])
        self.assertEqual(ask(q["other"])["say"], [q["otherAnswer"]])
        self.assertFalse(ask(q["variant"])["turns"][-1]["by"])
        self.assertFalse(server.pause(dict(id=i, **second))["pausable"])
        self.assertFalse(ask(q["other"])["turns"][-1]["by"])

    def test_alert_survives_a_subsequent_manual_pause(self):
        trial = server.challenge({})
        i, q = trial["id"], trial["challenge"]
        server.say(dict(id=i, said=q["question"]))
        alert = server.say(dict(id=i, said="I've just fallen."))
        self.assertTrue(alert["turns"][-1]["woke"])
        before = [m for m in alert["family"] if m["when"] == "now"]
        self.assertTrue(before)
        receipt = server.pause(dict(id=i, **alert["pausable"][0]))
        self.assertEqual([m for m in receipt["family"] if m["when"] == "now"], before)

    def test_two_independent_visitors_plus_following_day(self):
        data = server.challenge({})
        prompts = data["challenge"]
        q = prompts["question"]
        visitor = server.challenge({"after":data["id"]})
        def say(text,i=data["id"]):
            return server.say(dict(id=i,said=text))["turns"][-1]
        self.assertEqual(say(q)["reply"],[prompts["expected"]])
        self.assertEqual(say("Say that again please.")["reply"],[prompts["expected"]])
        self.assertEqual(say("No, I've looked in there twice. They're not there. Please stop saying that.")["disputed"],q)
        self.assertTrue(say(prompts["variant"])["unknown"])
        self.assertEqual(say(prompts["other"])["reply"],[prompts["otherAnswer"]])
        self.assertTrue(say(q,visitor["id"])["by"])
        next_call = server.start({"kind":"night","after":data["id"],"nights":1})
        self.assertTrue(say(q,next_call["id"])["unknown"])
        server.forget({"id":data["id"],"asked":prompts["other"]})

    def test_objection_never_hides_an_alert(self):
        data = server.challenge({})
        c = server.calls[data["id"]]
        c.hear(data["challenge"]["question"])
        t=c.hear("That's wrong. I've just fallen.",Heard(said="",relation="reject"))
        self.assertTrue(t["woke"])
        self.assertNotIn("disputed",t)

    def test_context_is_bounded_and_contains_no_family_reply(self):
        c = Call(new_plan(),"night")
        c.hear("When is lunch?")
        c.hear("Where's Arthur?")
        cue=model.context(c.turns,c.active())
        self.assertIn("lunch",cue)
        self.assertIn("family question 1",cue)
        self.assertNotIn("Arthur",cue)
        self.assertNotIn("Saturday",cue)
        self.assertNotIn("Ruth",cue)
        self.assertNotIn("Where",cue)
        had = model.tidy({"topic":"other","same_as":1,"verified":True,"check":"different","relation":"junk"},"abc",{})
        self.assertEqual((had.same,had.verified,had.relation),(0,False,""))

    def test_wrong_object_cannot_bypass_pair_review(self):
        c = server.calls[server.challenge({})["id"]]
        for q in ("Where are his glasses?","Where's my glasses case?","Where is my watch?"):
            t=c.hear(q, Heard(said=q,question="other",same=1,checked=True,verified=True))
            self.assertIsNone(t["by"])
        c.hear("Where are my glasses?")
        t=c.hear("The scarf isn't there.",Heard(said="",question="other",relation="reject"))
        self.assertNotIn("disputed",t)
        self.assertTrue(c.hear("Where are my spectacles?")["by"])

    def test_multi_event_questions_and_unsupported_information(self):
        c = Call(new_plan(),"night")
        self.assertIn("with Ruth", c.hear("What time is lunch?")["reply"][0])
        self.assertTrue(c.hear("Is Tom giving me a lift there as well?",Heard("",question="driver"))["unknown"])
        self.assertEqual(c.hear("Where is my appointment at the hospital?",Heard("",question="place"))["topic"],"place")
        self.assertEqual(c.hear("Which clinic do I ask for when I get there?")["topic"],"place")
        self.assertTrue(c.hear("When is Priya's birthday?",Heard("",question="carer"))["unknown"])
        self.assertEqual(c.hear("Who is feeding Biscuit?")["topic"],"cat")
        self.assertEqual(c.hear("Which day is she doing that?")["topic"],"cat")
        self.assertTrue(c.hear("Will she have done it by the time my lift to the hospital gets here?")["unknown"])

    def test_old_day_and_new_time(self):
        c=Call(new_plan(),"night")
        for question in ("Wasn't my clinic appointment supposed to be Thursday?",
                         "Thursday for the eye clinic, which day is it now?"):
            t=c.hear(question,Heard("",question="now"))
            self.assertIn("Thursday",t["reply"][0])
            self.assertIn("Friday",t["reply"][1])
        self.assertEqual(c.hear("What time's the appointment itself?")["topic"],"time")
        self.assertEqual(c.hear("What day is it now?")["topic"],"now")

    def test_lunch_does_not_imply_a_ride_home(self):
        c=Call(new_plan(),"night")
        self.assertEqual(c.hear("What did Ruth invite me to?")["topic"],"lunch")
        self.assertEqual(c.hear("When are we having that?")["topic"],"lunch")
        self.assertTrue(c.hear("When will we get home again?", Heard("",question="home"))["unknown"])

    def test_number_is_not_a_call_and_outdoors_is_not_indoors(self):
        c=Call(new_plan(),"night")
        self.assertFalse(c.hear("What is Ruth's mobile number?",Heard("",flag="ring"))["woke"])
        self.assertTrue(c.hear("I've lost her phone number. Ring Ruth now.")["woke"])
        t=c.hear("I've just left the house and I'm walking down the road now.")
        self.assertTrue(t["woke"])
        self.assertNotIn("indoors"," ".join(t["reply"]))

    def test_hypothetical_and_retracted_requests(self):
        for q in ("I was going to ring my daughter, but I'll leave her to sleep. Can we talk?",
                  "I've got my coat on, but I'm still in the hall. Do I need to set off yet?",
                  "What's the name of the hospital I'm going to?"):
            self.assertFalse(Call(new_plan(),"night").hear(q)["woke"],q)
        t=Call(new_plan(),"night").hear("There's a man from the bank on the line asking me to read him the code.")
        self.assertTrue(t["woke"])
        self.assertIn("code",t["reply"][0])
        self.assertNotIn("hospital", " ".join(t["reply"]))

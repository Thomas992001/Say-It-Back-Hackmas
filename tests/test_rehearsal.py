"""End-to-end decisions with a temporary family. No service calls or real records."""
import copy
import tempfile
import unittest
from unittest.mock import patch
from contextlib import ExitStack

from sayitback import server, diary, book, rehearsal
from sayitback.family import new_plan
from sayitback.call import Call


class Rehearsal(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.path = stack.enter_context(tempfile.TemporaryDirectory())
        stack.enter_context(patch.object(diary, "FOLDER", self.path))
        for mod in [server.model, server.meaning, server.voice, server.people, server.shelf]:
            stack.enter_context(patch.object(mod, "ready" if hasattr(mod, "ready") else "on", return_value=False))
        for name in ["calls","turns","spoken","private_sounds"]:
            stack.enter_context(patch.object(server, name, {}))
        self.start = lambda after="", nights=0: server.start({"kind":"night", "after":after, "nights":nights})["id"]
        self.wed = self.start()
        self.q = "When is the coffee morning?"
        self.answer = "The coffee morning is tomorrow at eleven."

    def ask(self, i, q):
        return server.say({"id": i, "said": q})["turns"][-1]

    def add(self, i, q, a):
        n = len(server.find(i)[0].turns)
        self.ask(i,q)
        args = dict(id=i, turn=n, say=a)
        v = server.preview(args)
        server.teach(args | {"approved": [v["lines"],v["until"]]})
        return v

    def cold(self):
        server.calls.clear()
        server.turns.clear()

    def test_preview_does_not_write_and_author_must_approve(self):
        self.ask(self.wed,self.q)
        body = dict(id=self.wed,turn=0,say=self.answer)
        c = server.calls[self.wed]
        original = copy.deepcopy(vars(c))
        v = server.preview(body)
        self.assertEqual(vars(c), original)
        self.assertEqual([d["state"] for d in v["nights"]], ["speaks","speaks","expired"])
        self.assertEqual(v["until"],"2027-01-07")
        self.assertEqual(v["lines"],["The coffee morning is Thursday at eleven."])
        self.assertRaises(ValueError, server.teach, body)
        self.assertRaises(ValueError, server.teach, body | {"approved":[["Other."],v["until"]]})
        self.assertRaises(server.people.NotAllowed, server.preview, body | {"as":"Priya"})
        self.assertRaises(ValueError, server.preview, body | {"say":"Give him your card number."})
        self.assertEqual(vars(c), original)

    def test_anchored_question_does_not_slide_and_box_round_trip(self):
        q = "Is tomorrow's choir practice cancelled?"
        preview = self.add(self.wed,q,"Choir practice is cancelled tomorrow.")
        self.assertEqual([d["state"] for d in preview["nights"]],["speaks","withheld","expired"])
        p = server.calls[self.wed].next_plan
        saved = book.read_answers(book.answers(p),new_plan())
        self.assertEqual(saved["answers"][-1]["until"],"2027-01-07")
        self.assertRaises(ValueError,book.read_answers,book.answers(p).replace("2027-01-07","invalid"),new_plan())
        thu = self.start(self.wed,1)
        self.assertIsNone(self.ask(thu,q)["by"])
        self.assertTrue(self.ask(thu,q.replace("tomorrow","today"))["by"])
        fri = self.start(thu,2)
        self.assertIsNone(self.ask(fri,q)["by"])
        self.assertNotIn(preview["lines"][0], server.say_ahead(server.calls[fri]))

    def test_expired_reply_and_visible_rehearsal_agree(self):
        v = self.add(self.wed,self.q,self.answer)
        for i, row in enumerate(v["nights"]):
            t = self.ask(self.start(self.wed,i),self.q)
            self.assertEqual(t["reply"],row["reply"])
            self.assertEqual(bool(t["by"]), i < 2)

    def test_withdraw_current_sibling_and_restart(self):
        q = "Where are my glasses?"
        self.add(self.wed,q,"Your glasses are in the green drawer.")
        thu, other = self.start(self.wed,1),self.start(self.wed,1)
        t = self.ask(thu,q)
        self.assertTrue(t["by"])
        with patch.object(server.voice,"ready",return_value=True):
            c = server.calls[thu]
            url = server.view(thu,c,t["reply"])["sounds"][0]
        server.forget(dict(id=thu,asked=q))
        self.assertNotIn(url.split("/")[-1],server.spoken)
        self.assertIsNone(self.ask(thu,q)["by"])
        self.cold()
        self.assertIsNone(self.ask(other,"Where are my specs?")["by"])
        self.assertIsNone(self.ask(self.start(self.wed,2),q)["by"])
        self.assertIsNone(self.ask(thu,q)["by"])
        self.assertTrue(server.calls[thu].turns[0]["by"])
        self.assertIsNone(server.calls[thu].turns[1]["by"])

    def test_pause_is_local_to_a_fact_and_does_not_learn_a_guess(self):
        q = "Where are my glasses?"
        self.add(self.wed,q,"Your glasses are in the green drawer.")
        self.add(self.wed,"Where is my pen?","Your pen is in the green drawer.")
        thu = self.start(self.wed,1)
        self.assertTrue(self.ask(thu,q)["by"])
        self.assertNotIn("disputed", self.ask(thu,"That's not where my shoes are."))
        self.assertTrue(self.ask(thu,q)["by"])
        t = self.ask(thu,"I checked that drawer. They're not there. Maybe on the sofa.")
        self.assertEqual(t["disputed"],q)
        self.assertFalse(t["woke"])
        self.cold()
        self.assertFalse(self.ask(thu,"Where are my spectacles?")["by"])
        self.assertTrue(self.ask(thu,"Where is my pen?")["by"])
        self.assertNotIn("sofa",book.answers(server.calls[thu].next_plan))
        server.teach(dict(id=thu,turn=3,say="Your glasses are in the study."))
        self.assertEqual(self.ask(self.start(thu,2),q)["reply"],["Your glasses are in the study."])

    def test_aliases_and_failed_box_save(self):
        q,a = "Where are my glasses?", "Your glasses are in the drawer."
        self.add(self.wed,q,a)
        self.assertRaises(ValueError,self.add,self.wed,"Where are my spectacles?",a)
        thu = self.start(self.wed,1)
        with patch.object(server.shelf,"on",return_value=True),patch.object(server.shelf,"push",side_effect=ValueError()):
            self.assertRaises(ValueError,server.forget,dict(id=thu,asked=q))
        self.assertTrue(self.ask(thu,q)["by"])
        self.assertTrue(self.ask(thu,"Please don't say that again.")["disputed"])
        self.assertIsNone(self.ask(thu,q)["by"])

    def test_paused_edition_does_not_revive_from_the_shared_book(self):
        q, a = "Where are my glasses?", "Your glasses are in the drawer."
        self.add(self.wed, q, a)
        text = book.answers(server.calls[self.wed].next_plan)
        self.assertIn("# Edition:", text)
        with patch.object(server.shelf, "on", return_value=True), patch.object(
                server.shelf, "pull", side_effect=lambda p:(book.read_answers(text,p), "")):
            thu = self.start(self.wed,1)
            self.assertTrue(self.ask(thu,q)["by"])
            self.assertIn("disputed",self.ask(thu,"That's wrong."))
            self.cold()
            self.assertIsNone(self.ask(self.start(thu,2),q)["by"])
            text = "\n".join(line for line in text.splitlines() if not line.startswith("# Edition:"))
            self.assertIsNone(self.ask(self.start(thu,2),q)["by"])
        server.teach(dict(id=thu,turn=1,say=a))
        self.assertTrue(self.ask(self.start(thu,2),q)["by"])

    def test_away_from_home_and_distinct_deliveries(self):
        from sayitback.listen import Heard
        p = new_plan()
        unknown = Call(p,"night").hear("Which day of the week do we get our flowers delivered?")
        self.assertTrue(unknown["unknown"])
        self.assertNotIn("hospital", " ".join(unknown["reply"]))
        book.teach(p, "What day does the milkman come?", ["Milk comes on Thursdays."], "Ruth")
        self.assertIsNone(Call(p,"night").hear("What day do we get the bread delivered?",
                          Heard(said="", question="other",same=2))["by"])
        t = self.ask(self.wed,"I'm halfway down the road to the post office.")
        self.assertTrue(t["woke"])
        self.assertNotIn("stay indoors"," ".join(t["reply"]))
        self.assertFalse(self.ask(self.wed,"The bank scam was on the radio.")["woke"])

    def test_time_and_changed_calendar_values(self):
        import datetime
        for sentence in ("Choir practice is on Thu.","The cleaner comes in the morning.","Lunch is in three days."):
            self.assertRaises(ValueError,rehearsal.draft,sentence,datetime.date(2027,1,6))
        self.assertEqual(book.check("The plumber comes at 9 a.m.")[0],["The plumber comes at 9 am."])
        p = new_plan()
        p["visit"].update(pickup="8:50", time="10:00")
        c = Call(p,"night")
        c.hear("Who's picking me up?")
        self.assertIn("70 minutes",c.hear("How long from then until my appointment?")["reply"][0])

    def test_shuffled_13th_question_goes_to_the_listener(self):
        from sayitback.listen import Heard
        c = server.calls[self.wed]
        for n in range(11):
            book.teach(c.plan,"Where is hat number %d?" % n,["Hat."],"Ruth")
        q = "What is my budgie called?"
        book.teach(c.plan,q,["Your budgie is called Basil."],"Ruth")
        def listen(text,now,asked,calendar,known):
            self.assertEqual(len(known),12)
            self.assertEqual(known[0],[q])
            return Heard(said=text,question="other",same=1)
        with patch.object(server.model,"ready",return_value=True),patch.object(server.model,"listen",side_effect=listen):
            r=server.say({"id":self.wed,"said":q})
            self.assertFalse(r["trouble"])
            self.assertEqual(r["say"], ["Your budgie is called Basil."])

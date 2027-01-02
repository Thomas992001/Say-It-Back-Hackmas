"""End-to-end decisions with a temporary family. No service calls or real records."""
import copy
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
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

    def paused(self, first):
        q = "Where are my glasses?"
        self.add(first, q, "Your glasses are in the kitchen drawer.")
        thu = self.start(first, 1)
        self.assertTrue(self.ask(thu, q)["by"])
        data = server.say({"id": thu, "said": "That's wrong."})
        self.assertEqual(len(data["reviews"]), 1)
        return thu, data["reviews"][0]

    def test_only_the_check_carries_over_after_cold_start(self):
        thu, row = self.paused(self.wed)
        self.cold()
        fri = self.start(thu, 2)
        data = server.say({"id": fri, "said": "What day is it?"})
        self.assertEqual([t["topic"] for t in data["turns"]], ["now"])
        self.assertIn("pressed the button once", data["morning"])
        self.assertEqual(data["reviews"], [row | {"turn": None}])
        self.assertEqual([m["when"] for m in data["family"]], ["soon"])
        for text in (row["question"], "Thursday", "That's wrong."):
            self.assertIn(text, data["family"][0]["text"])
        self.assertFalse(self.ask(fri, row["question"])["by"])
        self.assertTrue(self.ask(fri, "Where's Arthur?")["by"])
        body = dict(id=fri, review=row["review"], say="Your glasses are in the study.")
        self.assertEqual(server.preview(body)["question"], row["question"])
        self.cold()
        saved = server.teach(body)
        self.assertEqual(saved["reviews"], [])
        self.assertNotIn("taught", saved["turns"][0])
        self.assertTrue(saved["turns"][1]["taught"])
        self.assertRaises(ValueError, server.teach, body)
        self.assertRaises(ValueError, server.teach, dict(body, id=thu, turn=1))
        self.assertRaises(ValueError, server.teach, dict(body, id=thu, turn=1, review="other"))
        self.cold()
        again = self.start(thu, 2)
        self.assertEqual(self.ask(again, row["question"])["reply"], [body["say"]])
        self.assertEqual(server.say({"id": self.start(), "said": "What day is it?"})["reviews"], [])
        for file in Path(self.path).glob("*.stops"):
            self.assertEqual(set(json.loads(file.read_text("utf8"))), {"latest"})

    def test_duplicate_turns_cannot_replace_the_first_approval_or_a_later_edition(self):
        thu, row = self.paused(self.wed)
        for words in (row["question"], "Where are my spectacles?"):
            again = server.say({"id": thu, "said": words})
            self.assertEqual(again["reviews"], [row])
            self.assertTrue(again["turns"][-1]["unknown"])
        draft = dict(id=thu, turn=1, review=row["review"], say="Your glasses are in the study.")
        stale = dict(id=thu, turn=2, say="Your glasses are in the bedroom.")
        self.assertRaises(ValueError, server.preview, stale)
        self.assertRaises(ValueError, server.teach, stale)
        self.assertEqual(server.preview(draft)["question"], row["question"])
        saved = server.teach(draft)
        self.assertEqual([t.get("taught") for t in saved["turns"][1:]], [draft["say"]] * 3)
        self.cold()
        for body in (stale, dict(stale, turn=1), dict(stale, turn=3), draft):
            self.assertRaises(ValueError, server.teach, body)
        fri = self.start(thu, 2)
        self.assertEqual(self.ask(fri, row["question"])["reply"], [draft["say"]])
        next_row = server.say({"id": fri, "said": "That's wrong."})["reviews"][0]
        self.assertNotEqual(row["review"], next_row["review"])
        self.assertRaises(ValueError, server.close_check, draft)
        self.assertRaises(ValueError, server.teach, draft)
        self.assertRaises(ValueError, server.teach, dict(id=thu, edit=saved["saved"], say=stale["say"]))
        self.assertEqual(server.say({"id": fri, "said": row["question"]})["reviews"], [next_row])

    def test_explicit_close_keeps_the_answer_silent_and_does_not_open_another_form(self):
        thu, row = self.paused(self.wed)
        body = dict(id=thu, turn=1, review=row["review"])
        self.assertRaises(server.people.NotAllowed, server.close_check, body | {"as": "Priya"})
        self.assertRaises(ValueError, server.close_check, dict(id=thu, turn=1))
        self.assertRaises(ValueError, server.close_check, dict(body, review="other"))
        self.assertEqual(server.close_check(body)["reviews"], [])
        self.assertRaises(ValueError, server.close_check, body)
        self.assertRaises(ValueError, server.teach, body | {"say": "Your glasses are in the hall."})
        self.cold()
        fri = self.start(thu, 2)
        for words in (row["question"], "Where are my spectacles?"):
            data = server.say({"id": fri, "said": words})
            self.assertIsNone(data["turns"][-1]["by"])
            self.assertEqual(data["reviews"], [])
            self.assertEqual(data["family"], [])
            self.assertIn("paused", data["say"][0])
            self.assertNotIn("I'll ask", " ".join(data["say"]))
            self.assertIn("If something is wrong, contact Ruth directly.", data["say"])
        self.cold()
        other = server.say({"id": fri, "said": "Where is my pen?"})
        for turn in other["turns"][:2]:
            self.assertTrue(turn["closed_review"])
            self.assertEqual(turn["reply"], data["say"])
        self.assertIn("I'll ask Ruth.", other["say"][0])
        self.assertEqual(other["reviews"], [{"turn": 2, "question": "Where is my pen?"}])
        self.assertRaises(ValueError, server.close_check, dict(id=fri, turn=2))
        alert = self.ask(fri, "I've just fallen.")
        self.assertTrue(alert["woke"])
        self.assertIn("999", alert["reply"][0])

    def test_closed_reply_is_historical_not_retroactive(self):
        thu, row = self.paused(self.wed)
        before = self.ask(thu, row["question"])
        self.assertIn("I'll ask Ruth.", before["reply"][0])
        server.close_check(dict(id=thu, turn=1, review=row["review"]))
        after = self.ask(thu, row["question"])
        self.assertIn("paused", after["reply"][0])
        self.cold()
        replay = server.find(thu)[0].turns
        self.assertEqual([t["reply"] for t in replay[-2:]], [before["reply"], after["reply"]])
        self.assertNotIn("closed_review", replay[-2])
        self.assertTrue(replay[-1]["closed_review"])

    def test_unsaved_aliases_stay_distinct_until_approval_and_return_on_withdrawal(self):
        q, alias, other = "Where are my glasses?", "Where are my spectacles?", "Where is my scarf?"
        for words in (q, alias, other):
            data = server.say(dict(id=self.wed, said=words))
        rows = data["reviews"]
        self.assertEqual([r["question"] for r in rows], [q, alias, other])
        draft = dict(id=self.wed, turn=1, say="Your glasses are in the bedroom.")
        server.preview(draft)
        saved = server.teach(dict(id=self.wed, turn=0, say="Your glasses are in the study."))
        self.assertEqual(saved["reviews"], rows[2:])
        self.assertEqual([t["said"] for t in saved["turns"]], [q, alias, other])
        self.assertNotIn("taught", saved["turns"][1])
        self.cold()
        self.assertRaises(ValueError, server.preview, draft)
        self.assertRaises(ValueError, server.teach, draft)
        self.assertEqual(self.ask(self.start(self.wed, 1), alias)["reply"], ["Your glasses are in the study."])
        withdrawn = server.forget(dict(id=self.wed, asked=q, edition=saved["saved"]))
        self.assertEqual(withdrawn["reviews"], rows)

    def test_old_diary_recovers_check_and_same_words_need_a_new_edition(self):
        thu, row = self.paused(self.wed)
        file = Path(self.path) / (thu + ".json")
        legacy = json.loads(file.read_text("utf8"))
        for field in ("pending", "reviews"):
            legacy.pop(field)
        file.write_text(json.dumps(legacy), "utf8")
        (Path(self.path) / (self.wed + ".stops")).write_text(json.dumps(legacy["stopped"]), "utf8")
        self.cold()
        fri = self.start(thu, 2)
        data = server.say({"id": fri, "said": "What day is it?"})
        self.assertEqual(data["reviews"], [row | {"turn": None}])
        words = "Your glasses are in the kitchen drawer."
        approved = server.teach(dict(id=thu, turn=1, say=words))
        self.assertNotEqual(approved["saved"], row["review"])
        self.cold()
        self.assertEqual(self.ask(self.start(thu, 2), row["question"])["reply"], [words])

    def test_other_tab_can_revoke_writing_and_a_failed_save_leaves_the_check_open(self):
        thu, row = self.paused(self.wed)
        sibling = self.start(self.wed, 2)
        body = {"id": sibling, "review": row["review"], "as": "Tom", "say": "Your glasses are in the study."}
        server.preview(body)
        server.allow(dict(id=thu, name="Tom", right="reader"))
        self.cold()
        for action in (server.preview, server.teach, server.close_check):
            self.assertRaises(server.people.NotAllowed, action, body)
        server.allow(dict(id=thu, name="Tom", right="helper"))
        with patch.object(server.shelf, "on", return_value=True), patch.object(server.shelf, "push", side_effect=ValueError()):
            self.assertRaises(ValueError, server.teach, body)
        self.assertEqual(server.preview(body)["review"], row["review"])
        self.assertEqual(server.teach(body)["answers"][-1]["by"], "Tom")
        self.assertEqual(self.ask(self.start(thu, 2), row["question"])["reply"], [body["say"]])

    def test_two_writers_share_one_decision_without_a_diary(self):
        with patch.object(diary, "FOLDER", ""):
            thu, row = self.paused(self.start())
            fri = self.start(thu, 2)
            a = dict(id=thu, review=row["review"], turn=1, say="Your glasses are in the hall.")
            b = dict(id=fri, review=row["review"], say="Your glasses are in the study.")
            server.preview(a)
            server.preview(b)
            def save(body):
                try:
                    return server.teach(body)["answers"][-1]["say"]
                except ValueError:
                    return None
            with ThreadPoolExecutor(2) as pool:
                winners = [v for v in pool.map(save, [a, b]) if v]
            self.assertEqual(len(winners), 1)
            for source in (thu, fri):
                self.assertEqual(self.ask(self.start(source, 2), row["question"])["reply"], winners)

    def test_deliberate_edit_requires_the_current_edition(self):
        thu, row = self.paused(self.wed)
        approved = server.teach(dict(id=thu, turn=1, say="Your glasses are in the hall."))
        body = dict(id=thu, edit=approved["saved"], say="Your glasses are in the study.")
        self.assertEqual(server.preview(body)["question"], row["question"])
        self.assertNotEqual(server.teach(body)["saved"], approved["saved"])
        self.cold()
        self.assertRaises(ValueError, server.teach, body)
        self.assertRaises(ValueError, server.forget, dict(id=thu, asked=row["question"], edition=approved["saved"]))
        self.assertEqual(self.ask(self.start(thu, 2), row["question"])["reply"], [body["say"]])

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

    def test_manual_pause_survives_cold_start_and_rejects_a_reapproved_edition(self):
        q, alias, words = "Where are my glasses?", "Where are my spectacles?", "Your glasses are in the drawer."
        self.add(self.wed, q, words)
        thu, sibling = self.start(self.wed, 1), self.start(self.wed, 1)
        self.assertTrue(self.ask(sibling, q)["by"])
        result = server.say(dict(id=thu, said=alias))
        button, = result["pausable"]
        with patch.object(server.voice, "ready", return_value=True):
            url = server.view(thu, server.calls[thu], result["say"])["sounds"][0]
        self.ask(thu, "Please put the drawer answer on hold.")
        self.cold()
        request = dict(id=thu, **button)
        server.pause(request)
        self.assertNotIn(url.split("/")[-1], server.spoken)
        self.cold()
        self.assertFalse(self.ask(sibling, alias)["by"])
        self.assertFalse(self.ask(thu, q)["by"])
        self.assertEqual(server.calls[thu].turns[0]["reply"], [words])
        self.cold()
        fri = self.start(thu, 2)
        withheld = server.say(dict(id=fri, said=alias))
        self.assertFalse(withheld["turns"][-1]["by"])
        row, = withheld["reviews"]
        self.assertTrue(row["manual"])
        self.assertEqual(row["question"], q)
        teach = dict(id=fri, review=row["review"], say=words)
        self.assertRaises(server.people.NotAllowed, server.teach, teach | {"as":"Priya"})
        saved = server.teach(teach)
        self.assertNotEqual(saved["saved"], button["edition"])
        self.cold()
        self.assertRaises(ValueError, server.pause, request)
        self.assertRaises(ValueError, server.pause, request | {"edition":saved["saved"]})
        self.assertEqual(self.ask(self.start(fri, 2), alias)["reply"], [words])

    def test_an_earlier_button_cannot_pause_a_new_edit_in_another_tab(self):
        q = "Where is my scarf?"
        self.add(self.wed, q, "Your scarf is on the blue chair.")
        thu = self.start(self.wed, 1)
        button, = server.say(dict(id=thu, said=q))["pausable"]
        new_words = "Your scarf is in the hall."
        server.teach(dict(id=self.wed, edit=button["edition"], say=new_words))
        self.assertRaises(ValueError, server.pause, dict(id=thu, **button))
        self.assertFalse(self.ask(thu, q)["by"])
        self.assertEqual(self.ask(self.start(thu, 2), q)["reply"], [new_words])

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

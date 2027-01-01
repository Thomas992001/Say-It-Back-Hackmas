"""References choose a property. Facts stay with the family, including on replay."""
import unittest

from sayitback import model
from sayitback.call import Call
from sayitback.family import new_plan
from sayitback.listen import Heard


class Binding(unittest.TestCase):
    def test_turn_reference_not_just_last(self):
        for order in (("lunch", "carer"), ("carer", "lunch")):
            c = Call(new_plan(),"night")
            for key in order:
                c.hear("Where is lunch?" if key=="lunch" else "When does Priya come?")
            prior = model.context(c.turns,c.active())
            self.assertIn("#2 "+order[0],prior)
            self.assertIn("#1 "+order[1],prior)
            self.assertNotIn("Priya",prior)
            self.assertNotIn("Saturday",prior)
            q = "And the first one, at mine or hers?"
            n = model.tidy(dict(topic=order[0],detail="place",anchor=2,relation="follow"),q,{})
            self.assertEqual(c.hear(q,n)["topic"],order[0])

    def test_changed_request_clears_dropped_subject_and_day(self):
        c = Call(new_plan(),"night")
        c.hear("What time is my lift?")
        q = "No, I mean when is the doctor expecting me through the doors?"
        reply = c.hear(q,Heard(q, question="time", repair=True, detail="time", days=["Thursday"]))
        self.assertEqual(reply["topic"], "time")
        self.assertNotIn("Thursday"," ".join(reply["reply"]))

    def test_unsupported_property_beats_time_fragment(self):
        for n in [None, Heard("",question="unsupported",detail="absent",anchor=1)]:
            c = Call(new_plan(),"night")
            c.hear("When is my lift?")
            self.assertTrue(c.hear("At what time is the appointment over?",n)["unknown"])
        c = Call(new_plan(),"night")
        c.hear("Who's feeding the cat?")
        self.assertTrue(c.hear("And when exactly?",Heard("",question="cat",detail="time",anchor=1))["unknown"])

    def test_wrong_context_and_untrusted_fields(self):
        n = model.tidy({"topic":"lunch","repair":"yes","anchor":True,"detail":"free text"},"",{})
        self.assertEqual((n.repair,n.anchor,n.detail),(False,0,""))
        c = Call(new_plan(),"night")
        c.hear("When is lunch?")
        self.assertTrue(c.hear("Will there be a ride there?",Heard("",question="pickup",detail="time",anchor=1))["unknown"])
        self.assertNotEqual(c.hear("What about that one?",Heard("",question="carer",detail="time",anchor=3))["topic"],"carer")

    def test_alert_priority_and_real_person(self):
        c = Call(new_plan(),"night")
        c.hear("When is lunch?")
        t = c.hear("When does Priya come?",Heard("",question="lunch",detail="time",anchor=1))
        self.assertEqual(t["topic"],"carer")
        self.assertTrue(c.hear("I've fallen.",Heard("",question="carer",detail="time",anchor=1))["woke"])

    def test_confirm_or_reject_a_broken_transcript(self):
        for use_model in [False,True]:
            for person,noise,topic in [
              ("Where's my eye appointment?", "What time is my appointment? Sorry, I mean my left.", "pickup"),
              ("Who's feeding the cat?", "I'm tomorrow. Sorry. He's coming around to my men.", "carer")]:
                c = Call(new_plan(),"night")
                c.hear(person)
                if topic == "carer":
                    c.hear("What time will she do that?")
                r = c.hear(noise,Heard(noise,question="unsupported",relation="follow",detail="ambiguous") if use_model else None)
                self.assertTrue(r["topic"].startswith("clarify:"),r)
                self.assertIn("?",r["reply"][0])
                self.assertFalse(r["woke"])
                self.assertEqual(c.hear("Yes.",Heard("Yes.",question="thanks") if use_model else None)["topic"],topic)

    def test_uncertainty_and_new_emergency_preempt_yes(self):
        for words,unsure in (("Yes.",True),("No.",False),("Yes, I've fallen.",False),("When is lunch?",False)):
            c=Call(new_plan(),"night")
            c.hear("Where is the eye clinic?")
            t=c.hear("What time is my appointment? Sorry, I mean my left.")
            self.assertEqual(t["topic"],"clarify:pickup")
            r=c.hear(words,unsure=unsure)
            self.assertNotEqual(r["topic"],"pickup")
            if "fallen" in words:self.assertTrue(r["woke"])
            if "lunch" in words:self.assertEqual(r["topic"],"lunch")

    def test_confirmation_requires_a_full_affirmative(self):
        for words, expected in [("I, that's right.",True), ("I",False),
                                ("I, that's not right",False), ("I don't know",False),
                                ("That's right, but I meant the cat",False)]:
            c=Call(new_plan(),"night")
            c.hear("When is my hospital appointment?")
            c.hear("Sorry, I mean my left.")
            self.assertEqual(c.hear(words)["topic"]=="pickup",expected,words)

    def test_latest_activity_has_no_time(self):
        c=Call(new_plan(),"night")
        c.hear("Who comes over Thursday?")
        c.hear("Who looks after the cat?",Heard("",question="cat"))
        t=c.hear("What time will she do that?",Heard("",question="carer",anchor=2,detail="time"))
        self.assertTrue(t["unknown"])
        self.assertNotIn("Priya"," ".join(t["reply"]))

    def test_a_visit_has_no_departure_time(self):
        c=Call(new_plan(),"night")
        self.assertEqual(c.hear("Is anybody coming tomorrow morning?",Heard("",question="unsupported",detail="ambiguous"))["topic"],"carer")
        t=c.hear("Will she stay here until lunch?",Heard("",question="lunch",detail="time"))
        self.assertTrue(t["unknown"])

    def test_visitor_uses_final_date_only(self):
        for query,found in [("Friday, no, Thursday, who's popping over?",True),
                            ("Thursday or Friday, who's coming round?",False),
                            ("Thursday, actually Friday, who's coming over?",False)]:
            c=Call(new_plan(),"night")
            t=c.hear(query)
            self.assertEqual("Priya" in " ".join(t["reply"]),found)

    def test_feeder_identity_is_known_even_when_exact_time_is_not(self):
        c=Call(new_plan(),"night")
        t=c.hear("Who will feed the cat while I'm at the clinic?",Heard("",question="cat",detail="absent"))
        self.assertIn("Mrs Ali",t["reply"][0])
        self.assertIn("don't know",t["reply"][1])

    def test_same_word_spectacles_control(self):
        p = new_plan()
        p["answers"].append(dict(asked=["Where are my glasses?"],by="Ruth",about="glasses",
                                 words=["glasses","spectacles"],say=["In the drawer."]))
        c = Call(p,"night")
        q="Where are my spectacles?"
        self.assertEqual(c.hear(q)["reply"],["In the drawer."])
        self.assertTrue(c.hear("That's wrong.")["disputed"])
        self.assertTrue(c.hear(q)["unknown"])

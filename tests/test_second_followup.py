"""Further corrections should have the same meaning without the optional listener."""
import unittest
import os
from unittest.mock import patch
from sayitback import server,night
from sayitback.listen import Heard
from sayitback.family import new_plan
from sayitback.call import Call


class SecondFollowup(unittest.TestCase):
    def test_clock_carries_only_until_an_explicit_home_visitor(self):
        for guess in ("unsupported","now","other"):
            call=Call(new_plan(),"night")
            call.hear("What day is it?",Heard("",question="now"))
            recorded=night.spoken_now(call.now)
            turn=call.hear("And what's the time then?",Heard("",question=guess))
            self.assertIn(recorded," ".join(turn["reply"]))
            t=call.hear("Who's due here tomorrow?",Heard("",question=guess))
            self.assertIn("Priya",t["reply"][0])
            self.assertNotIn("Priya"," ".join(call.hear("Who's due here on Friday?")["reply"]))

    def test_host_overrides_previous_visitor(self):
        plan=new_plan()
        plan["lunch"]["who"]="Anne"
        call=Call(plan,"night")
        call.hear("When does Priya come?")
        call.hear("Is she coming here?")
        t=call.hear("And with Anne, whose house is it?", Heard("",question="carer"))
        self.assertIn("Anne's home"," ".join(t["reply"]))

    def test_no_invented_menu_even_under_wrong_topic(self):
        for lunch,visit,link in [("Friday","Thursday","next day"),("Friday","Friday","same day")]:
            plan=new_plan()
            plan["lunch"]["day"]=lunch
            plan["visit"]["day"]=visit
            call=Call(plan,"night")
            call.hear("When are we having lunch?")
            t=call.hear("Do we know what we're eating?",Heard("",question="lunch"))
            self.assertTrue(t["unknown"])
            self.assertIn("don't know",t["reply"][0])
            t=call.hear("Is that the day after my hospital visit?",Heard("",question="unsupported"))
            self.assertIn(link," ".join(t["reply"]))
        # An unrelated missing fact does not become an invitation.
        call=Call(new_plan(),"night")
        call.hear("When are we having lunch?")
        call.hear("When's the concert?",Heard("",question="unsupported"))
        t=call.hear("Is that the day after the eye appointment?",Heard("",question="unsupported"))
        self.assertNotIn("lunch"," ".join(t["reply"]))

    def test_metered_start_never_launches_bulk_speech(self):
        with patch.dict(os.environ, SAYITBACK_SKIP_PREWARM="1"),patch.object(server.voice,"ready",return_value=True), \
                patch.object(server,"status",return_value=dict(voice=True,model=True)),patch.object(server,"Site"), \
                patch.object(server.threading,"Thread") as thread:
            server.main()
            server.say_ahead(Call(new_plan(),"night",nights=1))
            thread.assert_not_called()

"""No paid calls. Verify conversations, fact versions and permissions separately."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from showcase.door import Call
from showcase import reader


def classify(c, text, pick, verify=None):
    def model(s, words, role):
        decision = (dict(choice=pick, evidence=words) if role=="primary"
                    else dict(choice=verify or pick))
        if decision["choice"] in reader.PAIRS:
            stop, lookup = reader.PAIRS[decision["choice"]]
            decision["endpoint"] = lookup if role == "primary" else stop
        return decision
    return c.dispatch(dict(token=c.token,op="ask",text=text), model)[0]


class MemoryTests(unittest.TestCase):
    def test_unbound_pair_never_changes_a_grant_even_if_both_say_the_same_thing(self):
        for both in (False, True):
            for code in reader.PAIRS:
                c = Call()
                if both:
                    classify(c, "Lookup", "ask_scarf")
                    c.click("reveal", "scarf", c.token)
                old = c.token
                def legacy(s, words, role):
                    return dict(choice=code, evidence=words) if role=="primary" else dict(choice=code)
                r = c.dispatch(dict(op="ask", token=old, text="Two requests"), legacy)[0]
                expected = ["glasses", "scarf"] if both else ["glasses"]
                self.assertEqual((r["blocked"], r["paused"]), (expected, []))
                self.assertFalse(c.preview or r["delivered"] or c.s.offer)
                self.assertFalse(c.click("resolveKeep", "glasses", old)["delivered"])
                self.assertEqual(c.click("night", None, c.token)["blocked"], expected)
                self.assertEqual(classify(c, "Follow-up", "ask_glasses")["blocked"], expected)
                self.assertIsNone(c.preview)
                self.assertFalse(c.click("resolveKeep", "glasses", c.token)["delivered"])
                self.assertIsNone(c.preview)

    def test_both_directions_need_independent_endpoints_and_a_fresh_click(self):
        for code, (stop, fetch) in reader.PAIRS.items():
            for primary, check in ((fetch,stop), (fetch,fetch), (stop,stop), (stop,fetch),
                                   (None,stop), (fetch,None), (fetch,"timeout")):
                c = Call()
                classify(c,"Lookup","ask_scarf")
                c.click("reveal","scarf",c.token)
                def read(session, words, role):
                    if role == "primary":
                        return dict(choice=code, evidence=words, endpoint=primary)
                    if check == "timeout":
                        raise TimeoutError()
                    return dict(choice=code, endpoint=check)
                r = c.dispatch(dict(op="ask", text="Pair", token=c.token),read)[0]
                self.assertFalse(r["delivered"])
                if primary==fetch and check==stop:
                    self.assertEqual((r["action"],r["target"],r["paused"]),("review",fetch,[stop]))
                    self.assertTrue(c.click("reveal",fetch,c.token)["delivered"])
                else:
                    self.assertEqual((r["blocked"],r["paused"]),(["glasses","scarf"],[]))
                    self.assertIsNone(c.preview)
                    self.assertFalse(c.click("reveal",fetch,c.token)["delivered"])

    def test_complete_pair_with_unheard_stop_is_still_ineligible(self):
        c=Call()
        r=classify(c,"Two requests","pause_scarf_ask_glasses")
        self.assertEqual((r["blocked"],r["paused"]),(["glasses"],[]))
        self.assertFalse(c.preview or r["delivered"])
        self.assertEqual(classify(c, "Separate question", "ask_scarf")["action"], "review")
        self.assertEqual(c.click("reveal","scarf", c.token)["blocked"], ["glasses"])

    def test_ambiguous_follow_up_to_unverified_answer_is_not_a_release(self):
        c = Call()
        ticket = c.begin("Incomplete. More.")
        c.propose(ticket, dict(choice="ask_scarf", evidence="Incomplete."), None)
        self.assertEqual(classify(c, "Unresolved", "clarify")["blocked"], ["scarf"])
        c.click("night",None,c.token)
        self.assertEqual(classify(c,"Lookup","ask_scarf")["unconfirmed"], ["scarf"])
        self.assertIsNone(c.preview)
        self.assertNotIn("scarf",c.s.heard)

    def test_paired_stop_precedes_and_outlives_the_other_selection(self):
        for op in ("reveal","decline","night"):
            c = Call()
            r = classify(c, "Two requests", "pause_glasses_ask_scarf")
            self.assertEqual((r["paused"],r["action"],r["target"]),(["glasses"],"review","scarf"))
            self.assertFalse(r["delivered"] or "scarf" in c.s.heard)
            self.assertEqual(r["also_paused"],"glasses")
            r = c.click(op, "scarf", c.token)
            self.assertEqual(r["delivered"],op == "reveal")
            self.assertEqual(r["paused"],["glasses"])
            self.assertFalse(classify(c,"Lookup","ask_glasses")["delivered"])
            self.assertIsNone(c.preview)

    def test_paired_stop_cannot_reuse_disputed_stale_or_unheard_permission(self):
        for other in ("wait","ask_scarf","pause_scarf_ask_glasses"):
            c = Call()
            r = classify(c, "Two requests", "pause_glasses_ask_scarf",other)
            self.assertEqual(r["paused"],[])
            self.assertIn("glasses",r["blocked"])
            self.assertFalse(c.preview or r["delivered"])
        c = Call()
        r = classify(c,"Unheard","pause_scarf_ask_glasses")
        self.assertFalse(r["paused"] or c.preview or r["delivered"])
        classify(c,"Two requests","pause_glasses_ask_scarf")
        c.s.base.next_plan["answers"][0]["edition"]="changed"
        self.assertFalse(c.click("reveal","scarf",c.token)["delivered"])
    def test_failed_lookup_then_stop_needs_an_explicit_new_request(self):
        c = Call()
        ticket = c.begin("Question. Context.")
        c.propose(ticket, dict(choice="ask_scarf", evidence="Question."), None)
        self.assertIsNone(c.preview)
        row = classify(c, "Stop that item", "pause_scarf")
        self.assertEqual((row["paused"], row["unconfirmed"]), ([], ["scarf"]))
        self.assertNotIn("scarf", c.s.heard)
        self.assertFalse(c.click("resolvePause", "scarf", c.token)["paused"])
        old = c.token
        self.assertEqual(classify(c, "Restore", "restore_scarf")["pending"], "none")
        self.assertEqual(classify(c, "Other item", "ask_glasses")["action"], "review")
        self.assertTrue(c.click("reveal","glasses",c.token)["delivered"])
        c.click("night",None,c.token)
        c.click("resolveKeep","scarf",old)
        self.assertEqual(classify(c, "Look up", "ask_scarf")["blocked"], ["scarf"])
        self.assertIsNone(c.preview)
        r = c.click("resolveKeep","scarf",c.token)
        self.assertFalse(r["blocked"] or r["delivered"])
        self.assertFalse(c.click("reveal","scarf",c.token)["delivered"])
        self.assertEqual(classify(c, "Look up", "ask_scarf")["action"], "review")
        self.assertTrue(c.click("reveal","scarf",c.token)["delivered"])

    def test_read_failure_cannot_undo_a_stop(self):
        for previous in (False, True):
            c = Call()
            if previous:
                classify(c, "Stop", "pause_glasses")
            def interrupted(s, text, role):
                if role == "check":
                    raise RuntimeError("Interrupted")
                return dict(choice="ask_scarf" if previous else "pause_glasses", evidence=text)
            r = c.dispatch(dict(op="ask",token=c.token,text="Decision"),interrupted)[0]
            self.assertFalse(r["delivered"] or r["checked"] or c.preview)
            self.assertEqual(r["paused"] if previous else r["blocked"], ["glasses"])
            if not previous:
                self.assertEqual(c.click("resolvePause","glasses",c.token)["paused"], ["glasses"])
            self.assertEqual(c.click("night",None,c.token)["paused"], ["glasses"])

    def test_disputed_stop_survives_night_until_a_fresh_explicit_choice(self):
        for first, other in (("wait","pause_glasses"), ("pause_glasses","wait")):
            for op in ("resolvePause","resolveKeep"):
                c = Call()
                r = classify(c, "Decision", first, other)
                self.assertEqual((r["blocked"], r["paused"], r["pending"]), (["glasses"], [], "none"))
                old = c.token
                c.click("night", None, c.token)
                c.click("resolveKeep", "glasses", old)
                c.click("resolveKeep", "scarf", c.token)
                for request in ("ask_glasses", "restore_glasses", "keep_glasses"):
                    row = classify(c, "Next", request)
                    self.assertEqual((row["blocked"], row["pending"]), (["glasses"], "none"))
                    self.assertFalse(row["delivered"] or c.preview)
                self.assertFalse(c.click("reveal", "glasses", c.token)["delivered"])
                self.assertEqual(classify(c, "Other item", "ask_scarf")["action"], "review")
                self.assertTrue(c.click("reveal", "scarf", c.token)["delivered"])
                r = c.click(op, "glasses", c.token)
                self.assertFalse(r["delivered"] or r["blocked"])
                r = classify(c, "Check", "ask_glasses")
                self.assertFalse(r["delivered"])
                if op == "resolvePause":
                    self.assertEqual(r["paused"], ["glasses"])
                    self.assertIsNone(c.preview)
                else:
                    self.assertEqual(r["action"], "review")
                    self.assertTrue(c.click("reveal", "glasses", c.token)["delivered"])

    def test_bad_quote_or_other_edition_change_cannot_clear_a_stop(self):
        for quote in ("caption", "invalid"):
            c = Call()
            ticket = c.begin("caption")
            if quote == "caption":
                c.s.base.next_plan["answers"][1]["edition"] = "changed"
            row = c.propose(ticket, dict(choice="pause_glasses", evidence=quote), dict(choice="wait"))
            self.assertEqual((row["blocked"], row["paused"]), (["glasses"], []))
            self.assertFalse(row["checked"] or row["delivered"])
            self.assertNotEqual(classify(c, "Follow up", "ask_glasses")["action"], "review")

    def test_disputed_targets_must_be_decided_separately(self):
        c = Call()
        classify(c, "Item", "ask_scarf")
        c.click("reveal", "scarf", c.token)
        r = classify(c, "Decision", "pause_scarf", "pause_glasses")
        self.assertCountEqual(r["blocked"], ["scarf", "glasses"])
        r = c.click("resolvePause", "scarf", c.token)
        self.assertEqual((r["blocked"], r["paused"]), (["glasses"], ["scarf"]))
        r = c.click("resolveKeep", "glasses", c.token)
        self.assertEqual((r["blocked"], r["paused"]), ([], ["scarf"]))
        self.assertFalse(r["delivered"])

    def test_unconfirmed_question_in_both_reads_without_delivery(self):
        c = Call()
        classify(c, "Where did it go?", "ask_scarf")
        self.assertNotIn("scarf", c.s.heard)
        self.assertEqual(c.s.history[-1]["subject"], "scarf")
        old = c.token
        seen = []
        def get(**args):
            ctx = json.loads(args["messages"][0]["content"])
            seen.append(ctx)
            fields = args["output_config"]["format"]["schema"]["properties"]
            out = {"act":"locate_item_now"}
            if "source" in fields:
                out["source"] = "whole"
            else:
                out = {"effect": "get_location_only_no_permission_change"}
            out.update(item="scarf",new_place="")
            out["owner"] = "joan"
            return SimpleNamespace(id="msg_test", model=reader.MODEL,
                content=[SimpleNamespace(type="text", text=json.dumps(out))],
                usage=SimpleNamespace(input_tokens=100, output_tokens=10,
                    cache_creation_input_tokens=0,cache_read_input_tokens=0), stop_reason="end_turn")
        client = SimpleNamespace(messages=SimpleNamespace(create=get))
        budget = SimpleNamespace(reserve=lambda *_:1, settle=lambda *_:True)
        with patch.object(reader.gateway, "LIST", reader.ROOT+"/list"), patch.object(reader,"connector",return_value=client):
            read = reader.Reader(sprite=True,budget=budget)
            r,_,_ = c.dispatch(dict(token=c.token,op="ask",text="Again?"),read)
        self.assertEqual(len(seen),2)
        for ctx in seen:
            self.assertEqual(ctx["conversation_focus"], "scarf")
            self.assertEqual(ctx["heard"], ["glasses"])
            self.assertEqual(ctx["recent_caller_action_topic_locationShown"][-1],
                             ["Where did it go?", "review","scarf",False])
        self.assertFalse(r["delivered"])
        self.assertFalse(c.click("reveal", "scarf", old)["delivered"])
        self.assertTrue(c.click("reveal", "scarf", c.token)["delivered"])
        self.assertEqual(len(c.s.history),3)
        self.assertEqual([row["delivered"] for row in c.s.history],[True,False,True])

    def test_disputed_object_gets_a_question_without_either_location(self):
        for a,b in (("scarf","glasses"),("glasses","scarf")):
            c=Call()
            classify(c, "Question", "ask_scarf")
            old = c.token
            row=classify(c, "Repeat", "ask_"+a, "ask_"+b)
            self.assertEqual(row["reply"], "Do you mean the glasses or the scarf?")
            self.assertFalse(row["delivered"] or row["checked"])
            self.assertEqual(row["pending"], "none")
            self.assertIsNone(c.preview)
            self.assertFalse(c.click("reveal","scarf",old)["delivered"])
            self.assertNotIn("scarf",c.s.heard)

    def test_cancel_then_restore_across_night(self):
        c=Call()
        classify(c,"Stop","pause_glasses")
        c.click("night",None,c.token)
        classify(c,"Restore","restore_glasses")
        old=c.token
        row=classify(c,"Withdrawal","wait")
        self.assertEqual((row["pending"],row["paused"]),("none",["glasses"]))
        self.assertFalse(c.click("confirm",None,old)["delivered"])
        self.assertIn("glasses",c.s.disabled)
        self.assertEqual(classify(c,"Restore again","restore_glasses")["pending"],"glasses")
        row=c.click("confirm",None,c.token)
        self.assertEqual((row["action"],row["paused"],row["delivered"]),("confirm",[],False))

    def test_review_cannot_enable_pause_or_restore(self):
        c=Call()
        classify(c, "Question", "ask_scarf")
        r=classify(c, "Correction", "pause_scarf")
        self.assertEqual(r["action"],"clarify")
        self.assertIn("the scarf answer yet",r["reply"])
        self.assertIn("pause it after you hear it",r["reply"])
        self.assertEqual(r["blocked"],[])
        self.assertEqual(r["paused"],[])
        self.assertNotIn("blue chair",r["reply"])
        self.assertIsNone(c.s.offer)
        self.assertNotIn("scarf",c.s.heard)

    def test_expired_fact_not_exposed_even_on_matching_click(self):
        c=Call()
        classify(c,"Question","ask_scarf")
        c.s.base.next_plan["answers"][1]["edition"]="changed"
        r=c.click("reveal","scarf",c.token)
        self.assertFalse(r["delivered"])
        self.assertNotIn("scarf",c.s.heard)
        self.assertEqual(len(c.s.history),2)

    def test_disagreement_cannot_pause(self):
        c=Call()
        r=classify(c, "Setting correction", "pause_glasses", "keep_glasses")
        self.assertFalse(r["checked"])
        self.assertEqual(r["paused"],[])
        self.assertEqual(r["pending"],"none")

    def test_night_clears_topic_but_preserves_pause(self):
        c=Call()
        classify(c,"Correction","pause_glasses")
        for i in range(9):
            classify(c,str(i),"ask_scarf")
        self.assertEqual(len(c.s.history),6)
        self.assertNotIn("scarf",c.s.heard)
        c.click("night",None,c.token)
        self.assertEqual(len(c.s.history),1)
        self.assertEqual(c.s.history[0]["subject"],"none")
        self.assertIn("glasses",c.s.disabled)
        self.assertFalse(c.click("reveal","scarf",c.token)["delivered"])

    def test_typed_button_text_cannot_perform_an_operation(self):
        c=Call()
        classify(c,"Correction","pause_glasses")
        classify(c,"Ask to restore","restore_glasses")
        r=classify(c,"[Confirm]","wait")
        self.assertIn("glasses",r["paused"])
        self.assertEqual(r["pending"],"none")
        r=classify(c,"[Next night]","wait")
        self.assertNotIn("new night",r["reply"])
        self.assertIn("glasses",r["paused"])
        self.assertGreater(len(c.s.history),1)

    def test_real_date_rollover_invalidates_same_day_fact(self):
        c=Call()
        s=c.s
        day=s.base.now.date()
        for p in [s.base.plan, s.base.next_plan]:
            p["answers"][1]["until"]=day.isoformat()
        s.grants=s.editions()
        classify(c,"Location","ask_scarf")
        self.assertTrue(c.click("reveal","scarf",c.token)["delivered"])
        classify(c,"Correction","pause_scarf")
        self.assertEqual(s.current_items(s.disabled),["scarf"])
        night=c.click("night",None,c.token)
        self.assertEqual((s.base.now.date()-day).days,1)
        self.assertNotIn("scarf",night["next_active"]+night["paused"])
        self.assertNotIn("scarf",s.current_items(s.heard))
        self.assertEqual(s.last_shown(),"none")
        self.assertFalse(classify(c,"Again","ask_scarf")["delivered"])
        self.assertIsNone(c.preview)
        self.assertEqual(classify(c,"Resume","restore_scarf")["pending"],"none")

    def test_recent_delivery_survives_eviction_but_not_a_change_of_edition(self):
        c=Call()
        classify(c,"Location","ask_scarf")
        c.click("reveal","scarf",c.token)
        for i in range(7):
            classify(c,str(i),"wait")
        self.assertEqual(c.s.last_shown(),"scarf")
        self.assertFalse(any(t["delivered"] for t in c.s.history))
        c.s.base.plan["answers"][1]["edition"]="different"
        self.assertEqual(c.s.last_shown(),"none")
        self.assertEqual(c.s.current_items(c.s.heard),["glasses"])

if __name__ == "__main__":
    unittest.main()

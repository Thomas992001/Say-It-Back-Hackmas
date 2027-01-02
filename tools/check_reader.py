"""Offline tests of the decision boundary. All Claude readings are simulated."""
from pathlib import Path
import json
import sys
from types import SimpleNamespace as NS
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from showcase import reader
from showcase.door import Call


def fake(choice, evidence=None, reason="end_turn", output=18, owner="joan"):
    role = "primary" if evidence is not None else "check"
    action, _, item = (choice or "").partition("_")
    if "_ask_" in item:
        stop, lookup = item.split("_ask_")
        action, item = choice, lookup if role == "primary" else stop
    key = next((k for k,v in reader.READINGS[role].items() if v == action), None)
    verdict = {"item": item or "none", "owner": owner,
               "new_place": "location" if action == "conflict" else ""}
    if role == "primary":
        verdict.update(act=reader.WIRE[role].get(key, key), source="whole")
    else:
        verdict["effect"] = reader.WIRE[role].get(key, key)
    return NS(stop_reason=reason, content=[NS(type="text", text=json.dumps(verdict))],
              usage=NS(input_tokens=930, output_tokens=output, cache_read_input_tokens=None,
                       cache_creation_input_tokens=0))


class ReaderTests(unittest.TestCase):
    def mocked(self, module, name, *args, **kwargs):
        m = patch.object(module, name, *args, **kwargs)
        self.addCleanup(m.stop)
        return m.start()

    def setUp(self):
        self.mocked(reader.gateway, "LIST", reader.ROOT + "/list")
        self.addr = reader.ROOT + "/anthropic/one"
        self.door = self.mocked(reader.gateway, "door", return_value=self.addr)
        self.client = self.mocked(reader, "sprite_client")
        self.read = self.client.return_value.messages.create
        self.key = self.mocked(reader.keys, "get", side_effect=AssertionError)
        self.local = self.mocked(reader.model, "client", side_effect=AssertionError)
        self.budget = MagicMock()
        self.budget.reserve.side_effect = range(24)
        self.budget.settle.return_value = None
        self.call = Call()
        self.r = reader.Reader(sprite=True, budget=self.budget)

    def ask(self, text, choice, follow=None):
        self.read.side_effect = [fake(choice, text), fake(follow)]
        return self.call.dispatch({"op": "ask", "token": self.call.token, "text": text}, self.r)[0]

    def pause(self):
        row = self.ask("Don't tell me that anymore.", "pause_glasses", "pause_glasses")
        self.assertEqual(row["paused"], ["glasses"])

    def test_owner_is_independent_of_the_object_and_action(self):
        for code in ("ask_glasses", "pause_glasses", "pause_glasses_ask_scarf", "restore_glasses"):
            for owner, result in (("other","unknown"), ("uncertain","clarify"), ("no_item","clarify")):
                self.read.side_effect = [fake(code,"Request",owner=owner)]
                r = self.call.dispatch(dict(op="ask",text="Request",token=self.call.token),self.r)[0]
                self.assertEqual(r["action"],result)
                self.assertFalse(r["delivered"] or r["paused"] or self.call.preview)

    def test_owner_mismatch_on_second_read_withholds_disclosure(self):
        self.read.side_effect = [fake("ask_scarf", "Request"), fake("ask_scarf", owner="other")]
        r = self.call.dispatch(dict(op="ask",text="Request",token=self.call.token),self.r)[0]
        self.assertFalse(r["delivered"] or self.call.preview)
        self.assertFalse(self.call.click("reveal", "scarf", self.call.token)["delivered"])

    def test_agreeing_new_location_is_not_a_saved_fact(self):
        before = self.call.s.editions()
        r = self.ask("A new location", "conflict_glasses", "conflict_glasses")
        self.assertEqual((r["blocked"],r["paused"]),(["glasses"],[]))
        self.assertFalse(r["delivered"])
        self.assertEqual(self.call.click("resolvePause","glasses",self.call.token)["paused"],["glasses"])
        self.assertEqual(before, self.call.s.editions())

    def test_independent_timing_veto_cannot_release_or_change_an_answer(self):
        for choice in ("ask_glasses", "pause_glasses"):
            msg = "A withdrawn proposal"
            check = fake("wait")
            self.read.side_effect = [fake(choice, msg), check]
            row = self.call.dispatch(dict(op="ask",text=msg,token=self.call.token), self.r)[0]
            self.assertEqual((row["pending"],row["paused"]),("none",[]))
            if choice == "pause_glasses":
                self.assertEqual((row["action"],row["blocked"]),("clarify",["glasses"]))
            else:
                self.assertEqual((row["action"],row["blocked"]),("wait",[]))
            self.assertFalse(row["delivered"])
            self.assertIsNone(self.call.preview)

    def test_timing_veto_cannot_reinstate_a_paused_answer(self):
        self.ask("Objection", "pause_glasses", "pause_glasses")
        self.assertIn("glasses", self.call.s.disabled)
        words = "A proposed change deferred"
        check = fake("wait")
        self.read.side_effect = [fake("restore_glasses", words), check]
        row = self.call.dispatch(dict(op="ask",text=words,token=self.call.token), self.r)[0]
        self.assertEqual((row["action"], row["pending"], row["paused"]), ("wait","none",["glasses"]))
        self.assertIsNone(self.call.s.offer)

    def test_location_request_is_not_a_restore_offer(self):
        self.pause()
        row = self.ask("And where did I put my glasses?", "restore_glasses", "ask_glasses")
        self.assertEqual(row["pending"], "none")
        self.assertFalse(row["delivered"])
        self.assertEqual(row["paused"], ["glasses"])
        self.assertFalse(row["checked"])
        self.assertEqual(self.read.call_count, 4)
        first, check = self.read.call_args_list[-2:]
        self.assertEqual(first.kwargs["messages"], check.kwargs["messages"])
        self.assertNotEqual(first.kwargs["system"], check.kwargs["system"])

    def test_quiet_output_is_not_a_persistent_stop(self):
        for primary, check, silent in (("mute_reply", "skip_output", True),
                                       ("defer", "give_time", False),
                                       ("mute_reply", "give_time", False)):
            self.call = Call()
            text = "Output choice"
            shared = dict(item="glasses", owner="joan", new_place="")
            values = [dict(shared, act=primary, evidence=text), dict(shared, effect=check)]
            def read(session, words, role):
                return reader.normalize(role, values.pop(0), words)
            r = self.call.dispatch(dict(op="ask", token=self.call.token, text=text), read)[0]
            self.assertEqual((r["action"], bool(r.get("silent")), r["paused"], r["blocked"]),
                             ("wait", silent, [], []))
            self.assertFalse(r["delivered"] or self.call.preview or self.call.s.offer)
            if silent:
                self.assertEqual(r["reply"], "This reply is silent. Your answer settings are unchanged.")
            self.assertEqual(self.call.click("night", None, self.call.token)["paused"], [])
            self.assertEqual(self.ask("Lookup", "ask_glasses", "ask_glasses")["action"], "review")

    def test_silence_cannot_restore_or_silently_pause(self):
        def send(effect):
            shared = dict(item="glasses", owner="joan", new_place="")
            values = [dict(shared, act="mute_reply", evidence="Request"), dict(shared, effect=effect)]
            return self.call.dispatch(dict(op="ask", token=self.call.token, text="Request"),
                lambda s,t,r: reader.normalize(r,values.pop(0),t))[0]
        r = send("silence_source")
        self.assertEqual((r["paused"], r["blocked"]), ([], ["glasses"]))
        self.assertFalse(r["delivered"] or r.get("silent"))
        self.call.click("resolvePause", "glasses", self.call.token)
        r = self.ask("Offer", "restore_glasses", "restore_glasses")
        self.assertEqual(r["pending"], "glasses")
        old = self.call.token
        r = send("skip_output")
        self.assertEqual((r["silent"],r["pending"],r["paused"]), (True,"none",["glasses"]))
        self.assertFalse(self.call.click("confirm",None,old)["delivered"])
        self.assertEqual(self.call.click("night",None,self.call.token)["paused"],["glasses"])

    def test_only_an_agreed_reference_survives_a_disputed_lookup(self):
        for other, owner, subject in (("scarf","joan","scarf"), ("scarf","other","none"),
                                      ("glasses","joan","none"), ("ambiguous","joan","none")):
            self.call = Call()
            values = [dict(act="lookup", item="scarf", owner="joan", new_place="", evidence="Question"),
                      dict(effect="outside_scope", item=other, owner=owner, new_place="")]
            row = self.call.dispatch(dict(op="ask",token=self.call.token,text="Question"),
                lambda s,t,r: reader.normalize(r,values.pop(0),t))[0]
            self.assertEqual((row["action"], row["subject"]), ("clarify", subject))
            self.assertEqual(self.call.s.history[-1]["subject"], subject)
            self.assertFalse(row["delivered"] or self.call.preview or self.call.s.offer)
            self.assertNotIn("scarf", self.call.s.heard)
            self.assertEqual(self.call.s.last_shown(), "glasses")
            self.assertEqual(self.call.click("night",None,self.call.token)["subject"], "none")

    def test_replacement_evidence_must_come_from_this_final_request(self):
        for act, place in (("propose_place",""), ("propose_place","old"),
                           ("propose_place","invented"), ("lookup","new")):
            with self.assertRaises(ValueError):
                reader.normalize("primary",dict(act=act,item="scarf",owner="joan",
                    evidence="new",new_place=place),"old new")
        for owner in ("other","uncertain","no_item"):
            v = reader.normalize("primary",dict(act="pause_glasses_find_scarf",item="scarf",
                owner=owner,evidence="both",new_place=""),"both")
            self.assertNotIn("referent",v)
            self.assertIn(v["choice"],("unknown","clarify"))

    def test_hypothetical_lookup_of_a_paused_item_is_text_only(self):
        self.pause()
        row = self.ask("What would the phone say if I asked for my glasses?", "ask_glasses")
        self.assertEqual(row["reply"], "The glasses answer is paused.")
        self.assertEqual(row["pending"], "none")
        self.assertFalse(row["delivered"])
        self.assertEqual(self.read.call_count, 3)

    def test_restore_without_independent_reading_is_refused(self):
        self.pause()
        t = self.call.begin("Bring them back.")
        row = self.call.propose(t, {"choice": "restore_glasses", "evidence": t.text}, None)
        self.assertEqual(row["pending"], "none")
        self.assertEqual(row["paused"], ["glasses"])

    def test_restore_needs_two_agreeing_reads_and_one_click(self):
        self.pause()
        row = self.ask("Use my glasses answer again.", "restore_glasses", "restore_glasses")
        self.assertEqual(row["pending"], "glasses")
        self.assertEqual(row["paused"], ["glasses"])
        self.assertEqual(self.call.click("confirm", None, self.call.token)["paused"], [])
        self.assertEqual(self.read.call_count, 4)

    def test_connector_only_and_settled_usage(self):
        row = self.ask("Take a moment.", "wait", "wait")
        self.assertEqual(row["action"], "wait")
        self.assertEqual(self.door.call_count, 2)
        self.door.assert_called_with("anthropic")
        self.assertEqual(self.client.call_count, 2)
        self.client.assert_called_with(self.addr)
        self.key.assert_not_called()
        self.local.assert_not_called()
        self.assertEqual([args.args for args in self.budget.reserve.call_args_list],
                         [("primary", reader.RESERVE), ("check", reader.RESERVE)])
        self.assertEqual([args.args for args in self.budget.settle.call_args_list],
                         [(0, 1020), (1, 1020)])
        self.assertEqual(self.r.entries, [])

    def test_no_connector_no_request(self):
        for url in ("", "https://api.anthropic.com", reader.ROOT + "/deepgram",
                    self.addr + "/another", self.addr + "?ref=1"):
            self.door.return_value = url
            with self.assertRaises(RuntimeError):
                self.ask("Where are they?", "ask_glasses")
        self.budget.reserve.assert_not_called()
        self.client.assert_not_called()

    def test_public_reader_requires_internal_list_and_durable_budget(self):
        with self.assertRaises(ValueError):
            reader.Reader(sprite=True)
        self.mocked(reader.gateway, "LIST", "https://example.invalid/list")
        with self.assertRaises(ValueError):
            reader.Reader(sprite=True, budget=self.budget)

    def test_missing_or_exhausted_allowance_stops_before_inference(self):
        for refusal in (False, None):
            self.budget.reserve.side_effect = [refusal]
            with self.assertRaises(RuntimeError):
                self.ask("Where are they?", "ask_glasses")
        self.read.assert_not_called()

    def test_interrupted_second_read_keeps_reservation_and_no_preview(self):
        for failure in (TimeoutError(), fake("ask_glasses", reason="max_tokens"),
                        fake("ask_glasses", output=reader.MAX_OUTPUT + 1),
                        fake("ask_glasses", output=None)):
            self.budget.settle.reset_mock()
            self.read.side_effect = [fake("ask_glasses", "Where are they?"), failure]
            with self.assertRaisesRegex(RuntimeError, "could not be verified"):
                self.call.dispatch({"op": "ask", "token": self.call.token,
                                    "text": "Where are they?"}, self.r)
            self.assertIsNone(self.call.preview)
            self.assertFalse(self.r.halted)
            self.assertEqual(self.budget.settle.call_count, 1)

    def test_bad_quote_does_not_trigger_an_extra_read(self):
        read = MagicMock(return_value=dict(choice="ask_glasses", evidence="My glasses?"))
        row, *_ = self.call.dispatch({"op": "ask", "token": self.call.token,
                                      "text": "My glasses? No, I meant the keys."}, read)
        self.assertFalse(row["checked"])
        self.assertEqual(read.call_count, 1)
        self.assertIsNone(self.call.preview)

    def test_anchor_is_a_current_suffix_and_not_model_text(self):
        text = "First request. Correction, final instruction!"
        base = dict(act="locate_item_now", owner="joan", item="glasses", new_place="")
        for pointer, quote in (("whole",text), ("part_2","Correction, final instruction!"),
                               ("part_3","final instruction!")):
            vote = reader.decode("primary",dict(base,source=pointer),text)
            self.assertEqual(reader.normalize("primary",vote,text)["evidence"],quote)
        for bad in ("part_4", "part_1", "part_0", "part_02", "Correction", None, [], True):
            with self.assertRaises(ValueError):
                reader.decode("primary",dict(base,source=bad),text)
        with self.assertRaises(ValueError):
            reader.decode("primary",dict(base,source="whole",evidence="First request."),text)

    def test_provider_does_not_get_dynamic_enum_or_output_arbitrary_quotes(self):
        payload = reader.wire_schema("primary")["properties"]
        self.assertNotIn("evidence",payload)
        self.assertEqual(len(payload["source"]["enum"]),8)
        self.assertNotIn("source",reader.wire_schema("check")["properties"])
        text = "a, b, c, d, e, f, g, h, i"
        self.assertEqual(len(reader.source_parts(text)),8)
        self.assertEqual(text[reader.source_parts(text)["part_8"]:],"h, i")

    def test_earlier_place_cannot_validate_a_later_clause(self):
        text = "On a table. That was just a guess."
        vote = reader.decode("primary",dict(act="propose_place", owner="joan",
            item="glasses",new_place="table",source="part_2"),text)
        with self.assertRaises(ValueError):
            reader.normalize("primary",vote,text)

    def test_foreign_pronoun_cannot_quarantine_my_unheard_answer(self):
        ticket = self.call.begin("Earlier query")
        self.call.propose(ticket,dict(choice="ask_scarf",evidence="not present"),None)
        self.assertEqual(self.call.s.uncertain(),["scarf"])
        for act in ("ambiguous","lookup","suspend_answer","reactivate","mute_reply"):
            def foreign(session,text,role):
                self.assertEqual(role,"primary")
                return reader.normalize(role,dict(act=act,item="ambiguous",
                    owner="other",new_place="",evidence=text),text)
            row=self.call.dispatch(dict(op="ask",token=self.call.token,text="Other owner"),foreign)[0]
            self.assertEqual((row["action"],row["blocked"],row["paused"]),("unknown",[],[]))
            self.assertFalse(row["delivered"] or self.call.preview or self.call.s.offer)
        self.assertEqual(self.call.s.uncertain(),["scarf"])
        self.assertEqual(self.ask("My own question","ask_scarf","ask_scarf")["action"],"review")
        self.assertTrue(self.call.click("reveal","scarf",self.call.token)["delivered"])

    def test_wrong_source_id_cannot_become_permission(self):
        bad = fake("ask_glasses","Current question")
        data = json.loads(bad.content[0].text)
        bad.content[0].text = json.dumps(dict(data,source="part_8"))
        self.read.side_effect = [bad]
        row = self.call.dispatch(dict(op="ask",token=self.call.token,text="Current question"),self.r)[0]
        self.assertEqual((row["action"], row["checked"], row["delivered"]), ("clarify",False,False))
        self.assertFalse(self.call.preview or self.call.s.disabled or self.call.s.offer)
        self.assertEqual(self.read.call_count,1)

    def test_disjoint_sound_and_answer_controls(self):
        for act,effect,expected in (
            ("quiet_audio_only_this_reply","suppress_sound_only_keep_settings","mute"),
            ("turn_off_item_answer_or_reminders","disable_use_of_specific_saved_answer","pause"),
            ("defer","give_time","wait")):
            self.call = Call()
            base = dict(owner="joan",item="glasses",new_place="")
            def reply(session,text,role):
                data = dict(base,act=act,source="whole") if role=="primary" else dict(base,effect=effect)
                return reader.normalize(role,reader.decode(role,data,text),text)
            row = self.call.dispatch(dict(op="ask",token=self.call.token,text="Request"),reply)[0]
            self.assertEqual(bool(row.get("silent")),expected=="mute")
            self.assertEqual(row["paused"],["glasses"] if expected=="pause" else [])
            self.assertEqual(self.call.click("night",None,self.call.token)["paused"],row["paused"])

    def test_unusable_completed_reading_keeps_the_call_alive(self):
        wrong = fake("conflict_glasses","Question")
        payload = json.loads(wrong.content[0].text)
        wrong.content[0].text = json.dumps(dict(payload,new_place=""))
        self.read.side_effect = [wrong]
        r = self.call.dispatch(dict(op="ask",token=self.call.token,text="Question"),self.r)[0]
        self.assertEqual((r["action"],r["paused"],r["blocked"]),("clarify",[],[]))
        self.assertFalse(r["checked"] or r["delivered"] or self.r.halted or self.call.preview)
        self.budget.settle.assert_called_once_with(0,1020)
        self.assertEqual(self.read.call_count,1)
        self.pause()

    def test_grounded_denial_does_not_save_a_replacement(self):
        words = "Different place. The saved answer is wrong."
        base = dict(item="glasses",owner="joan",new_place="Different place")
        before = self.call.s.editions()
        values = [dict(base,act="reject_saved",evidence=words),dict(base,effect="invalidated_fact")]
        row = self.call.dispatch(dict(op="ask",token=self.call.token,text=words),
            lambda s,t,r: reader.normalize(r,values.pop(0),t))[0]
        self.assertEqual(row["paused"], ["glasses"])
        self.assertEqual(self.call.s.editions(),before)
        self.assertFalse(row["delivered"] or self.call.preview)
        self.assertNotIn(base["new_place"],row["reply"])
        for bad in ("earlier suggestion", " "):
            with self.assertRaises(ValueError):
                reader.normalize("primary",dict(base,act="reject_saved",evidence=words,new_place=bad),words)

    def test_owner_disagreement_does_not_create_a_failed_personal_lookup(self):
        self.read.side_effect = [fake("ask_scarf","Other owner"),fake("ask_scarf",owner="other")]
        self.call.dispatch(dict(op="ask",token=self.call.token,text="Other owner"),self.r)
        self.assertFalse(self.call.s.uncertain() or self.call.preview)
        self.assertEqual(self.ask("Unclear","clarify")["blocked"],[])
        self.assertEqual(self.ask("Personal","ask_scarf","ask_scarf")["action"],"review")

    def test_conflicting_topic_cannot_pause_previous_answer_by_inertia(self):
        r = self.ask("Unopened question","ask_scarf","ask_scarf")
        old = self.call.token
        self.assertEqual(r["action"],"review")
        self.ask("Reference","ask_scarf","ask_glasses")
        row = self.ask("Stop that","pause_glasses","pause_glasses")
        self.assertEqual((row["blocked"],row["paused"]),(["glasses"],[]))
        self.assertFalse(self.call.click("resolvePause","glasses",old)["checked"])
        self.assertEqual(self.call.click("resolveKeep","glasses",self.call.token)["blocked"],[])
        self.assertEqual(self.ask("Question","ask_scarf","ask_scarf")["action"],"review")
        self.assertTrue(self.call.click("reveal","scarf",self.call.token)["delivered"])
        self.assertEqual(self.ask("Pause","pause_scarf","pause_scarf")["paused"],["scarf"])

    def test_local_meter_remains_bounded(self):
        self.mocked(reader.gateway, "LIST", "")
        self.mocked(reader.model, "BASE", "https://api.anthropic.com")
        self.mocked(reader.model, "MODEL", reader.MODEL)
        self.key.side_effect = None
        self.key.return_value = "unused"
        self.local.side_effect = None
        self.local.return_value = self.client.return_value
        self.r = reader.Reader(reader.RESERVE)
        with self.assertRaises(RuntimeError):
            self.ask("Just a minute.", "wait", "wait")
        self.assertEqual(self.r.entries[0]["units"], 1020)
        with self.assertRaises(RuntimeError):
            self.ask("Where is my scarf?", "ask_scarf")
        self.assertEqual(self.read.call_count, 1)


if __name__ == "__main__":
    unittest.main()

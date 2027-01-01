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


def fake(choice, evidence=None, reason="end_turn", output=18):
    verdict = {"choice": choice}
    if evidence is not None:
        verdict["evidence"] = evidence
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
        row = self.ask("Don't tell me that anymore.", "pause_glasses")
        self.assertEqual(row["paused"], ["glasses"])

    def test_location_request_is_not_a_restore_offer(self):
        self.pause()
        row = self.ask("And where did I put my glasses?", "restore_glasses", "ask_glasses")
        self.assertEqual(row["pending"], "none")
        self.assertFalse(row["delivered"])
        self.assertEqual(row["paused"], ["glasses"])
        self.assertFalse(row["checked"])
        self.assertEqual(self.read.call_count, 3)
        first, check = self.read.call_args_list[-2:]
        self.assertEqual(first.kwargs["messages"], check.kwargs["messages"])
        self.assertNotEqual(first.kwargs["system"], check.kwargs["system"])

    def test_hypothetical_lookup_of_a_paused_item_is_text_only(self):
        self.pause()
        row = self.ask("What would the phone say if I asked for my glasses?", "ask_glasses")
        self.assertEqual(row["reply"], "The glasses answer is paused.")
        self.assertEqual(row["pending"], "none")
        self.assertFalse(row["delivered"])
        self.assertEqual(self.read.call_count, 2)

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
        self.assertEqual(self.read.call_count, 3)

    def test_connector_only_and_settled_usage(self):
        row = self.ask("Take a moment.", "wait")
        self.assertEqual(row["action"], "wait")
        self.door.assert_called_once_with("anthropic")
        self.client.assert_called_once_with(self.addr)
        self.key.assert_not_called()
        self.local.assert_not_called()
        self.budget.reserve.assert_called_once_with("primary", reader.RESERVE)
        self.budget.settle.assert_called_once_with(0, 1020)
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
        self.read.side_effect = [fake("ask_glasses", "My glasses?")]
        row, *_ = self.call.dispatch({"op": "ask", "token": self.call.token,
                                      "text": "My glasses? No, I meant the keys."}, self.r)
        self.assertFalse(row["checked"])
        self.assertEqual(self.read.call_count, 1)

    def test_local_meter_remains_bounded(self):
        self.mocked(reader.gateway, "LIST", "")
        self.mocked(reader.model, "BASE", "https://api.anthropic.com")
        self.mocked(reader.model, "MODEL", reader.MODEL)
        self.key.side_effect = None
        self.key.return_value = "unused"
        self.local.side_effect = None
        self.local.return_value = self.client.return_value
        self.r = reader.Reader(reader.RESERVE)
        self.ask("Just a minute.", "wait")
        self.assertEqual(self.r.entries[0]["units"], 1020)
        with self.assertRaises(RuntimeError):
            self.ask("Where is my scarf?", "ask_scarf")
        self.assertEqual(self.read.call_count, 1)


if __name__ == "__main__":
    unittest.main()

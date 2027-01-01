"""Offline checks of Desk, the real decision path and its durable cost ledger.

Only fictional inputs and local model doubles. No sockets, credentials or paid calls.
"""
import json
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from showcase import reader
from showcase.allowance import Allowance, Closed, Limit
from showcase.public import Busy, Desk, LIFE, QUESTIONS


class Clock:
    now = 1000

    def __call__(self):
        return self.now


class LedgerTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "allowance.sqlite"
        self.clock = Clock()
        self.book = self.open()

    def open(self):
        return Allowance(self.path, self.clock)

    def test_concurrent_reservations_and_settlements(self):
        self.book.init(54000, 2000)
        ready = threading.Barrier(8)

        def claim(_):
            db = self.open()
            ready.wait(timeout=10)
            try:
                return db.reserve("primary", 18000)
            except Limit:
                return None

        with ThreadPoolExecutor(8) as pool:
            accepted = [r for r in pool.map(claim, range(8)) if r is not None]
            self.assertEqual((len(accepted), len(set(accepted))), (3, 3))
            self.assertEqual(self.open().totals()["held"], 54000)
            jobs = [pool.submit(self.open().settle, ref, 12000) for ref in accepted]
            for job in jobs:
                job.result()
        self.assertEqual(self.open().totals(), dict(limit=54000, end=2000,
                                                    spent=36000, reads=3, held=0))
        self.open().reserve("check", 18000)
        with self.assertRaises(Limit):
            self.book.reserve("primary", 18000)

    def test_reopen_cannot_reset_a_pending_charge(self):
        self.book.init(18000, 2000)
        charge = self.book.reserve("check", 18000)
        new = self.open()
        with self.assertRaises(FileExistsError):
            new.init(36000, 4000)
        with self.assertRaises(Limit):
            new.reserve("primary", 18000)
        for amount in (0, 18001, -1, True):
            with self.assertRaises(Limit):
                new.settle(charge, amount)
        self.assertEqual(self.open().totals()["held"], 18000)
        new.settle(charge, 3000)
        with self.assertRaises(Limit):
            self.book.settle(charge, 3000)
        self.assertEqual(self.book.totals()["spent"], 3000)

    def test_timed_unlock_and_expiry(self):
        self.book.init(36000, 2000, initial=18000, unlock=1100)
        ref = self.book.reserve("primary", 18000)
        self.clock.now = 1099
        with self.assertRaises(Limit):
            self.book.reserve("check", 18000)
        self.clock.now = 1100
        self.book.reserve("check", 18000)
        self.book.settle(ref, 1000)
        self.clock.now = 2000
        with self.assertRaises(Closed):
            self.open().reserve("primary", 18000)

    def test_lost_model_response_retains_hold_and_closes_call(self):
        self.book.init(36000, 2000)
        usage = SimpleNamespace(input_tokens=500, output_tokens=100,
                                cache_creation_input_tokens=0, cache_read_input_tokens=0)
        text = "Where is my scarf today?"
        primary = SimpleNamespace(stop_reason="end_turn", usage=usage, content=[
            SimpleNamespace(type="text", text=json.dumps(dict(choice="ask_scarf", evidence=text)))])
        with patch.object(reader.gateway, "LIST", reader.ROOT + "/list"), \
                patch.object(reader, "connector") as connect:
            create = connect.return_value.messages.create
            create.side_effect = [primary, TimeoutError()]
            live = reader.Reader(sprite=True, budget=self.book)
            desk = Desk(live, 2000, self.clock)
            start = desk.run(dict(op="start"))
            body = dict(op="ask", token=start["token"], text=text)
            with self.assertRaises(RuntimeError):
                desk.run(body)
            with self.assertRaises(Closed):
                desk.run(body)
            self.assertFalse(desk.current)
            self.assertEqual(create.call_count, 2)
            self.assertEqual(self.open().totals(), dict(limit=36000, end=2000,
                                                       spent=1000, reads=1, held=18000))
            with self.assertRaises(Limit):
                self.open().reserve("primary", 18000)
        self.assertNotIn(text.encode(), self.path.read_bytes())


class DeskTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.outputs = []
        self.desk = Desk(self.read, self.clock.now + LIFE + 1000, self.clock)

    def read(self, session, text, role):
        expected, choice = self.outputs.pop(0)
        self.assertEqual(role, expected)
        if role == "primary":
            return dict(choice=choice, evidence=text)
        return dict(choice=choice)

    def ask(self, prior, text, choice, second=None):
        self.outputs = [("primary", choice)]
        if second:
            self.outputs.append(("check", second))
        row = self.press(prior, "ask", text=text)
        self.assertFalse(self.outputs)
        return row

    def start(self):
        return self.desk.run(dict(op="start"))

    def press(self, prior, op, **fields):
        return self.desk.run(dict(op=op, token=prior["token"], **fields))

    def held(self, row):
        self.assertFalse(row["delivered"])
        self.assertNotIn("kitchen drawer", row["reply"].lower())
        self.assertNotIn("blue chair", row["reply"].lower())

    def test_two_visitors_pause_independently(self):
        a, b = self.start(), self.start()
        a = self.ask(a, "Stop my glasses reminders.", "pause_glasses")
        b = self.ask(b, "My glasses again?", "ask_glasses", "ask_glasses")
        self.held(b)
        self.assertEqual(b["action"], "review")
        self.assertEqual(b["paused"], [])
        self.assertTrue(self.press(b, "reveal", item="glasses")["delivered"])
        a = self.ask(a, "My glasses again?", "ask_glasses")
        self.held(a)
        self.assertEqual(a["paused"], ["glasses"])
        self.assertIn("paused", a["reply"])
        self.assertEqual(a["remaining"], QUESTIONS - 2)

    def test_exit_discards_selection_and_old_turn(self):
        start = self.start()
        p = self.ask(start, "Where is my scarf?", "ask_scarf", "ask_scarf")
        with self.assertRaises(Closed):
            self.press(start, "night")
        self.assertIsNone(self.press(p, "end"))
        self.assertFalse(self.desk.current)
        with self.assertRaises(Closed):
            self.press(p, "reveal", item="scarf")
        self.held(self.press(self.start(), "reveal", item="scarf"))

    def test_restore_offer_only_survives_until_next_action(self):
        p = self.ask(self.start(), "Stop glasses reminders.", "pause_glasses")
        p = self.ask(p, "Please restart them.", "restore_glasses", "restore_glasses")
        self.assertEqual(p["pending"], "glasses")
        n = self.press(p, "night")
        self.assertEqual(n["pending"], "none")
        with self.assertRaises(Closed):
            self.press(p, "confirm")
        n = self.press(n, "confirm")
        self.assertEqual(n["paused"], ["glasses"])
        n = self.ask(n, "Start my glasses reminders.", "restore_glasses", "restore_glasses")
        n = self.press(n, "confirm")
        self.held(n)
        self.assertFalse(n["paused"])
        n = self.ask(n, "Glasses, please.", "ask_glasses", "ask_glasses")
        self.held(n)
        self.assertTrue(self.press(n, "reveal", item="glasses")["delivered"])

    def test_disagreement_neither_discloses_nor_invites_restore(self):
        s = self.ask(self.start(), "Where is it?", "ask_scarf", "ask_glasses")
        self.assertEqual(s["action"], "clarify")
        self.held(s)
        s = self.press(s, "reveal", item="scarf")
        self.held(s)
        s = self.ask(s, "Stop glasses reminders.", "pause_glasses")
        s = self.ask(s, "Where did I put them?", "restore_glasses", "ask_glasses")
        self.assertEqual(s["pending"], "none")
        self.assertEqual(s["paused"], ["glasses"])
        self.held(s)

    def test_expiry_at_exact_boundary(self):
        p = self.start()
        self.clock.now += LIFE - 1
        p = self.ask(p, "Wait.", "wait")
        self.clock.now += 1
        with self.assertRaises(Closed):
            self.press(p, "night")
        self.assertFalse(self.desk.current)

    def test_late_reply_never_reopens_call(self):
        p = self.start()
        def delayed_read(session, text, role):
            self.clock.now = self.desk.until
            return dict(choice="wait", evidence=text)
        self.desk.read = delayed_read
        with self.assertRaises(Closed):
            self.press(p, "ask", text="Wait.")
        self.assertFalse(self.desk.current)
        with self.assertRaises(Closed):
            self.start()

    def test_rate_limit_preserves_pause_and_draft_without_replaying_permission(self):
        row = self.ask(self.start(), "Stop.", "pause_glasses")
        row = self.ask(row, "Allow again.", "restore_glasses", "restore_glasses")
        self.assertEqual(row["pending"], "glasses")
        self.desk.asks.extend([self.clock.now] * (30 - len(self.desk.asks)))
        with self.assertRaises(Busy) as refusal:
            self.press(row, "ask", text="Wait.")
        held = refusal.exception.args[0]
        self.assertEqual(held["remaining"], row["remaining"])
        self.assertEqual(held["retry"], 60)
        self.assertEqual(held["paused"], ["glasses"])
        self.assertEqual(held["pending"], "none")
        self.held(held)
        with self.assertRaises(Closed):
            self.press(row, "confirm")
        self.clock.now += 60
        again = self.ask(held, "Wait.", "wait")
        self.assertEqual(again["paused"], ["glasses"])
        self.assertEqual(again["remaining"], held["remaining"] - 1)

    def test_question_limit_is_per_call(self):
        p = self.start()
        for _ in range(QUESTIONS):
            p = self.ask(p, "One moment.", "wait")
        self.assertEqual(p["remaining"], 0)
        with self.assertRaises(Limit):
            self.press(p, "ask", text="One moment.")
        self.assertEqual(self.start()["remaining"], QUESTIONS)


if __name__ == "__main__":
    unittest.main(verbosity=2)

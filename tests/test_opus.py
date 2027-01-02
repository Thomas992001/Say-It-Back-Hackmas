"""Offline checks of the actual SDK request and Opus-only rehearsal ledger."""
import contextlib
import io
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

import httpx2

from showcase import live, reader
from showcase.allowance import Allowance, Closed, Limit
from showcase.door import Call


def message():
    usage = dict(input_tokens=1234, output_tokens=56, cache_creation_input_tokens=0,
                 cache_read_input_tokens=0, service_tier="standard", speed="standard")
    text = json.dumps(dict(owner="joan", item="scarf", act="locate_item_now",
                           new_place="", source="whole"))
    return dict(id="msg_simulated", model="claude-opus-5-6", type="message", role="assistant",
                content=[dict(type="text", text=text)], usage=usage, stop_reason="end_turn")


class OpusTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.sqlite"
        self.now = 100
        self.book = Allowance(self.path, lambda: self.now)
        self.session = Call().s
        self.enterContext(patch.dict(os.environ, {
            "SAYITBACK_MODEL": "claude-opus-5-6", "SAYITBACK_CLAUDE_URL": reader.BASE,
            "ANTHROPIC_CUSTOM_HEADERS": "", "ANTHROPIC_BASE_URL": "https://wrong.invalid",
            "HTTPS_PROXY": "http://wrong.invalid", "HTTP_PROXY": "http://wrong.invalid",
        }))
        self.enterContext(patch.object(reader.gateway, "LIST", ""))
        self.key = self.enterContext(patch.object(reader.keys, "get", return_value="simulated-only"))
        # Exercise serialization and parsing with the installed SDK, stop at
        # the HTTP transport. No real requests, discovery, credentials or sockets.
        self.enterContext(patch("socket.getaddrinfo", side_effect=AssertionError))
        self.web = self.enterContext(patch.object(httpx2.HTTPTransport, "handle_request"))
        reader.sprite_client.cache_clear()
        self.addCleanup(reader.sprite_client.cache_clear)

    def test_no_implicit_or_excessive_grant(self):
        for amount in (None, -1, 0, 1.0, True, 20_000_001):
            with self.assertRaises(ValueError):
                reader.Reader(limit=amount)
            with self.assertRaises(ValueError):
                self.book.init(amount, 101)
        for end in (None, 99, 100, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                self.book.init(20_000_000, end)
        with self.assertRaises(ValueError):
            reader.Reader(limit=720_000, budget=self.book)
        self.assertFalse(self.path.exists())
        self.key.assert_not_called()
        with patch.object(live, "Reader") as create, patch.object(live, "serve") as serve:
            with contextlib.redirect_stderr(io.StringIO()):
                for args in ([], ["--fictional"], ["--budget-cents", "50"],
                             ["--fictional", "--budget-cents", "201"]):
                    with self.assertRaises(SystemExit):
                        live.main(args)
            create.assert_not_called()
            live.main(["--fictional", "--budget-cents", "50"])
            create.assert_called_once_with(limit=5_000_000)
            serve.assert_called_once_with(create.return_value)

    def test_no_alternate_model_or_endpoint(self):
        for override in ({"SAYITBACK_MODEL": "claude-haiku-5-5"},
                         {"SAYITBACK_CLAUDE_URL": "https://wrong.invalid"},
                         {"ANTHROPIC_CUSTOM_HEADERS": "Host: wrong.invalid"}):
            with patch.dict(os.environ, override), self.assertRaises(ValueError):
                reader.Reader(limit=720_000)
        for url in ("https://api.anthropic.com", reader.ROOT + "/anthropic/../other",
                    reader.ROOT + "/anthropic/one?other", reader.ROOT + "/anthropic/x%2Fy"):
            with self.assertRaises(RuntimeError):
                reader.sprite_client(url)
        self.web.assert_not_called()

    def test_legacy_balance_does_not_authorize_opus(self):
        with contextlib.closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE account (id, cap, until, first_cap, unlock, spent, reads)")
            db.execute("INSERT INTO account VALUES (1,660000,200,660000,0,1200,1)")
            db.execute("CREATE TABLE hold (id, value)")
            db.execute("INSERT INTO hold VALUES ('old',18000)")
        old = self.book.totals()
        with self.assertRaises(Closed):
            self.book.reserve("primary", 720_000)
        with self.assertRaises(Closed):
            self.book.settle("old", 40_000)
        with self.assertRaises(FileExistsError):
            self.book.init(15_000_000, 200)
        self.assertEqual(self.book.totals(), old)

    def test_local_sdk_wire_and_independent_bill(self):
        self.web.return_value = httpx2.Response(200, json=message())
        self.book.init(20_000_000, 200)
        read = reader.Reader(budget=self.book)
        self.addCleanup(read.client.close)
        self.assertEqual(read(self.session, "Question", "primary")["choice"], "ask_scarf")
        self.assertEqual(self.web.call_count, 1)
        req = self.web.call_args.args[0]
        self.assertEqual((req.method, str(req.url)), ("POST", "https://api.anthropic.com/v1/messages"))
        self.assertEqual(req.headers["x-api-key"], "simulated-only")
        self.assertEqual(set(req.extensions["timeout"].values()), {8})
        body = json.loads(req.content)
        self.assertEqual((body["model"], body["service_tier"], body["max_tokens"]),
                         ("claude-opus-5-6", "standard_only", 768))
        self.assertEqual(body["system"], reader.PROMPTS["primary"])
        self.assertNotIn("speed", body)
        self.assertEqual(self.book.totals(), dict(limit=20_000_000, spent=60_560, reads=1,
                                                  held=0, end=200))
        self.now = 200
        with self.assertRaises(Closed):
            read(self.session, "Question", "check")
        self.assertEqual(self.web.call_count, 1)

    def test_sprite_sdk_uses_only_one_connector_and_checks_receipt(self):
        reader.gateway.LIST = reader.ROOT + "/list"
        url = reader.ROOT + "/anthropic/rehearsal"
        listing = dict(connections=[dict(gateway_base_url=url)])
        self.book.init(15_000_000, 200)
        read = reader.Reader(sprite=True, budget=self.book)
        self.web.side_effect = [
            httpx2.Response(302, headers={"location": "https://wrong.invalid"}),
            httpx2.Response(200, json=dict(connections=listing["connections"] * 2)),
            httpx2.Response(200, json=listing),
            httpx2.Response(200, json=dict(message(), model="claude-haiku-5-5")),
        ]
        for _ in range(3):
            with self.assertRaises(RuntimeError):
                read(self.session, "Question", "primary")
        requests = [call.args[0] for call in self.web.call_args_list]
        self.assertEqual([str(req.url) for req in requests],
                         [reader.ROOT + "/list"] * 3 + [url + "/v1/messages"])
        self.assertEqual(requests[-1].headers["x-api-key"], "kept-by-fly")
        self.assertEqual(json.loads(requests[-1].content)["model"], "claude-opus-5-6")
        self.assertEqual(set(requests[0].extensions["timeout"].values()), {5})
        self.assertEqual(set(requests[-1].extensions["timeout"].values()), {8})
        self.key.assert_not_called()
        self.assertEqual(self.book.totals(), dict(limit=15_000_000, spent=0, reads=0,
                                                  held=720_000, end=200))

    def test_local_attempt_is_never_retried_or_redirected(self):
        for response in (httpx2.Response(307, headers={"location": "https://wrong.invalid"}),
                         httpx2.Response(429), httpx2.Response(503), httpx2.ReadTimeout("test")):
            self.web.reset_mock()
            self.web.side_effect = [response]
            read = reader.Reader(limit=20_000_000)
            self.addCleanup(read.client.close)
            for _ in range(2):
                with self.assertRaises(RuntimeError):
                    read(self.session, "Question", "primary")
            self.assertEqual(self.web.call_count, 1)
            self.assertEqual(read.entries, [dict(kind="primary", status="reserved", units=720_000)])

    def test_uncertain_receipts_hold_full_amount_until_no_room(self):
        bad = [dict(message(), id=""), dict(message(), model="wrong"), dict(message(), stop_reason=None)]
        for change in (dict(cache_read_input_tokens=None), dict(cache_creation_input_tokens=2),
                       dict(service_tier="priority"), dict(speed="fast"), dict(inference_geo="us"),
                       dict(input_tokens=14_161), dict(output_tokens=True), dict(output_tokens=769),
                       dict(server_tool_use=dict(web_search_requests=1, web_fetch_requests=0))):
            bad.append(dict(message(), usage=dict(message()["usage"], **change)))
        self.book.init(len(bad) * 720_000, 200)
        reader.gateway.LIST = reader.ROOT + "/list"
        with patch.object(reader, "connector") as connect:
            create = connect.return_value.messages.create
            read = reader.Reader(sprite=True, budget=self.book)
            for row in bad:
                usage = NS(**row["usage"])
                if hasattr(usage, "server_tool_use"):
                    usage.server_tool_use = NS(**usage.server_tool_use)
                create.return_value = NS(**dict(row, usage=usage,
                                                content=[NS(**item) for item in row["content"]]))
                with self.assertRaises(RuntimeError):
                    read(self.session, "Question", "primary")
            with self.assertRaises(Limit):
                read(self.session, "Question", "primary")
            self.assertEqual(create.call_count, len(bad))
        self.assertEqual(self.book.totals()["held"], len(bad) * 720_000)
        self.assertEqual(self.book.totals()["spent"], 0)

    def test_exact_worst_case_and_local_expiry(self):
        row = message()
        row["usage"].update(input_tokens=14_160, output_tokens=768)
        self.web.return_value = httpx2.Response(200, json=row)
        read = reader.Reader(limit=2 * 720_000)
        self.addCleanup(read.client.close)
        read(self.session, "Question", "primary")
        self.assertEqual(read.entries[0]["units"], 720_000)
        with patch.object(reader.time, "monotonic", return_value=read.expires):
            with self.assertRaises(RuntimeError):
                read(self.session, "Question", "check")
        self.assertEqual(self.web.call_count, 1)


if __name__ == "__main__":
    unittest.main()

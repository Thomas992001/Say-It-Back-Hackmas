"""The voice and the model, against stand-ins. No key, no network, no cost."""
import http.client
import json
import os
import pathlib
import runpy
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import fake_services as fake                      # noqa: E402
from sayitback import diary, gateway, keys, model, people, server, shelf, voice   # noqa: E402
from sayitback.family import new_plan              # noqa: E402
from sayitback.lines import every                  # noqa: E402

TERMINAL = mock.Mock(isatty=lambda: True)
KEYS = {"DEEPGRAM_API_KEY": "good", "ANTHROPIC_API_KEY": "good"}


class Bench(unittest.TestCase):
    def setUp(self):
        self.fake = fake.run()
        self.folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        base = f"http://127.0.0.1:{self.fake.server_port}"
        room = pathlib.Path(self.folder.name)
        for target, name, value in ((voice, "BASE", base), (model, "BASE", base), (voice, "CACHE", room / "voice"),
                                    (keys, "FILE", room / "keys.json")):
            p = mock.patch.object(target, name, value); p.start(); self.addCleanup(p.stop)
        p = mock.patch.dict(os.environ, KEYS); p.start(); self.addCleanup(p.stop)
        fake.state.update(transcript="friday at ten", confidence=0.98, notes=None, down=False, cut=False, doors=[], seen=[], no_pinecone=False, box={}, elsewhere="", role="helper", signed_in=True)
        self.site = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=self.site.serve_forever, args=(0.02,), daemon=True).start()

    def tearDown(self):
        for s in (self.site, self.fake):
            s.shutdown(), s.server_close()
        self.folder.cleanup()

    def ask(self, method, path, body=None, kind="application/json", host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.site.server_port, timeout=40)
        headers = {"Content-Type": kind} | ({"Host": host} if host else {})
        c.request(method, path, body if isinstance(body, (bytes, type(None))) else json.dumps(body), headers)
        r = c.getresponse(); data = r.read(); c.close()
        return r.status, json.loads(data) if "json" in r.getheader("Content-Type") else data

    def start(self, kind="change"):
        return self.ask("POST", "/api/start", {"kind": kind})[1]

    def seen(self, path):
        return [s for s in fake.state["seen"] if s["path"].startswith(path)]


class Services(Bench):
    def test_a_spoken_call_from_start_to_end(self):
        call = self.start()
        self.assertEqual(len(call["sounds"]), len(call["say"]))
        code, sound = self.ask("GET", call["sounds"][0])
        self.assertEqual((code, sound[:4]), (200, b"RIFF"))
        code, after = self.ask("POST", f"/api/hear/{call['id']}", b"x" * 900, "audio/webm;codecs=opus")
        self.assertEqual((code, after["outcome"], after["turns"][0]["listener"]), (200, "said_back", "claude"))

    def test_each_sentence_is_paid_for_once(self):
        address = self.start()["sounds"][0]
        self.ask("GET", address), self.ask("GET", address)
        self.assertEqual(len(self.seen("/v2/speak")), 1)

    def test_a_sentence_cut_short_is_noticed_and_not_kept(self):
        address = self.start()["sounds"][0]
        fake.state["cut"] = True
        self.assertEqual(self.ask("GET", address)[0], 502)      # the page then reads the line in the browser's voice
        fake.state["cut"] = False
        code, sound = self.ask("GET", address)
        self.assertEqual((code, sound), (200, fake.beep()))

    def test_every_sentence_is_ready_before_the_phone_rings(self):
        lines = list(dict.fromkeys(every(new_plan(), "change") + every(new_plan(), "night")))
        self.assertEqual(voice.prepare(lines), len(lines))
        made = len(self.seen("/v2/speak"))
        self.assertEqual(made, len(lines))
        for kind, replies in (("change", ("Thursday is it?", "monday at ten", "friday with ruth driving", "friday at ten")),
                              ("night", ("is it today", "how do i get home", "a man wants my card number", "thursday at ten"))):
            call = self.start(kind)
            sounds = [call["checking"], *call["sounds"]]
            for said in replies:
                if not call["over"]:
                    call = self.ask("POST", "/api/say", {"id": call["id"], "said": said})[1]
                    sounds += call["sounds"]
            for address in sounds:
                self.assertEqual(self.ask("GET", address)[0], 200)
        self.assertEqual(len(self.seen("/v2/speak")), made)     # nothing had to be made while she waited

    def test_a_refused_key_is_not_tried_for_every_sentence(self):
        with mock.patch.dict(os.environ, {"DEEPGRAM_API_KEY": "bad"}):
            self.assertEqual(voice.prepare([f"Line {i}." for i in range(60)]), 0)
        self.assertLess(len(self.seen("/v2/speak")), 10)

    def test_only_sentences_from_a_call_can_be_spoken(self):
        self.assertEqual(self.ask("GET", "/api/voice/" + "0" * 32)[0], 404)
        self.assertEqual(self.seen("/v2/speak"), [])

    def test_neither_listener_is_told_the_answer(self):
        call = self.start()
        fake.state["transcript"] = "yes dear"
        self.ask("POST", f"/api/hear/{call['id']}", b"x" * 900, "audio/webm")
        for word in ("Friday", "friday", "10%3A00", "quarter"):
            self.assertNotIn(word, self.seen("/v1/listen")[0]["path"])
        sent = json.loads(self.seen("/v1/messages")[0]["body"])["messages"][0]["content"]
        for word in ("Friday", "10:00", "ten", "Tom"):
            self.assertNotIn(word, sent)

    def test_a_doubtful_day_never_passes(self):
        call = self.start()
        fake.state["confidence"] = 0.4
        after = self.ask("POST", f"/api/hear/{call['id']}", b"x" * 900, "audio/webm")[1]
        self.assertEqual((after["turns"][0]["verdict"], after["over"]), ("unclear", False))

    def test_silence_is_not_a_mistake_but_does_not_go_on_for_ever(self):
        call = self.start()
        fake.state["transcript"] = ""
        send = lambda: self.ask("POST", f"/api/hear/{call['id']}", b"x" * 900, "audio/webm")[1]
        self.assertEqual((send()["turns"], send()["over"]), ([], False))
        last = send()
        self.assertEqual((last["outcome"], last["family"][0]["when"]), ("needs_family", "now"))

    def test_the_word_rules_carry_on_when_claude_does_not(self):
        for key, words in (("bad", "refused"), ("broke", "credit")):
            with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": key}):
                after = self.ask("POST", "/api/say", {"id": self.start()["id"], "said": "friday at ten"})[1]
            self.assertEqual((after["outcome"], after["turns"][0]["listener"]), ("said_back", "rules"))
            self.assertIn(words, after["trouble"])

    def test_a_fall_is_heard_even_if_the_model_misses_it(self):
        fake.state["notes"] = {"days": ["Friday"], "loose": ["10:00"]}
        after = self.ask("POST", "/api/say", {"id": self.start()["id"], "said": "friday at ten but i've had a fall"})[1]
        self.assertEqual(after["outcome"], "urgent")

    def test_mistakes_the_real_model_once_let_through(self):
        # Each is what the real model wrote for these words, at some point on 31 December.
        for said, notes, verdict in (
                ("Friday, yes, Tom's fetching me at ten o'clock, I'll be sat ready.", {"times": ["10:00"], "drivers": ["Tom"]}, "unclear"),
                ("It's Friday now. Mrs Ali is taking me in her car at quarter past nine.", {"pickups": ["9:15"]}, "unclear"),
                ("Friday at quarter past nine. That's when I'm to be at the clinic and Tom's taking me.", {"times": ["09:15"], "drivers": ["Tom"]}, "wrong"),
                ("Friday, ten o'clock. I'll get the number fourteen bus.", {"loose": ["10:00"]}, "unclear")):
            fake.state["notes"] = {"days": ["Friday"]} | notes
            after = self.ask("POST", "/api/say", {"id": self.start()["id"], "said": said})[1]
            self.assertEqual((after["over"], after["turns"][0]["verdict"]), (False, verdict), said)

    def test_a_bare_pickup_is_neither_a_mistake_nor_a_completed_visit(self):
        fake.state["notes"] = {"days": ["Friday"], "times": ["09:15"]}
        after = self.ask("POST", "/api/say", {"id": self.start()["id"], "said": "Friday. Quarter past nine."})[1]
        self.assertEqual(after["turns"][0]["verdict"], "partial")
        self.assertEqual(after["turns"][0]["got"], ["day"])
        self.assertFalse(after["over"])
        self.assertFalse(after["family"])
        fake.state["notes"] = {"times": ["10:00"]}
        done = self.ask("POST", "/api/say", {"id": after["id"], "said": "Ten."})[1]
        self.assertEqual(done["outcome"], "said_back")

    def test_model_cannot_fill_in_an_unspoken_visit_time(self):
        fake.state["notes"] = {"days": ["Friday"], "times": ["10:00"]}
        after = self.ask("POST", "/api/say", {"id": self.start()["id"], "said": "Friday at 9:15."})[1]
        self.assertFalse(after["over"])
        self.assertEqual(after["turns"][0]["got"], ["day"])
        self.assertEqual(after["turns"][0]["heard"]["loose"], ["9:15"])

    def test_the_secure_connection_does_not_loop(self):
        # On a computer with pip-system-certs the SDK's own certificate check never ends. This port speaks no TLS, so a plain refusal is right.
        with self.assertRaises(Exception) as caught:
            model.client("good", f"https://127.0.0.1:{self.fake.server_port}").with_options(max_retries=0).models.list()
        error, found = caught.exception, []
        while error:
            found.append(type(error).__name__)
            error = error.__cause__ or error.__context__
        self.assertNotIn("RecursionError", found)

    def test_odd_notes_from_the_model_never_pass_her(self):
        for odd in ({"days": "Friday", "times": None}, {"days": ["Friday week"], "loose": ["10:00"]}, {"flag": "RIGHT"}, {"days": [["Friday"]]}):
            fake.state["notes"] = odd
            after = self.ask("POST", "/api/say", {"id": self.start()["id"], "said": "hello"})[1]
            self.assertFalse(after["over"], odd)

    def test_deepgram_trouble_is_said_plainly(self):
        call = self.start()
        fake.state["down"] = True
        code, body = self.ask("GET", call["sounds"][0])
        self.assertEqual((code, body["error"]), (502, "Deepgram: it didn't answer."))
        code, body = self.ask("POST", f"/api/hear/{call['id']}", b"x" * 900, "audio/webm")
        self.assertEqual(code, 400)
        self.assertIn("Pick or type", body["error"])

    def test_other_pages_and_odd_uploads_are_turned_away(self):
        call = self.start()
        self.assertEqual(self.ask("GET", "/api/status", host="evil.example:80")[0], 403)
        self.assertEqual(self.ask("GET", "/api/status", host="localhost.evil.example")[0], 403)
        self.assertEqual(self.ask("POST", f"/api/hear/{call['id']}", b"x" * 9, "text/plain")[0], 400)
        self.assertEqual(self.ask("POST", "/api/hear/nobody", b"x" * 9, "audio/webm")[0], 400)
        self.assertEqual(self.seen("/v1/listen"), [])

    def test_a_refusal_always_arrives(self):
        # Closing before the whole upload is read makes Windows drop the answer now and then.
        call = self.start("night")
        for _ in range(40):
            self.assertEqual(self.ask("POST", f"/api/hear/{call['id']}", b"x" * 200_000, "text/plain")[0], 400)
            self.assertEqual(self.ask("POST", "/api/nothing", b"x" * 200_000, "text/plain")[0], 404)

    def test_keys_are_tried_before_they_are_kept(self):
        self.assertEqual(keys.attempt("DEEPGRAM_API_KEY", "good"), "ok")
        self.assertEqual(keys.attempt("ANTHROPIC_API_KEY", "good"), "ok")
        self.assertEqual(keys.attempt("DEEPGRAM_API_KEY", "bad"), "refused")
        self.assertEqual(keys.attempt("ANTHROPIC_API_KEY", "bad"), "refused")
        self.assertEqual(keys.attempt("DEEPGRAM_API_KEY", "broke"), "no_credit")
        self.assertEqual(keys.attempt("ANTHROPIC_API_KEY", "broke"), "no_credit")

    def test_the_key_tool_never_shows_a_key(self):
        # Run the way a person runs it, with python -m.
        with mock.patch("sys.argv", ["keys"]), mock.patch("sys.stdin", TERMINAL), mock.patch("sys.stdout", TERMINAL), mock.patch("getpass.getpass", side_effect=["bad", " good "]), \
                mock.patch.object(keys, "SHORTEST", 3), mock.patch("builtins.print") as said:
            runpy.run_module("sayitback.keys", run_name="__main__")
        shown = " ".join(str(a) for c in said.call_args_list for a in c.args)
        self.assertNotIn("good", shown)
        self.assertEqual(keys.saved(), {"ANTHROPIC_API_KEY": "good"})

    def test_a_paste_that_did_not_work_is_noticed(self):
        with mock.patch("sys.argv", ["keys"]), mock.patch("sys.stdin", TERMINAL), mock.patch("sys.stdout", TERMINAL), mock.patch("getpass.getpass", side_effect=["\x16", ""]), \
                mock.patch("builtins.print") as said:
            keys.main()
        self.assertIn("didn't paste", " ".join(str(a) for c in said.call_args_list for a in c.args))
        self.assertEqual((keys.saved(), fake.state["seen"]), ({}, []))

    def on_a_sprite(self, *doors):
        fake.state["doors"] = list(doors)
        gateway._seen.update(at=-gateway.FRESH_FOR, doors={})
        p = mock.patch.object(gateway, "LIST", f"http://127.0.0.1:{self.fake.server_port}/v1/gateway/list"); p.start(); self.addCleanup(p.stop)

    def test_on_a_sprite_no_key_is_needed_or_sent(self):
        self.on_a_sprite(("deepgram", "conn_1"), ("anthropic", "conn_2"))
        with mock.patch.dict(os.environ, {"DEEPGRAM_API_KEY": "", "ANTHROPIC_API_KEY": ""}):
            self.assertEqual(self.ask("GET", "/api/status")[1], {"voice": True, "model": True, "sprite": True, "pinecone": False, "box": False, "workos": False})
            call = self.start()
            self.assertEqual(self.ask("GET", call["sounds"][0])[0], 200)
            after = self.ask("POST", f"/api/hear/{call['id']}", b"x" * 900, "audio/webm")[1]
        self.assertEqual((after["outcome"], after["turns"][0]["listener"]), ("said_back", "claude"))
        self.assertEqual({s["sent"] for s in fake.state["seen"]}, {"", "kept-by-fly"})

    def test_a_connector_that_is_off_or_doubled_is_not_used(self):
        self.on_a_sprite(("deepgram", "conn_1"), ("deepgram", "conn_9"))
        self.assertEqual(self.ask("GET", "/api/status")[1], {"voice": False, "model": False, "sprite": True, "pinecone": False, "box": False, "workos": False})
        after = self.ask("POST", "/api/say", {"id": self.start()["id"], "said": "friday at ten"})[1]
        self.assertEqual((after["outcome"], after["turns"][0]["listener"]), ("said_back", "rules"))
        self.assertEqual(self.seen("/"), [])

    def test_a_call_goes_on_after_the_sprite_starts_from_cold(self):
        with mock.patch.object(diary, "FOLDER", str(pathlib.Path(self.folder.name) / "calls")):
            call = self.start()
            first = self.ask("POST", "/api/say", {"id": call["id"], "said": "thursday at ten"})[1]
            server.calls.clear(), server.turns.clear()              # the program that held the call is gone
            second = self.ask("POST", "/api/say", {"id": call["id"], "said": "thursday"})[1]
            self.assertEqual(second["turns"][:1], first["turns"])
            self.assertEqual((second["outcome"], len(second["turns"])), ("needs_family", 2))    # it still knows this is the second miss
            for bad in ("../../keys", "x" * 16, ""):
                self.assertEqual(self.ask("POST", "/api/say", {"id": bad, "said": "hello"})[0], 400)

    def test_without_keys_nothing_leaves_this_computer(self):
        with mock.patch.dict(os.environ, {k: "" for k in KEYS}):
            call = self.start()
            after = self.ask("POST", "/api/say", {"id": call["id"], "said": "friday at ten"})[1]
            self.assertEqual(self.ask("GET", "/api/status")[1], {"voice": False, "model": False, "sprite": False, "pinecone": False, "box": False, "workos": False})
        self.assertEqual((call["sounds"], after["outcome"], fake.state["seen"]), ([], "said_back", []))



class Book(Bench):
    """What her family writes in the morning, and what she hears the next night."""
    def night(self, *said, after=""):
        call = self.ask("POST", "/api/start", {"kind": "night", "after": after})[1]
        for s in said:
            call = self.ask("POST", "/api/say", {"id": call["id"], "said": s})[1]
        return call

    def test_one_check_and_only_the_first_valid_decision_reaches_the_book(self):
        q = "Where is my pen?"
        with mock.patch.object(model, "ready", return_value=False), mock.patch.object(voice, "ready", return_value=False):
            first = self.night(q)
            post = lambda path, body: self.ask("POST", "/api/" + path, body)
            self.assertEqual(post("teach", dict(id=first["id"], turn=0, say="Your pen is in the desk."))[0], 200)
            second = self.night(q, "That's wrong.", q, after=first["id"])
            self.assertEqual((len(second["reviews"]), len(second["family"])), (1, 1))
            row = second["reviews"][0]
            body = dict(id=second["id"], turn=row["turn"], review=row["review"], say="Your pen is on the shelf.")
            self.assertEqual(post("close-check", body | {"as": "Priya"})[0], 403)
            self.assertEqual(post("preview", body)[0], 200)
            self.assertEqual(post("teach", body)[0], 200)
            self.assertEqual(post("teach", dict(id=second["id"], turn=2, say="Your pen is on the chair."))[0], 400)
            self.assertEqual(post("close-check", body)[0], 400)
            next_call = self.night(q, "That's wrong.", after=second["id"])
            self.assertEqual(next_call["turns"][0]["reply"], [body["say"]])
            self.assertEqual(post("close-check", dict(id=next_call["id"], turn=1,
                                                      review=next_call["reviews"][0]["review"]))[0], 200)
            self.assertEqual(self.night(q, after=next_call["id"])["reviews"], [])

    def test_an_answer_written_in_the_morning_is_said_the_next_night(self):
        fake.state["notes"] = {"topic": "other", "same_as": 0}
        first = self.night("who's that man in the photo?")
        self.assertTrue(first["turns"][0]["unknown"])
        self.assertIn("one thing I couldn't answer", first["morning"])
        code, taught = self.ask("POST", "/api/teach", {"id": first["id"], "turn": 0, "say": "The man in the photo is your brother Jack, at Whitby"})
        self.assertEqual((code, taught["care"], taught["turns"][0]["taught"]), (200, "", "The man in the photo is your brother Jack, at Whitby."))
        fake.state["notes"] = {"topic": "other", "same_as": 2}
        second = self.night("do I know that fella in the picture", after=first["id"])
        self.assertEqual(second["turns"][0]["reply"], ["The man in the photo is your brother Jack, at Whitby."])
        self.assertEqual(second["answers"][1]["asked"], ["who's that man in the photo?", "do I know that fella in the picture"])
        listed = json.loads(self.seen("/v1/messages")[-1]["body"])["messages"][0]["content"]
        self.assertIn("who's that man in the photo?", listed)
        self.assertNotIn("Jack", listed)                       # the listener gets the questions, never the answers
        self.assertEqual(self.night("who's that man in the photo?")["turns"][0]["unknown"], True)    # other people's nights are their own

    def test_the_plan_answers_before_anyone_s_own_words(self):
        fake.state["notes"] = {"topic": "day", "same_as": 1}
        self.assertEqual(self.night("is it today")["turns"][0]["reply"][0], "The hospital is on Friday, at ten o'clock in the morning.")

    def test_it_asks_ruth_to_think_twice_and_refuses_some_things(self):
        fake.state["notes"] = {"topic": "other"}
        call = self.night("who's that man in the photo?")
        teach = lambda say, **more: self.ask("POST", "/api/teach", {"id": call["id"], "turn": 0, "say": say} | more)
        code, asked = teach("He died years ago.")
        self.assertEqual((code, "taught" in asked["turns"][0]), (200, False))
        self.assertIn("news", asked["care"])
        self.assertIn("Name the thing", teach("Yes, he is.")[1]["care"])       # so that it stays true if it is given to the wrong question
        self.assertIn("taught", teach("He died years ago.", anyway=True)[1]["turns"][0])
        for bad in ("Read him your card number.", "Take two tablets first.", "", "x" * 300):
            self.assertEqual(teach(bad, anyway=True)[0], 400, bad)
        code, after = self.ask("POST", "/api/forget", {"id": call["id"], "asked": "who's that man in the photo?"})
        self.assertEqual((code, len(after["answers"]), "taught" in after["turns"][0]), (200, 1, False))

    def test_a_changed_week_counts_from_the_next_call(self):
        first = self.night("when is the hospital")
        text = first["week"].replace("Friday 10:00 am, St", "Monday 2:30 pm, St")
        self.assertEqual(self.ask("POST", "/api/week", {"id": first["id"], "week": text})[0], 200)
        fake.state["notes"] = {"topic": "day"}
        self.assertIn("The hospital is on Monday, at half past two in the afternoon.", self.night("when is it", after=first["id"])["say"])
        moved = self.ask("POST", "/api/start", {"kind": "change", "after": first["id"]})[1]
        self.assertIn("It was Friday. Now it is Monday, at half past two in the afternoon.", moved["say"])
        code, error = self.ask("POST", "/api/week", {"id": first["id"], "week": "Visit: soon"})
        self.assertEqual(code, 400)
        self.assertIn("Write it like this", error["error"])

    def test_a_night_and_its_answers_outlive_a_cold_start(self):
        with tempfile.TemporaryDirectory() as room, mock.patch.object(diary, "FOLDER", room):
            fake.state["notes"] = {"topic": "other"}
            call = self.night("who's that man in the photo?")
            self.ask("POST", "/api/teach", {"id": call["id"], "turn": 0, "say": "The man in the photo is your brother Jack."})
            server.calls.clear(), server.turns.clear()
            fake.state["notes"] = {"topic": "other", "same_as": 2}
            self.assertEqual(self.night("that man", after=call["id"])["say"], ["The man in the photo is your brother Jack."])

    def test_pinecone_shortens_the_list_and_is_not_needed(self):
        base = f"http://127.0.0.1:{self.fake.server_port}/v1/gateway/list"
        with mock.patch.object(gateway, "LIST", base):
            fake.state["doors"] = [("deepgram", "a"), ("anthropic", "b"), ("pinecone", "c")]
            gateway._seen["at"] = -gateway.FRESH_FOR
            fake.state["notes"] = {"topic": "someone", "same_as": 1}
            heard = self.night("his side of the bed is cold, where's Arthur")["turns"][0]
            self.assertEqual(heard["close"][0]["asked"], "Where's Arthur?")
            self.assertEqual(heard["by"]["about"], "Arthur")
            self.assertFalse(any(s["sent"] for s in self.seen("/embed")))
            fake.state["no_pinecone"] = True
            call = self.night("where's Arthur")
            self.assertEqual(call["turns"][0]["by"]["about"], "Arthur")
            self.assertIn("Pinecone", call["trouble"])
        gateway._seen["at"] = -gateway.FRESH_FOR


    def test_losing_the_right_while_writing_saves_nothing(self):
        fake.state["notes"] = {"topic": "other"}
        call = self.night("who's that man in the photo?")
        save = lambda who: self.ask("POST", "/api/teach", {"id": call["id"], "turn": 0, "say": "The man in the photo is your brother Jack.", "as": who})
        allow = lambda who, name, right: self.ask("POST", "/api/allow", {"id": call["id"], "as": who, "name": name, "right": right})[0]
        self.assertEqual(save("Priya")[0], 403)
        self.assertEqual(save("Nobody")[0], 403)
        self.assertEqual(allow("Tom", "Priya", "helper"), 403)          # Tom may write, but not choose who else may
        self.assertEqual(allow("Ruth", "Tom", "reader"), 200)
        code, error = save("Tom")                                       # his page was still open
        self.assertEqual((code, "Nothing was saved" in error["error"]), (403, True))
        self.assertEqual(self.ask("POST", "/api/week", {"id": call["id"], "week": call["week"], "as": "Tom"})[0], 403)
        self.assertEqual(allow("Ruth", "Tom", "helper"), 200)
        self.assertEqual(save("Tom")[1]["answers"][1]["by"], "Tom")
        self.assertEqual(allow("Ruth", "Ruth", "reader"), 400)          # nobody can lock everyone out


class Box(Bench):
    """The family's folder in Box, against a stand-in that keeps versions as Box does."""
    def setUp(self):
        super().setUp()
        for target, name, value in ((gateway, "LIST", f"http://127.0.0.1:{self.fake.server_port}/v1/gateway/list"), (shelf, "FOLDER", "77"), (shelf, "_good", {})):
            p = mock.patch.object(target, name, value); p.start(); self.addCleanup(p.stop)
        fake.state["doors"] = [("box", "a")]
        gateway._seen["at"] = -gateway.FRESH_FOR

    def tearDown(self):
        super().tearDown()
        gateway._seen["at"] = -gateway.FRESH_FOR

    def text(self, name):
        return fake.state["box"][name]["text"]

    def edit(self, name, old, new):
        file = fake.state["box"][name]
        self.assertIn(old, file["text"])
        fake.state["box"][name] = file | {"etag": str(int(file["etag"]) + 1), "text": file["text"].replace(old, new)}

    def test_what_tom_types_in_box_is_what_joan_hears(self):
        self.start("night")
        self.assertIn("Visit: Friday 10:00 am", self.text(shelf.WEEK))
        self.edit(shelf.WEEK, "Friday 10:00 am, St", "Friday 11:30 am, St")
        call = self.start("night")
        said = self.ask("POST", "/api/say", {"id": call["id"], "said": "when is the hospital"})[1]["say"]
        self.assertIn("The hospital is on Friday, at half past eleven in the morning.", said)

    def test_a_line_it_cannot_read_never_reaches_joan(self):
        self.start("night")
        self.edit(shelf.WEEK, "Friday 10:00 am, St", "Friday tenish, St")
        call = self.start("night")
        self.assertIn("still using the last good version", call["trouble"])
        self.assertIn("Visit: Friday 10:00 am", call["week"])
        code, error = self.ask("POST", "/api/week", {"id": call["id"], "week": call["week"].replace("Tom", "Ruth")})
        self.assertEqual(code, 400)                                     # it would have written over what Tom was typing
        self.assertIn("tenish", self.text(shelf.WEEK))

    def test_two_people_at_once_never_lose_a_change(self):
        call = self.start("night")
        self.edit(shelf.WEEK, "Mrs Ali", "Tom")
        code, error = self.ask("POST", "/api/week", {"id": call["id"], "week": call["week"].replace("11:00", "11:30")})
        self.assertEqual((code, "Someone changed this in Box" in error["error"]), (400, True))
        self.assertIn("Cat: Tom", self.text(shelf.WEEK))
        again = self.start("night")
        self.assertEqual(self.ask("POST", "/api/week", {"id": again["id"], "week": again["week"].replace("11:00", "11:30")})[0], 200)
        self.assertIn("Cat: Tom", self.text(shelf.WEEK))
        self.assertIn("11:30", self.text(shelf.WEEK))

    def test_an_answer_goes_into_the_file_and_comes_back(self):
        call = self.start("night")
        self.ask("POST", "/api/say", {"id": call["id"], "said": "who's that man in the photo?"})
        self.ask("POST", "/api/teach", {"id": call["id"], "turn": 0, "say": "The man in the photo is your brother Jack."})
        self.assertIn("She asks: who's that man in the photo?\nIt says: The man in the photo is your brother Jack.\nFrom: Ruth", self.text(shelf.ANSWERS))
        self.edit(shelf.ANSWERS, "your brother Jack", "your big brother Jack")
        self.assertEqual(self.start("night")["answers"][1]["say"], "The man in the photo is your big brother Jack.")
        self.edit(shelf.ANSWERS, "The man in the photo is your big brother Jack.", "Give him your card number.")
        call = self.start("night")
        self.assertEqual(call["answers"][1]["say"], "The man in the photo is your big brother Jack.")
        self.assertIn("never talks to her about money", call["trouble"])

    def test_box_going_quiet_or_sending_it_elsewhere_changes_nothing(self):
        self.start("night")
        fake.state["down"] = True
        call = self.start("night")
        self.assertIn("Visit: Friday 10:00 am", call["week"])
        self.assertIn("Box didn't answer", call["trouble"])
        fake.state["down"] = False
        fake.state["elsewhere"] = "http://127.0.0.1:1/boxcloud.com"
        self.edit(shelf.WEEK, "Friday 10:00", "Monday 10:00")
        self.assertIn("Visit: Friday 10:00 am", self.start("night")["week"])


class Family(Bench):
    """Signing in with WorkOS, against a stand-in."""
    def setUp(self):
        super().setUp()
        for name, value in (("BASE", f"http://127.0.0.1:{self.fake.server_port}"), ("CLIENT", "client_1"), ("ORG", "org_1"), ("HOME", "phone.example")):
            p = mock.patch.object(people, name, value); p.start(); self.addCleanup(p.stop)
        p = mock.patch.dict(os.environ, {"WORKOS_API_KEY": "sk_test_standin"}); p.start(); self.addCleanup(p.stop)

    def test_its_key_is_typed_hidden_and_tried_before_it_is_kept(self):
        self.assertEqual([keys.attempt("WORKOS_API_KEY", k) for k in ("good", "bad")], ["ok", "refused"])
        with mock.patch("sys.argv", ["keys", "WORKOS_API_KEY"]), mock.patch("sys.stdin", TERMINAL), mock.patch("sys.stdout", TERMINAL), \
                mock.patch("getpass.getpass", side_effect=["good"]), mock.patch.object(keys, "SHORTEST", 3), mock.patch("builtins.print") as said:
            keys.main()
        self.assertEqual(keys.saved(), {"WORKOS_API_KEY": "good"})
        self.assertNotIn("good", " ".join(str(a) for c in said.call_args_list for a in c.args))
        with mock.patch("sys.argv", ["keys", "sk_a_key_by_mistake"]), mock.patch("sys.stdin", TERMINAL), mock.patch("sys.stdout", TERMINAL), \
                self.assertRaises(SystemExit) as stopped:
            keys.main()
        self.assertNotIn("mistake", str(stopped.exception))

    def go(self, path, cookie="", method="GET", body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.site.server_port, timeout=20)
        c.request(method, path, body and json.dumps(body), {"Cookie": cookie, "Content-Type": "application/json"})
        r = c.getresponse(); data = r.read(); c.close()
        return r.status, r.getheader("Location") or "", [v.split(";")[0] for k, v in r.getheaders() if k == "Set-Cookie"], data

    def test_who_you_are_and_what_you_may_do_come_from_workos_at_every_save(self):
        code, where, (state,), _ = self.go("/auth/start")
        self.assertTrue(where.startswith(people.BASE + "/user_management/authorize?"))
        self.assertIn("redirect_uri=https%3A%2F%2Fphone.example%2Fauth%2Fcallback", where)
        back = "/auth/callback?code=abc&state=" + state.split("=", 1)[1]
        self.assertEqual(self.go(back)[0], 403)                         # another browser can't finish it
        _, _, (state,), _ = self.go("/auth/start")
        code, where, cookies, _ = self.go("/auth/callback?code=abc&state=" + state.split("=", 1)[1], state)
        self.assertEqual((code, where), (303, "/"))
        fake.state["notes"] = {"topic": "other"}
        call = self.start("night")
        self.ask("POST", "/api/say", {"id": call["id"], "said": "who's that man in the photo?"})
        save = lambda cookie: self.go("/api/teach", cookie, "POST", {"id": call["id"], "turn": 0, "say": "The man is Jack.", "as": "Ruth", "pass": "x"})
        self.assertEqual(save("")[0], 403)                              # saying you are Ruth isn't enough
        code, _, _, data = save(cookies[0])
        self.assertEqual((code, json.loads(data)["answers"][1]["by"]), (200, "Tom"))
        fake.state["role"] = "member"                                   # changed in WorkOS while his page is open
        self.assertEqual(save(cookies[0])[0], 403)
        fake.state.update(role="helper", signed_in=False)
        self.assertEqual(save(cookies[0])[0], 403)
        fake.state["signed_in"] = True
        self.go("/auth/out", cookies[0])
        self.assertEqual(save(cookies[0])[0], 403)


if __name__ == "__main__":
    unittest.main()

"""Says each reply aloud with a made-up voice, lets Deepgram and Claude listen, and checks where the call goes.

    python tests/score_spoken.py last say       makes the recordings (kept in .cache/spoken)
    python tests/score_spoken.py last listen    listens to them, writes spoken_last.json
    python tests/score_spoken.py last listen 12   the same down a phone line, 12 dB louder than its noise

These are clear computer voices, not older people. It shows whether days and times survive, no more than that.
"""
import array
import io
import json
import pathlib
import random
import sys
import time
import wave
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from sayitback import keys, model, voice      # noqa: E402
from sayitback.call import Call                # noqa: E402
from sayitback.family import new_plan          # noqa: E402

SOUNDS = HERE.parent / ".cache" / "spoken"
VOICES = ["flux-claire-en", "flux-gemma-en", "flux-harriet-en", "flux-nasreen-en", "flux-steph-en", "flux-maeve-en"]


def say(case: dict) -> str:
    file = SOUNDS / f"{case['id']}.wav"
    if file.is_file():
        return ""
    query = [("model", VOICES[case["id"] % len(VOICES)]), ("encoding", "linear16"), ("container", "wav"),
             ("sample_rate", "16000"), ("mip_opt_out", "true")]
    for wait in (0, 4, 9):
        time.sleep(wait)
        try:
            sound = voice._post("/v2/speak", query, json.dumps({"text": case["said"]}).encode(), "application/json",
                                keys.get("DEEPGRAM_API_KEY"))
            SOUNDS.mkdir(parents=True, exist_ok=True)
            file.write_bytes(sound)
            return ""
        except Exception as error:  # noqa: BLE001
            trouble = f"{case['id']} {type(error).__name__}: {error}"
    return trouble


def samples(sound: bytes) -> array.array:
    at = sound.index(b"data") + 8                # a streamed WAV doesn't know its own length
    body = sound[at:]
    return array.array("h", body[:len(body) // 2 * 2])


def phone_line(sound: bytes, louder_by: float, seed: int) -> bytes:
    """Half the sample rate, as on a phone, with steady noise underneath."""
    wide = samples(sound)
    narrow = [(wide[i] + wide[i + 1]) / 2 for i in range(0, len(wide) - 1, 2)]
    talking = [x * x for x in narrow if abs(x) > 300] or [1.0]
    noise = (sum(talking) / len(talking)) ** 0.5 / 10 ** (louder_by / 20)
    dice = random.Random(seed)
    out = array.array("h", (max(-32768, min(32767, int(x + dice.gauss(0, noise)))) for x in narrow))
    file = io.BytesIO()
    with wave.open(file, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(8000), w.writeframes(out.tobytes())
    return file.getvalue()


def listen(case: dict) -> dict:
    call = Call(new_plan(), "change")
    sound = (SOUNDS / f"{case['id']}.wav").read_bytes()
    if NOISE is not None:
        sound = phone_line(sound, NOISE, case["id"])
    out = {"id": case["id"], "said": case["said"], "want": case["label"]}
    try:
        began = time.perf_counter()
        text, unsure = voice.hear(sound, "audio/wav", call.names)
        heard = time.perf_counter()
        if not text:
            return out | {"text": "", "got": "silence"}
        turn = call.hear(text, model.listen(text, call.now, call.asked, call.calendar), unsure)
        return out | {"text": text, "unsure": unsure, "got": turn["verdict"], "wrong_about": turn["wrong_about"],
                      "hearing": round(heard - began, 2), "thinking": round(time.perf_counter() - heard, 2)}
    except Exception as error:  # noqa: BLE001 - counted, not hidden
        return out | {"got": "failed", "why": f"{type(error).__name__}: {error}"}


if __name__ == "__main__":
    name, step = sys.argv[1:3]
    NOISE = float(sys.argv[3]) if sys.argv[3:] and sys.argv[3][0].isdigit() else None
    cases = json.loads((HERE / f"replies_{name}.json").read_text("utf8"))
    if step == "say":
        with ThreadPoolExecutor(6) as pool:
            trouble = [t for t in pool.map(say, cases) if t]
        sys.exit(f"{len(cases) - len(trouble)} of {len(cases)} recorded. " + " | ".join(trouble[:4]))
    with ThreadPoolExecutor(8) as pool:
        done = list(pool.map(listen, cases))
    (HERE / f"spoken_{name}{'' if NOISE is None else '_line'}.json").write_text(json.dumps(done, ensure_ascii=False, indent=1), "utf8")
    same = sum(d["got"] == d["want"] for d in done)
    passed = [d["id"] for d in done if d["got"] == "right" != d["want"]]
    print(f"{name}: same label {same}/{len(done)}. Passed when she had it wrong: {passed}.",
          " ".join(f"{a}->{b}:{n}" for (a, b), n in sorted(Counter((d["want"], d["got"]) for d in done).items()) if a != b))
    for what in ("hearing", "thinking"):
        took = sorted(d[what] for d in done if what in d)
        if took:
            print(f"  {what}: middle {took[len(took) // 2]:.1f}s, slowest {took[-1]:.1f}s")
    if "--show" in sys.argv:
        for d in done:
            if d["got"] != d["want"]:
                print(json.dumps(d, ensure_ascii=False))

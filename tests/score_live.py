"""Asks the real Claude model to listen to a set of replies, and keeps its notes. Costs a cent or two.

    python tests/score_live.py final          reads replies_final.json, writes live_final.json
    python tests/score_model.py tests/replies_final.json tests/live_final.json
"""
import json
import pathlib
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from sayitback import keys, model            # noqa: E402
from sayitback.family import CALL_AT         # noqa: E402


def one(case: dict) -> tuple[dict, float]:
    began = time.perf_counter()
    try:
        notes = model.ask(case["said"], CALL_AT, "", keys.get("ANTHROPIC_API_KEY"))
    except Exception as error:  # noqa: BLE001 - a failed answer is counted, not hidden
        notes = {"failed": f"{type(error).__name__}: {error}"}
    return {"id": case["id"], **notes}, time.perf_counter() - began


if __name__ == "__main__":
    name = sys.argv[1]
    cases = json.loads((HERE / f"replies_{name}.json").read_text("utf8"))
    with ThreadPoolExecutor(5) as pool:
        done = list(pool.map(one, cases))
    took = sorted(t for _, t in done)
    (HERE / f"live_{name}.json").write_text(json.dumps([n for n, _ in done], ensure_ascii=False, indent=1), "utf8")
    failed = [n for n, _ in done if "failed" in n]
    print(f"{len(done)} asked, {len(failed)} failed. Middle time {took[len(took) // 2]:.1f}s, slowest {took[-1]:.1f}s.")
    for n in failed[:3]:
        print(" ", n)

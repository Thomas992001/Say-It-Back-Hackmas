"""Finds the question her family has already answered, whatever words she uses tonight.

Pinecone suggests the nearest few. It never decides: Claude checks that one of them really is
what she is asking, and only her family's own words are then said.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import urllib.request

from . import gateway

INDEX = os.environ.get("SAYITBACK_PINECONE_INDEX", "")     # without one, it compares on this Sprite and stores nothing in Pinecone
SPACE = "joan"
MODEL = "multilingual-e5-large"
SHORTLIST = 5
WAIT = 3              # seconds. Joan is waiting, and Claude can manage without this.
_VERSION = {"X-Pinecone-Api-Version": "2025-10"}
_vectors: dict[str, list[float]] = {}
_sent: set[str] = set()


def ready() -> bool:
    return gateway.on() and bool(gateway.door("pinecone"))


def _post(path: str, data, kind: str = "application/json") -> dict:
    raw = data if isinstance(data, bytes) else json.dumps(data).encode()
    request = urllib.request.Request(gateway.door("pinecone") + path, raw, {"Content-Type": kind, "Accept": "application/json"} | _VERSION)
    with urllib.request.urlopen(request, timeout=WAIT) as answer:
        return json.loads(answer.read() or b"{}")


def _embed(kind: str, texts: list[str]) -> list[list[float]]:
    rows = _post("/embed", {"model": MODEL, "parameters": {"input_type": kind, "truncate": "END"}, "inputs": [{"text": t} for t in texts]})["data"]
    out = []
    for row in rows:
        size = math.hypot(*row["values"])
        out.append([x / size for x in row["values"]])
    if len(out) != len(texts):
        raise ValueError("Pinecone left some out")
    return out


def _name(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:32]


def near(said: str, questions: list[str]) -> list[tuple[str, float]]:
    """The nearest questions, best first. Raises if Pinecone doesn't answer properly."""
    questions = list(dict.fromkeys(questions))
    if not questions:
        return []
    if INDEX:
        if not re.fullmatch(r"[a-z0-9-]{1,45}", INDEX):
            raise ValueError("not an index name")
        path = f"/indexes/{INDEX}/records/namespaces/{SPACE}"
        fresh = [q for q in questions if q not in _sent]
        if fresh:
            _post(path + "/upsert", "".join(json.dumps({"_id": _name(q), "chunk_text": q}) + "\n" for q in fresh).encode(), "application/x-ndjson")
            _sent.update(fresh)
        hits = _post(path + "/search", {"query": {"inputs": {"text": said}, "top_k": SHORTLIST * 2}, "fields": ["chunk_text"]})["result"]["hits"]
        known = {_name(q): q for q in questions}            # anything taken out of the book is ignored, even if Pinecone still has it
        return [(known[h["_id"]], round(float(h["_score"]), 3)) for h in hits if h["_id"] in known][:SHORTLIST]
    fresh = [q for q in questions if q not in _vectors]
    if fresh:
        _vectors.update(zip(fresh, _embed("passage", fresh)))
    mine = _embed("query", [said])[0]
    scored = [(q, round(math.fsum(a * b for a, b in zip(mine, _vectors[q])), 3)) for q in questions]
    return sorted(scored, key=lambda x: -x[1])[:SHORTLIST]

"""Application-level model allowance in tenths of a microdollar.

One durable file outside the served and deployed directories. Record only
aggregate charges and outstanding reservations. Unknown costs remain held.
"""
import os
import secrets
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path

# One unit is $0.0000001. Use integers throughout, including the maximum
# charge for one role (a turn can require two independent reads).
MODEL = "claude-opus-5-6"
INPUT_RATE, OUTPUT_RATE = 40, 200  # $4 and $20 per million tokens
MAX_REQUEST_BYTES = 9600
MAX_INPUT = MAX_REQUEST_BYTES + 4560  # conservative headroom for provider formatting
MAX_OUTPUT = 768
RESERVE = MAX_INPUT * INPUT_RATE + MAX_OUTPUT * OUTPUT_RATE
MAX_CAP = 20_000_000  # $2 ceiling, never a default grant
OPUS_LEDGER = 1  # Original Haiku ledgers have user_version=0.


def valid_cap(value):
    return type(value) is int and 0 < value <= MAX_CAP


def valid_time(value):
    return type(value) in (int, float) and 0 <= value < 2**63


class Limit(Exception):
    pass


class Closed(Exception):
    pass


class Allowance:
    def __init__(self, path, clock=time.time):
        self.path, self.clock = Path(path).resolve(), clock

    def init(self, cap, deadline, initial=None, unlock=0):
        if (not valid_cap(cap) or not valid_time(deadline) or deadline <= self.clock()
                or not valid_time(unlock)):
            raise ValueError("Invalid allowance")
        first = cap if initial is None else initial
        if not valid_cap(first) or first > cap:
            raise ValueError("Invalid first period")
        fd = os.open(self.path, os.O_WRONLY | os.O_EXCL | os.O_CREAT, 0o600)
        os.close(fd)
        with self._write() as c:
            c.execute("CREATE TABLE account (id INTEGER PRIMARY KEY CHECK(id=1), cap INTEGER,"
                      " until INTEGER, first_cap INTEGER, unlock INTEGER, spent INTEGER, reads INTEGER)")
            c.execute("INSERT INTO account VALUES (1,?,?,?,?,0,0)", (cap, deadline, first, unlock))
            c.execute("CREATE TABLE hold (id TEXT PRIMARY KEY, value INTEGER)")
            c.execute(f"PRAGMA user_version={OPUS_LEDGER}")

    @contextmanager
    def _write(self):
        # Refuse to create a fresh balance if storage disappears.
        with closing(sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True, timeout=3)) as c, c:
            c.execute("BEGIN IMMEDIATE")
            yield c

    def reserve(self, role, units):
        if role not in ("primary", "check") or type(units) is not int or units != RESERVE:
            raise Limit()
        with self._write() as c:
            # An old authorization never enables a different model.
            if c.execute("PRAGMA user_version").fetchone()[0] != OPUS_LEDGER:
                raise Closed()
            cap, end, first, unlock, spent = c.execute(
                "SELECT cap,until,first_cap,unlock,spent FROM account WHERE id=1").fetchone()
            now = self.clock()
            if (not valid_cap(cap) or not valid_cap(first) or first > cap
                    or not valid_time(unlock) or not valid_time(end) or not valid_time(now)
                    or now >= end or type(spent) is not int or spent < 0):
                raise Closed()
            count, held = c.execute("SELECT count(*),coalesce(sum(value),0) FROM hold").fetchone()
            if held != count * RESERVE:
                raise Closed()
            if units + spent + held > (first if now < unlock else cap):
                raise Limit()
            ident = secrets.token_hex(16)
            c.execute("INSERT INTO hold VALUES(?,?)", (ident, units))
            return ident

    def settle(self, ident, units):
        with self._write() as c:
            if c.execute("PRAGMA user_version").fetchone()[0] != OPUS_LEDGER:
                raise Closed()
            row = c.execute("SELECT value FROM hold WHERE id=?", (ident,)).fetchone()
            if not row or row[0] != RESERVE or type(units) is not int or not 0 < units <= row[0]:
                raise Limit()
            changed = c.execute("UPDATE account SET spent=spent+?,reads=reads+1 WHERE id=1", (units,))
            if changed.rowcount != 1:
                raise Closed()
            c.execute("DELETE FROM hold WHERE id=?", (ident,))
        return True

    def totals(self):
        with self._write() as c:
            cap, end, spent, reads = c.execute(
                "SELECT cap,until,spent,reads FROM account WHERE id=1").fetchone()
            held = c.execute("SELECT coalesce(sum(value),0) FROM hold").fetchone()[0]
            return dict(limit=cap, end=end, spent=spent, reads=reads, held=held)

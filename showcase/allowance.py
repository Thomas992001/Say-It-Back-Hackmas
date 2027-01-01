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


class Limit(Exception):
    pass


class Closed(Exception):
    pass


class Allowance:
    def __init__(self, path, clock=time.time):
        self.path, self.clock = Path(path).resolve(), clock

    def init(self, cap, deadline, initial=None, unlock=0):
        if not 0 < cap <= 660000 or deadline <= self.clock():
            raise ValueError("Invalid allowance")
        first = cap if initial is None else initial
        if not 0 < first <= cap:
            raise ValueError("Invalid first period")
        fd = os.open(self.path, os.O_WRONLY | os.O_EXCL | os.O_CREAT, 0o600)
        os.close(fd)
        with self._write() as c:
            c.execute("CREATE TABLE account (id INTEGER PRIMARY KEY CHECK(id=1), cap INTEGER,"
                      " until INTEGER, first_cap INTEGER, unlock INTEGER, spent INTEGER, reads INTEGER)")
            c.execute("INSERT INTO account VALUES (1,?,?,?,?,0,0)", (cap, deadline, first, unlock))
            c.execute("CREATE TABLE hold (id TEXT PRIMARY KEY, value INTEGER)")

    @contextmanager
    def _write(self):
        # Refuse to create a fresh balance if storage disappears.
        with closing(sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True, timeout=3)) as c, c:
            c.execute("BEGIN IMMEDIATE")
            yield c

    def reserve(self, role, units):
        if role not in ("primary", "check") or units != 18000:
            raise Limit()
        with self._write() as c:
            now = self.clock()
            cap, end, first, unlock, spent = c.execute(
                "SELECT cap,until,first_cap,unlock,spent FROM account WHERE id=1").fetchone()
            if now >= end:
                raise Closed()
            held = c.execute("SELECT coalesce(sum(value),0) FROM hold").fetchone()[0]
            if units + spent + held > (first if now < unlock else cap):
                raise Limit()
            ident = secrets.token_hex(16)
            c.execute("INSERT INTO hold VALUES(?,?)", (ident, units))
            return ident

    def settle(self, ident, units):
        with self._write() as c:
            row = c.execute("SELECT value FROM hold WHERE id=?", (ident,)).fetchone()
            if not row or type(units) is not int or not 0 < units <= row[0]:
                raise Limit()
            c.execute("UPDATE account SET spent=spent+?,reads=reads+1 WHERE id=1", (units,))
            c.execute("DELETE FROM hold WHERE id=?", (ident,))

    def totals(self):
        with self._write() as c:
            cap, end, spent, reads = c.execute(
                "SELECT cap,until,spent,reads FROM account WHERE id=1").fetchone()
            held = c.execute("SELECT coalesce(sum(value),0) FROM hold").fetchone()[0]
            return dict(limit=cap, end=end, spent=spent, reads=reads, held=held)

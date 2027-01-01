import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

from .workflow import DEFAULT, validate


class Conflict(Exception):
    pass


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def title(value):
    if (
        not isinstance(value, str)
        or not 1 <= len(value.strip()) <= 48
        or not value.isprintable()
    ):
        raise ValueError("Use a demo label of 1–48 printable characters.")
    return value.strip()


class Store:
    def __init__(self, path):
        self.path = path
        with self.db() as db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS cases (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, revision INTEGER NOT NULL,
                updated TEXT NOT NULL, payload TEXT NOT NULL, schema INTEGER NOT NULL)"""
            )
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM cases LIMIT 1").fetchone():
                self._insert(db, "DORV-014", DEFAULT)

    @contextmanager
    def db(self):
        conn = sqlite3.connect(self.path, timeout=4)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    @staticmethod
    def _read(db, key):
        row = db.execute("SELECT * FROM cases WHERE id=?", (key,)).fetchone()
        if not row:
            raise LookupError("Case unavailable.")
        result = dict(row)
        if result["schema"] != 1:
            raise ValueError("Unsupported case version.")
        result["state"] = validate(json.loads(result.pop("payload")))
        return result

    def get(self, key):
        with self.db() as db:
            return self._read(db, key)

    def list(self):
        with self.db() as db:
            return [
                dict(row)
                for row in db.execute(
                    "SELECT id,name,revision,updated FROM cases ORDER BY updated DESC, rowid DESC"
                )
            ]

    def _insert(self, db, name, state):
        key = uuid.uuid4().hex
        db.execute(
            "INSERT INTO cases VALUES(?,?,1,?,?,1)",
            (key, title(name), now(), json.dumps(validate(state))),
        )
        return self._read(db, key)

    def create(self, name, state=DEFAULT):
        with self.db() as db:
            return self._insert(db, name, state)

    def save(self, key, name, state, revision):
        if type(revision) is not int or not 1 <= revision <= 2147483647:
            raise ValueError("Expected a revision number.")
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            old = self._read(db, key)
            if old["revision"] != revision:
                raise Conflict(
                    "A newer revision exists. Save a copy or reload the saved case."
                )
            validate(state)
            if state["edit"] != old["state"]["edit"]:
                state["verified"] = False
            db.execute(
                """UPDATE cases SET name=?,payload=?,revision=revision+1,updated=?
                          WHERE id=? AND revision=?""",
                (title(name), json.dumps(state), now(), key, revision),
            )
            return self._read(db, key)

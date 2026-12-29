"""Audit log in SQLite: every run, all steps of the agents, and the decision of the person."""
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone


class RunStore:
    def __init__(self, path):
        self.path = str(path)
        with self._open() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY, use_case TEXT, item_id TEXT, model TEXT, status TEXT,
                started_at TEXT, events TEXT DEFAULT '[]', human_decision TEXT, comment TEXT,
                decided_at TEXT)""")
            # Runs that were active when the server stopped can never finish
            db.execute("UPDATE runs SET status = 'failed' WHERE status = 'running'")

    def _open(self):
        db = sqlite3.connect(self.path, isolation_level=None)
        db.row_factory = sqlite3.Row
        return closing(db)

    def start(self, use_case, item_id, model):
        with self._open() as db:
            return db.execute(
                "INSERT INTO runs (use_case, item_id, model, status, started_at) "
                "VALUES (?, ?, ?, 'running', ?)", (use_case, item_id, model, _now())).lastrowid

    def finish(self, run_id, status, events):
        with self._open() as db:
            db.execute("UPDATE runs SET status = ?, events = ? WHERE id = ?",
                       (status, json.dumps(events), run_id))

    def decide(self, run_id, decision, comment):
        """True if the decision was saved. A decision is final."""
        with self._open() as db:
            return db.execute(
                "UPDATE runs SET status = 'decided', human_decision = ?, comment = ?, decided_at = ? "
                "WHERE id = ? AND status = 'waiting'",
                (decision, comment, _now(), run_id)).rowcount == 1

    def get(self, run_id):
        with self._open() as db:
            row = db.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        return {**row, "events": json.loads(row["events"])} if row else None

    def latest(self, limit=50):
        with self._open() as db:
            rows = db.execute("SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        runs = []
        for row in rows:
            events = json.loads(row["events"])
            done = bool(events) and events[-1]["agent"] == "result"
            runs.append({**{k: row[k] for k in row.keys() if k != "events"},
                         "recommendation": events[-1]["answer"]["decision"] if done else None})
        return runs


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

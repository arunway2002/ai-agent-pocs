"""Audit log in PostgreSQL: every run, all steps of the agents, and the decision of the person."""
from psycopg.types.json import Jsonb

from database.connection import connect, read

RUN = """id, use_case, item_id, model, status, started_at, finished_at, recommendation,
         human_decision, comment, decided_at"""


def start(use_case, item_id, model):
    with connect() as db:
        # Only one run is active at a time, so an older one was interrupted
        db.execute("UPDATE agents.runs SET status = 'failed' WHERE status = 'running'")
        return db.execute(
            "INSERT INTO agents.runs (use_case, item_id, model, status) "
            "VALUES (%s, %s, %s, 'running') RETURNING id", (use_case, item_id, model)).fetchone()["id"]


def add_step(run_id, step, event):
    data = {key: value for key, value in event.items() if key not in ("agent", "text")}
    with connect() as db:
        db.execute("INSERT INTO agents.run_steps (run_id, step, agent, text, data) "
                   "VALUES (%s, %s, %s, %s, %s)",
                   (run_id, step, event["agent"], event["text"], Jsonb(data)))


def finish(run_id, status, recommendation=None):
    with connect() as db:
        db.execute("UPDATE agents.runs SET status = %s, recommendation = %s, finished_at = now() "
                   "WHERE id = %s", (status, recommendation, run_id))


def decide(run_id, decision, comment):
    """True if the decision was saved. A decision is final."""
    with connect() as db:
        return db.execute(
            "UPDATE agents.runs SET status = 'decided', human_decision = %s, comment = %s, "
            "decided_at = now() WHERE id = %s AND status = 'waiting'",
            (decision, comment, run_id)).rowcount == 1


def get(run_id):
    runs = read(f"SELECT {RUN} FROM agents.runs WHERE id = %s", [run_id])
    if not runs:
        return None
    steps = read("SELECT agent, text, data FROM agents.run_steps WHERE run_id = %s ORDER BY step", [run_id])
    return {**runs[0], "events": [{"agent": s["agent"], "text": s["text"], **s["data"]} for s in steps]}


def latest(limit=50):
    return read(f"SELECT {RUN} FROM agents.runs ORDER BY id DESC LIMIT %s", [limit])

import json

import pytest
from fastapi.testclient import TestClient

from backend.main import app

GOOD = [{"bought": "Lunch", "purpose": "work"},
        {"reasoning": ["No rule is broken"], "decision": "approve", "sources": ["EX-7"],
         "message": "Your claim is approved."}]


@pytest.fixture
def client(model):
    with TestClient(app) as test_client:
        yield test_client


def start(client, item="C-101"):
    reply = client.post("/api/runs", json={"use_case": "expense-audit", "item_id": item})
    return reply, [json.loads(line) for line in reply.text.splitlines()]


def test_run_decision_and_history(client, model):
    model.answers = list(GOOD)
    reply, events = start(client)
    assert reply.status_code == 200
    assert events[-1]["agent"] == "result"
    path = f"/api/runs/{events[0]['run_id']}"
    assert client.get(path).json()["status"] == "waiting"
    assert client.post(f"{path}/decision", json={"decision": "accepted", "comment": "Fine"}).json()[
        "human_decision"] == "accepted"
    assert client.post(f"{path}/decision", json={"decision": "declined"}).status_code == 409
    assert client.get("/api/runs").json()[0]["recommendation"] == "approve"


def test_failed_run_is_saved_and_the_next_run_can_start(client, model):
    _, events = start(client)  # The fake model has no answers
    assert events[-1]["agent"] == "error"
    assert client.get("/api/runs").json()[0]["status"] == "failed"
    model.answers = list(GOOD)
    assert start(client)[1][-1]["agent"] == "result"


def test_unknown_ids(client):
    assert client.post("/api/runs", json={"use_case": "x", "item_id": "1"}).status_code == 404
    assert start(client, "C-999")[0].status_code == 404
    assert client.get("/api/runs/99").status_code == 404


def test_other_host_names_are_refused(client):
    assert client.get("/api/runs", headers={"host": "example.com"}).status_code == 400


def test_use_cases_health_and_question(client):
    assert len(client.get("/api/use-cases").json()) == 3
    assert client.get("/api/health").json()["ready"]
    reply = client.post("/api/ask", json={"use_case": "expense-audit",
                                          "question": "Can I claim toys and gifts?"}).json()
    assert reply["answer"] and "EX-7" in [s["id"] for s in reply["sections"]]


def test_database_problem_is_explained(client, monkeypatch):
    monkeypatch.setenv("POSTGRES_PORT", "1")
    reply = client.get("/api/use-cases")
    assert reply.status_code == 503
    assert "docker compose up" in reply.json()["detail"]
    assert not client.get("/api/health").json()["ready"]

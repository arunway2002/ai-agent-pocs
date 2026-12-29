import asyncio

import psycopg
import pytest

from agent_core.rag import Index, Section
from database.connection import connect, read
from database.setup import setup


def test_tools_cannot_change_data():
    with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
        read("DELETE FROM expense.claims RETURNING id")


def test_setup_can_run_again_and_keeps_the_audit_log():
    with connect() as db:
        db.execute("INSERT INTO agents.runs (use_case, item_id, model, status) "
                   "VALUES ('x', 'y', 'z', 'waiting')")
    before = read("SELECT count(*) AS n FROM agents.runs")
    with connect() as db:
        setup(db)
    assert read("SELECT count(*) AS n FROM agents.runs") == before
    assert read("SELECT count(*) AS n FROM expense.claims") == [{"n": 9}]


def test_only_changed_text_is_embedded(model, monkeypatch, tmp_path):
    from agent_core import llm
    embedded = []

    async def embed(texts, kind):
        embedded.append((kind, len(texts)))
        return await model.embed(texts, kind)
    monkeypatch.setattr(llm, "embed", embed)
    index = Index("test", tmp_path)
    index.sections = [Section("T-1", "Hotels", "Hotel limits"), Section("T-2", "Trains", "Train class")]
    assert asyncio.run(index.search(["Which train class?"]))[0]["id"] == "T-2"
    index.sections = [Section("T-1", "Hotels", "New hotel limits")]
    found = asyncio.run(index.search(["Which train class?"]))
    assert [s["id"] for s in found] == ["T-1"]
    assert embedded == [("search_document", 2), ("search_query", 1),
                        ("search_document", 1), ("search_query", 1)]

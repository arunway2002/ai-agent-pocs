"""Create the tables and load the example data. Safe to run again: it keeps the audit log.

    python -m database.setup
"""
import json
import sys
from pathlib import Path

import psycopg
from psycopg import sql

from .connection import connect, problem

ROOT = Path(__file__).parents[1]


def example_data():
    """Table name -> rows. Tables that others refer to come first."""
    def load(path):
        return json.loads((ROOT / path).read_text(encoding="utf-8"))

    limits = load("finance_expense_audit/data/limits.json")
    budget = load("finance_budget_variance/data/budget.json")
    shipments = load("supply_chain_delay/data/shipments.json")
    return {
        "expense.exchange_rates": [
            {"currency": c, "rate_to_eur": r} for c, r in limits["exchange_rates"].items()],
        "expense.hotel_limits": [
            {"city": c, "limit_eur": e} for c, e in limits["hotel_limits"].items()],
        "expense.claims": load("finance_expense_audit/data/claims.json"),
        "budget.accounts": [
            {"account": a, "name": name, "owner": budget["owners"][a],
             "monthly_budget": budget["budget"][a]} for a, name in budget["accounts"].items()],
        "budget.postings": budget["postings"],
        "supply.shipments": [{k: v for k, v in s.items() if k != "orders"} for s in shipments],
        "supply.orders": [
            {"id": o["order"], "shipment_id": s["id"], **{k: v for k, v in o.items() if k != "order"}}
            for s in shipments for o in s["orders"]],
    }


def setup(db):
    db.execute((Path(__file__).parent / "schema.sql").read_text(encoding="utf-8"))
    data = example_data()
    for table in reversed(data):
        db.execute(sql.SQL("DELETE FROM {}").format(sql.Identifier(*table.split("."))))
    for table, rows in data.items():
        columns = list(rows[0])
        db.cursor().executemany(sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
            sql.Identifier(*table.split(".")), sql.SQL(", ").join(map(sql.Identifier, columns)),
            sql.SQL(", ").join(sql.Placeholder(c) for c in columns)), rows)
    return {table: len(rows) for table, rows in data.items()}


if __name__ == "__main__":
    try:
        with connect() as connection:
            for name, count in setup(connection).items():
                print(f"{name}: {count} rows")
    except psycopg.OperationalError as error:
        sys.exit(problem(error))

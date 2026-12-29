"""Connection to PostgreSQL. The settings come from the file .env, never from the code."""
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row
from psycopg.types.numeric import FloatLoader
from psycopg.types.string import TextLoader

load_dotenv(Path(__file__).parents[1] / ".env")


def connect(read_only=False, database=None):
    """Use it with "with": it commits at the end, or rolls back after an error."""
    missing = [name for name in ("POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD")
               if not os.getenv(name)]
    if missing:
        raise psycopg.OperationalError(f"Set {', '.join(missing)} in the file .env")
    db = psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"), port=os.getenv("POSTGRES_PORT", "5434"),
        dbname=database or os.environ["POSTGRES_DB"], user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"], connect_timeout=5, row_factory=dict_row)
    db.read_only = read_only
    # The tools answer in JSON, which has no type for decimals and dates
    db.adapters.register_loader("numeric", FloatLoader)
    db.adapters.register_loader("date", TextLoader)
    return db


def read(sql, parameters=()):
    """Rows of a query as dictionaries. PostgreSQL refuses every change in this connection."""
    with connect(read_only=True) as db:
        return db.execute(sql, parameters).fetchall()


def problem(error):
    """A short text for the person, without details of the connection."""
    if isinstance(error, psycopg.errors.UndefinedTable):
        return "The tables are missing. Run: python -m database.setup"
    if str(error).startswith("Set "):
        return str(error)
    if "password authentication failed" in str(error):
        return "PostgreSQL refused the password. Check the file .env"
    return "PostgreSQL does not answer. Run: docker compose up -d --wait"

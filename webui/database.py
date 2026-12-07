"""PostgreSQL connections. All deployments and integration tests use PostgreSQL."""
import os
import re
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row


@contextmanager
def db_session():
    required = ("POSTGRES_HOST", "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise RuntimeError("PostgreSQL configuration required: " + ", ".join(missing))
    schema = os.environ.get("POSTGRES_SCHEMA", "public")
    if not re.fullmatch(r"[a-z_][a-z0-9_]{0,62}", schema):
        raise RuntimeError("Invalid POSTGRES_SCHEMA")
    with psycopg.connect(
        host=os.environ["POSTGRES_HOST"], port=os.environ.get("POSTGRES_PORT", "5432"),
        user=os.environ["POSTGRES_USER"], password=os.environ["POSTGRES_PASSWORD"],
        dbname=os.environ["POSTGRES_DB"], row_factory=dict_row,
        options=f"-csearch_path={schema}", connect_timeout=5,
    ) as connection:
        yield connection


def execute(connection, query, params=()):
    return connection.execute(query, params)

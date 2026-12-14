"""PostgreSQL connections. All deployments and integration tests use PostgreSQL."""
import os
import re
from contextlib import contextmanager
from contextvars import ContextVar

import psycopg
from psycopg.rows import dict_row


world_schema = ContextVar("world_schema", default=None)


def db_session():
    return _session(world_schema.get())


def registry_session():
    return _session(os.environ.get("POSTGRES_SCHEMA", "public"))


@contextmanager
def _session(schema):
    required = ("POSTGRES_HOST", "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise RuntimeError("PostgreSQL configuration required: " + ", ".join(missing))
    if schema is None:
        raise RuntimeError("Game data requires a bound world")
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

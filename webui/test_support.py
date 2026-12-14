"""Disposable PostgreSQL schemas for real integration tests, never the public schema."""
import os
import re
import uuid
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.rows import dict_row


class PostgresTestDatabase:
    def __init__(self):
        self.env = os.environ.copy()
        config = Path(__file__).resolve().parents[1] / ".env"
        if config.exists():
            for line in config.read_text(encoding="utf-8-sig").splitlines():
                key, sep, value = line.partition("=")
                if sep and key.startswith("POSTGRES_"):
                    self.env.setdefault(key.strip(), value.strip().strip('\"\''))
        self.schema = "test_little_acre_" + uuid.uuid4().hex
        self.env["POSTGRES_SCHEMA"] = self.schema

    def connection(self, room_id="meadow"):
        connection = psycopg.connect(
            host=self.env["POSTGRES_HOST"], port=self.env.get("POSTGRES_PORT", "5432"),
            user=self.env["POSTGRES_USER"], password=self.env["POSTGRES_PASSWORD"],
            dbname=self.env["POSTGRES_DB"], options=f"-csearch_path={self.schema}",
            row_factory=dict_row, connect_timeout=5,
        )

        if room_id is not None and connection.execute("SELECT to_regclass('game_worlds') AS name").fetchone()["name"]:
            record = connection.execute("SELECT namespace FROM game_worlds WHERE room_id=%s", (room_id,)).fetchone()
            if record:
                connection.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(record["namespace"])))
        return connection

    def cleanup(self):
        if not re.fullmatch(r"test_little_acre_[a-f0-9]{32}", self.schema):
            raise RuntimeError("Refusing to drop a non-test schema")
        with self.connection(None) as connection:
            if connection.execute("SELECT to_regclass('game_worlds') AS name").fetchone()["name"]:
                for row in connection.execute('SELECT namespace FROM game_worlds'):
                    if not re.fullmatch(r'acre_[a-f0-9]{32}', row['namespace']):
                        raise RuntimeError('Invalid test world namespace')
                    connection.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(row['namespace'])))
            connection.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(self.schema)))

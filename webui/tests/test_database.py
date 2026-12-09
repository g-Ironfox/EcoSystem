"""Verify PostgreSQL-only configuration and non-destructive upgrades of legacy tables."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from psycopg import sql
from map_data import DEFAULT_MAP
from test_support import PostgresTestDatabase


class DatabaseMigrationTests(unittest.TestCase):
    def test_postgres_configuration_is_required_without_sqlite_fallback(self):
        env = os.environ.copy()
        for key in ("POSTGRES_HOST", "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB"):
            env.pop(key, None)
        result = subprocess.run([sys.executable, "-c", "from database import db_session; db_session().__enter__()"],
                                cwd=Path(__file__).resolve().parents[1], env=env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("PostgreSQL configuration required", result.stderr)

    def test_existing_profiles_inventories_maps_survive_idempotent_upgrade(self):
        database = PostgresTestDatabase()
        self.addCleanup(database.cleanup)
        slots = [{"itemId": "wood", "quantity": 7}] + [None] * 23
        saved_map = {**DEFAULT_MAP, "name": "原有农场"}
        with database.connection() as connection:
            connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(database.schema)))
            connection.execute("CREATE TABLE users (user_id TEXT PRIMARY KEY, display_name TEXT NOT NULL, active BOOLEAN NOT NULL, created_at TEXT NOT NULL, last_seen TEXT NOT NULL)")
            connection.execute("CREATE TABLE user_inventories (user_id TEXT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE, body TEXT NOT NULL, updated_at TEXT NOT NULL)")
            connection.execute("CREATE TABLE game_maps (map_id TEXT PRIMARY KEY, body TEXT NOT NULL, revision INTEGER NOT NULL, updated_at TEXT NOT NULL)")
            connection.execute("INSERT INTO users VALUES ('legacy-user', '原有玩家', TRUE, 'old-created', 'old-seen'), ('xinghe', '已经改名的住民', FALSE, 'old-created', 'old-seen')")
            connection.execute("INSERT INTO user_inventories VALUES ('legacy-user', %s, 'old-updated')", (json.dumps(slots),))
            connection.execute("INSERT INTO game_maps VALUES ('main', %s, 9, 'old-map-updated')", (json.dumps(saved_map),))
        for _ in range(2):
            result = subprocess.run([sys.executable, "-c", "import main; main.initialize_database()"],
                                    cwd=Path(__file__).resolve().parents[1], env=database.env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
        with database.connection() as connection:
            legacy = connection.execute("SELECT * FROM users WHERE user_id = 'legacy-user'").fetchone()
            self.assertEqual((legacy["display_name"], legacy["skin_id"], legacy["created_at"]), ("原有玩家", "farmer-0", "old-created"))
            resident = connection.execute("SELECT * FROM users WHERE user_id = 'xinghe'").fetchone()
            self.assertEqual(resident["display_name"], "已经改名的住民")
            self.assertFalse(resident["active"])
            self.assertEqual(connection.execute("SELECT skin_id FROM users WHERE user_id = 'xiling'").fetchone()["skin_id"], "resident-xiling")
            self.assertEqual(json.loads(connection.execute("SELECT body FROM user_inventories WHERE user_id = 'legacy-user'").fetchone()["body"]), slots)
            stored = connection.execute("SELECT * FROM game_maps WHERE map_id = 'main'").fetchone()
            self.assertEqual((json.loads(stored["body"]), stored["revision"]), (saved_map, 9))
            connection.execute("DELETE FROM users WHERE user_id = 'legacy-user'")
            self.assertIsNone(connection.execute("SELECT * FROM user_inventories WHERE user_id = 'legacy-user'").fetchone())

    def test_legacy_map_gets_one_machine_and_deleted_machine_stays_deleted(self):
        database = PostgresTestDatabase()
        self.addCleanup(database.cleanup)
        def initialize():
            result = subprocess.run([sys.executable, "-c", "import main; main.initialize_database()"], cwd=Path(__file__).resolve().parents[1], env=database.env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
        initialize()
        legacy = {**DEFAULT_MAP, "objects": [obj for obj in DEFAULT_MAP["objects"] if obj["type"] != "thresher"]}
        with database.connection() as connection:
            connection.execute("UPDATE game_maps SET body = %s, revision = 7 WHERE map_id = 'main'", (json.dumps(legacy),))
            connection.execute("DELETE FROM game_migrations WHERE name = 'starter-thresher-v1'")
        initialize()
        initialize()
        with database.connection() as connection:
            row = connection.execute("SELECT body, revision FROM game_maps WHERE map_id = 'main'").fetchone()
            upgraded = json.loads(row["body"])
            self.assertEqual(row["revision"], 8)
            self.assertEqual(upgraded["objects"][:-1], legacy["objects"])
            self.assertEqual(upgraded["terrain"], legacy["terrain"])
            self.assertEqual(sum(obj["type"] == "thresher" for obj in upgraded["objects"]), 1)
            connection.execute("UPDATE game_maps SET body = %s, revision = 9 WHERE map_id = 'main'", (json.dumps(legacy),))
        initialize()
        with database.connection() as connection:
            row = connection.execute("SELECT body, revision FROM game_maps WHERE map_id = 'main'").fetchone()
            self.assertEqual((json.loads(row["body"]), row["revision"]), (legacy, 9))


    def test_existing_farm_gets_bakery_once_and_deleted_stations_stay_deleted(self):
        database = PostgresTestDatabase()
        self.addCleanup(database.cleanup)
        def initialize():
            result = subprocess.run([sys.executable, "-c", "import main; main.initialize_database()"], cwd=Path(__file__).resolve().parents[1], env=database.env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
        initialize()
        legacy = {**DEFAULT_MAP, "name": "保留的农场", "objects": [obj for obj in DEFAULT_MAP["objects"] if obj["type"] not in {"prep-board", "oven"}]}
        with database.connection() as connection:
            connection.execute("UPDATE game_maps SET body = %s, revision = 17 WHERE map_id = 'main'", (json.dumps(legacy),))
            connection.execute("DELETE FROM game_migrations WHERE name = 'starter-bakery-v1'")
        initialize()
        initialize()
        with database.connection() as connection:
            row = connection.execute("SELECT body, revision FROM game_maps WHERE map_id = 'main'").fetchone()
            upgraded = json.loads(row["body"])
            self.assertEqual(row["revision"], 18)
            self.assertEqual(upgraded["objects"][:-2], legacy["objects"])
            self.assertEqual(upgraded["terrain"], legacy["terrain"])
            self.assertEqual(upgraded["name"], legacy["name"])
            for station in ["prep-board", "oven"]:
                self.assertEqual(sum(obj["type"] == station for obj in upgraded["objects"]), 1)
            connection.execute("UPDATE game_maps SET body = %s, revision = 19 WHERE map_id = 'main'", (json.dumps(legacy),))
        initialize()
        with database.connection() as connection:
            row = connection.execute("SELECT body, revision FROM game_maps WHERE map_id = 'main'").fetchone()
            self.assertEqual((json.loads(row["body"]), row["revision"]), (legacy, 19))

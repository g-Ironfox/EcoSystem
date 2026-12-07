"""Real WebSocket/API integration with threaded Python NPC clients."""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from unittest.mock import patch
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from websockets.sync.client import connect

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from npc.service import NpcService, Settings
from npc.behavior import Resident

TEST_RESIDENTS = (Resident("test-one", "测试住民一"), Resident("test-two", "测试住民二"))


class NpcIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.storage = tempfile.TemporaryDirectory()
        with socket.socket() as candidate:
            candidate.bind(("127.0.0.1", 0))
            cls.port = candidate.getsockname()[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.ws_base = f"ws://127.0.0.1:{cls.port}"
        cls.start_server()

    @classmethod
    def start_server(cls):
        env = os.environ.copy()
        env.pop("POSTGRES_HOST", None)
        env["SQLITE_PATH"] = str(Path(cls.storage.name) / "users.sqlite3")
        cls.server = subprocess.Popen(
            [sys.executable, "-c",
             "import main, uvicorn; main.NPC_CHARACTERS = ('test-one', 'test-two'); "
             f"uvicorn.run(main.app, host='127.0.0.1', port={cls.port})"],
            cwd=Path(__file__).resolve().parents[2] / "webui", env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        for _ in range(100):
            try:
                with urlopen(cls.base + "/api/health", timeout=0.5):
                    return
            except (URLError, OSError):
                if cls.server.poll() is not None:
                    break
                time.sleep(0.1)
        cls.server.terminate()
        cls.server.wait(timeout=5)
        raise RuntimeError("NPC test API did not start")

    @classmethod
    def tearDownClass(cls):
        cls.server.terminate()
        cls.server.wait(timeout=5)
        cls.storage.cleanup()

    def setUp(self):
        # Fixture residents exist in test processes only, never in the game roster.
        fixture = patch("npc.service.RESIDENTS", TEST_RESIDENTS)
        fixture.start()
        self.addCleanup(fixture.stop)
        self.room = "npc-test-" + uuid.uuid4().hex[:8]

    def users(self):
        with urlopen(self.base + "/api/admin/users", timeout=3) as response:
            return json.load(response)

    def npc(self, **overrides):
        params = {"npc_id": "test-one", "name": "测试住民一", "character": "test-one", **overrides}
        return connect(f"{self.ws_base}/ws/npc/{self.room}?{urlencode(params)}", proxy=None, open_timeout=3)

    def receive_until(self, client, predicate, timeout=5):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            message = json.loads(client.recv(timeout=max(0.01, deadline - time.monotonic())))
            if predicate(message):
                return message
        self.fail("Expected WebSocket event did not arrive")

    def test_identity_validation_duplicate_movement_and_permissions(self):
        before = self.users()
        for overrides in ({"npc_id": "bad id"}, {"name": " "}, {"character": "missing"}):
            with self.npc(**overrides) as invalid:
                self.assertEqual(json.loads(invalid.recv(timeout=3))["type"], "error")
        with self.npc() as npc:
            welcome = json.loads(npc.recv(timeout=3))
            self.assertEqual(welcome["playerId"], "npc:test-one")
            self.assertIsNone(welcome["userId"])
            self.assertEqual(welcome["player"]["kind"], "npc")
            self.assertEqual(json.loads(npc.recv(timeout=3))["type"], "state")
            with self.npc() as duplicate:
                self.assertEqual(json.loads(duplicate.recv(timeout=3))["message"], "NPC already controlled")
            # Invalid messages don't kill the controller or corrupt world state.
            for payload in ('{', '[]', '{"type":"move","x":"bad"}',
                            '{"type":"move","x":NaN}', '{"type":"move","facing":{}}'):
                npc.send(payload)
            npc.send(json.dumps({"type": "plot", "x": 1, "y": 1, "action": "hoe"}))
            npc.send(json.dumps({"type": "reset"}))
            npc.send(json.dumps({"type": "move", "x": -99, "y": 9999, "facing": "right", "moving": True}))
            move = self.receive_until(npc, lambda m: m["type"] == "player")["player"]
            world = welcome["world"]
            margin = world["borderTiles"] * world["tileSize"] + world["tileSize"] / 2
            self.assertEqual((move["x"], move["y"]), (margin, world["height"] * world["tileSize"] - margin))
            with connect(f"{self.ws_base}/ws/{self.room}?user_id=observer-{self.room}", proxy=None) as observer:
                json.loads(observer.recv(timeout=3))
                state = json.loads(observer.recv(timeout=3))
                self.assertEqual(state["plots"], {})
                self.assertEqual(len(state["players"]), 2)
                # NPCs never create users or appear in the user's online status.
                added = [u for u in self.users() if u["user_id"] not in {u["user_id"] for u in before}]
                self.assertEqual(len(added), 1)
                self.assertTrue(added[0]["online"])
        with self.npc() as replacement:
            self.assertEqual(json.loads(replacement.recv(timeout=3))["type"], "welcome")

    def test_all_resident_threads_move_and_disconnect_cleanly(self):
        total = len(TEST_RESIDENTS)
        with connect(f"{self.ws_base}/ws/{self.room}?user_id=observer-{self.room}", proxy=None) as observer:
            world = json.loads(observer.recv(timeout=3))["world"]
            margin = world["borderTiles"] * world["tileSize"] + world["tileSize"] / 2
            json.loads(observer.recv(timeout=3))
            before = len(self.users())
            service = NpcService(Settings(game_url=self.ws_base, room=self.room, count=total))
            service.start()
            try:
                moved, idle = set(), set()
                deadline = time.monotonic() + 12
                while time.monotonic() < deadline and (len(moved) < total or len(idle) < total):
                    message = json.loads(observer.recv(timeout=3))
                    entities = [message["player"]] if message["type"] == "player" else message.get("players", {}).values()
                    for entity in entities:
                        if entity.get("kind") != "npc":
                            continue
                        self.assertTrue(margin <= entity["x"] <= world["width"] * world["tileSize"] - margin
                                        and margin <= entity["y"] <= world["height"] * world["tileSize"] - margin)
                        (moved if entity["moving"] else idle).add(entity["id"])
                self.assertEqual(moved, {f"npc:{resident.id}" for resident in TEST_RESIDENTS})
                self.assertEqual(len(idle), total)
                status = service.status()
                self.assertEqual(status["status"], "ok")
                self.assertEqual(status["connected"], total)
                self.assertTrue(all(n["connections"] == 1 and n["last_error"] is None for n in status["npcs"]))
                self.assertEqual(len({c.ident for c in service.controllers}), total)
                self.assertTrue(all(c.is_alive() for c in service.controllers))
                self.assertEqual(len(self.users()), before)
            finally:
                service.stop()
            self.assertTrue(all(not c.is_alive() for c in service.controllers))
            self.receive_until(observer, lambda m: m["type"] == "state" and
                               not any(p.get("kind") == "npc" for p in m["players"].values()))

    def test_workers_reconnect_after_server_restart(self):
        service = NpcService(Settings(game_url=self.ws_base, room=self.room, count=2))
        service.start()
        try:
            deadline = time.monotonic() + 6
            while service.status()["connected"] < 2 and time.monotonic() < deadline:
                time.sleep(0.05)
            self.assertEqual(service.status()["connected"], 2)
            type(self).server.terminate()
            type(self).server.wait(timeout=5)
            type(self).start_server()
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                states = service.status()["npcs"]
                if all(s["connected"] and s["connections"] >= 2 for s in states):
                    break
                time.sleep(0.05)
            self.assertTrue(all(s["connected"] and s["connections"] >= 2 for s in service.status()["npcs"]))
        finally:
            service.stop()


if __name__ == "__main__":
    unittest.main()

"""Real WebSocket/API integration with threaded Python NPC clients."""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import unittest
import uuid
from unittest.mock import patch
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from websockets.exceptions import ConnectionClosed
from websockets.sync.client import connect

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from npc.service import NpcService, Settings
from npc.behavior import Resident
from npc.farming import WheatFarmer
from webui.test_support import PostgresTestDatabase

TEST_RESIDENTS = (Resident("test-one", "测试住民一"), Resident("test-two", "测试住民二"))


class NpcIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database = PostgresTestDatabase()
        with socket.socket() as candidate:
            candidate.bind(("127.0.0.1", 0))
            cls.port = candidate.getsockname()[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.ws_base = f"ws://127.0.0.1:{cls.port}"
        cls.start_server()

    @classmethod
    def start_server(cls):
        env = cls.database.env
        cls.server = subprocess.Popen(
            [sys.executable, "-c",
             "import main, machines, uvicorn; "
             "main.GROWTH_SECONDS = 0.25; machines.RULES['thresher']['durationMs'] = 600; "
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
        cls.database.cleanup()

    def setUp(self):
        # Fixture residents exist in test processes only, never in the game roster.
        fixture = patch("npc.service.RESIDENTS", TEST_RESIDENTS)
        fixture.start()
        self.addCleanup(fixture.stop)
        self.room = "npc-test-" + uuid.uuid4().hex[:8]
        with urlopen(Request(self.base + "/api/admin/rooms", method="POST",
                             headers={"Content-Type": "application/json"},
                             data=json.dumps({"room_id": self.room}).encode()), timeout=3):
            pass

    def users(self):
        with urlopen(self.base + "/api/admin/users?room_id=" + self.room, timeout=3) as response:
            return json.load(response)

    def npc(self, **overrides):
        params = {"user_id": "test-one", **overrides}
        return connect(f"{self.ws_base}/ws/{self.room}?{urlencode(params)}", proxy=None, open_timeout=3)

    def receive_until(self, client, predicate, timeout=5):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            message = json.loads(client.recv(timeout=max(0.01, deadline - time.monotonic())))
            if predicate(message):
                return message
        self.fail("Expected WebSocket event did not arrive")

    def test_shared_identity_inventory_and_farming_permissions(self):
        with self.npc(user_id="bad id") as invalid:
            self.assertEqual(json.loads(invalid.recv(timeout=3))["type"], "error")
        with self.npc() as npc:
            welcome = json.loads(npc.recv(timeout=3))
            self.assertEqual(welcome["userId"], "test-one")
            self.assertEqual(welcome["playerId"], "test-one")
            self.assertIsNotNone(welcome["inventory"])
            self.assertIn("skinId", welcome["player"])
            self.receive_until(npc, lambda m: m["type"] == "state")
            # A second connection for the active identity is rejected.
            with self.npc() as duplicate:
                rejection = json.loads(duplicate.recv(timeout=3))
                self.assertEqual(rejection, {"type": "error", "message": "User already connected"})
                with self.assertRaises(ConnectionClosed) as closed:
                    duplicate.recv(timeout=3)
                self.assertEqual(closed.exception.rcvd.code, 1008)
            for payload in ('{', '[]', '{"type":"move","x":"bad"}', '{"type":"move","x":NaN}'):
                npc.send(payload)
            x, y = WheatFarmer(welcome, 0, 1).fields[0]
            for action in ("hoe", "seed"):
                npc.send(json.dumps({"type": "plot", "action": action, "x": x, "y": y}))
                self.receive_until(npc, lambda m: m["type"] == "plot")
            inventory = self.receive_until(npc, lambda m: m["type"] == "inventory")["inventory"]
            self.assertEqual(next(s["quantity"] for s in inventory["slots"] if s and s["itemId"] == "turnip_seed"), 11)
            self.assertTrue(next(u for u in self.users() if u["user_id"] == "test-one")["online"])
            npc.send(json.dumps({"type": "move", "x": -99, "y": 9999, "facing": "right", "moving": True}))
            move = self.receive_until(npc, lambda m: m["type"] == "player")["player"]
            self.assertEqual((move["x"], move["y"]), (48, 1488))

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
                        if entity["userId"] not in {r.id for r in TEST_RESIDENTS}:
                            continue
                        self.assertTrue(margin <= entity["x"] <= world["width"] * world["tileSize"] - margin
                                        and margin <= entity["y"] <= world["height"] * world["tileSize"] - margin)
                        (moved if entity["moving"] else idle).add(entity["id"])
                self.assertEqual(moved, {resident.id for resident in TEST_RESIDENTS})
                self.assertEqual(len(idle), total)
                status = service.status()
                self.assertEqual(status["status"], "ok")
                self.assertEqual(status["connected"], total)
                self.assertTrue(all(n["connections"] == 1 and n["last_error"] is None for n in status["npcs"]))
                self.assertEqual(len({c.ident for c in service.controllers}), total)
                self.assertTrue(all(c.is_alive() for c in service.controllers))
                self.assertTrue({r.id for r in TEST_RESIDENTS}.issubset({u["user_id"] for u in self.users()}))
            finally:
                service.stop()
            self.assertTrue(all(not c.is_alive() for c in service.controllers))
            self.receive_until(observer, lambda m: m["type"] == "state" and
                               not any(p["userId"] in {r.id for r in TEST_RESIDENTS} for p in m["players"].values()))

    def test_autonomous_wheat_harvest_thresher_and_replant(self):
        resident = Resident("test-cycle", "测试种麦住民")
        with patch("npc.service.RESIDENTS", (resident,)):
            service = NpcService(Settings(game_url=self.ws_base, room=self.room, count=1, speed=200))
        with self.npc(user_id=resident.id, mode="observer") as observer:
            welcome = json.loads(observer.recv(timeout=3))
            initial_seeds = sum(s["quantity"] for s in welcome["inventory"]["slots"]
                                if s and s["itemId"] == "wheat_seed")
            service.start()
            try:
                completed, actions, errors = 0, [], []
                final_inventory = None
                deadline = time.monotonic() + 45
                while time.monotonic() < deadline:
                    event = json.loads(observer.recv(timeout=3))
                    if event.get("actorId") == resident.id:
                        if event["type"] == "plot":
                            actions.append(event["plot"])
                        elif event["type"] == "machine":
                            if event["state"] == "complete":
                                completed += 1
                            elif event["state"] == "error":
                                errors.append(event)
                    if event["type"] == "inventory" and completed == 2:
                        final_inventory = event["inventory"]
                        break
                self.assertEqual(completed, 2, service.status())
                self.assertEqual(errors, [])
                self.assertIsNotNone(final_inventory)
                totals = {}
                for item in final_inventory["slots"]:
                    if item:
                        totals[item["itemId"]] = totals.get(item["itemId"], 0) + item["quantity"]
                self.assertEqual(totals["wheat_seed"], initial_seeds + 2)
                self.assertEqual(totals["straw"], 2)
                self.assertEqual(totals.get("wheat", 0), 0)
                self.assertGreaterEqual(sum(p.get("seed") == "wheat" for p in actions), 4)
                self.assertEqual(len({(p["x"], p["y"]) for p in actions}), 1)
            finally:
                service.stop()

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

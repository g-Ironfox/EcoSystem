"""Integration checks against a real isolated HTTP/WebSocket server.

Run from webui: python -m unittest discover -s tests -v
"""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from websockets.sync.client import connect


class UserIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.storage = tempfile.TemporaryDirectory(prefix="little-acre-users-")
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            cls.port = listener.getsockname()[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        env = os.environ.copy()
        env.pop("POSTGRES_HOST", None)
        env["SQLITE_PATH"] = str(Path(cls.storage.name) / "users.sqlite3")
        cls.server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(cls.port)],
            cwd=Path(__file__).resolve().parents[1],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(100):
            try:
                with urlopen(cls.base + "/api/health", timeout=1):
                    return
            except (URLError, OSError):
                if cls.server.poll() is not None:
                    break
                time.sleep(0.1)
        cls.server.terminate()
        cls.server.wait(timeout=5)
        cls.storage.cleanup()
        raise RuntimeError("Test API did not start")

    @classmethod
    def tearDownClass(cls):
        cls.server.terminate()
        cls.server.wait(timeout=5)
        cls.storage.cleanup()

    def setUp(self):
        self.user_id = f"test-{uuid.uuid4().hex[:10]}"

    def api(self, method="GET", path="/api/admin/users", data=None):
        request = Request(
            self.base + path,
            data=None if data is None else json.dumps(data).encode(),
            headers={"Content-Type": "application/json"},
            method=method,
        )
        try:
            response = urlopen(request, timeout=5)
        except HTTPError as error:
            response = error
        with response:
            return response.status, json.loads(response.read())

    def socket(self, user_id=None):
        return connect(f"ws://127.0.0.1:{self.port}/ws/test?user_id={user_id or self.user_id}", open_timeout=3)

    def current(self):
        return next(user for user in self.api()[1] if user["user_id"] == self.user_id)

    def test_crud_and_validation(self):
        body = {"user_id": self.user_id, "display_name": "麦子"}
        self.assertEqual(self.api("POST", data=body)[0], 201)
        self.assertEqual(self.api("POST", data=body)[0], 409)
        path = f"/api/admin/users/{self.user_id}"
        for data in ({}, {"display_name": None}, {"active": None}, {"display_name": "   "}):
            self.assertEqual(self.api("PATCH", path, data)[0], 400)
        self.assertEqual(self.api("POST", data={**body, "user_id": "bad id"})[0], 400)
        self.assertEqual(self.api("PATCH", path, {"display_name": "小麦"})[0], 200)
        self.assertEqual(self.current()["display_name"], "小麦")
        self.assertEqual(self.api("DELETE", path)[0], 200)
        self.assertEqual(self.api("DELETE", path)[0], 404)

    def test_identity_live_rename_disable_and_reentry(self):
        path = f"/api/admin/users/{self.user_id}"
        with self.socket() as player:
            welcome = json.loads(player.recv(timeout=3))
            self.assertEqual(welcome["userId"], self.user_id)
            self.assertEqual(json.loads(player.recv(timeout=3))["type"], "state")
            self.assertTrue(self.current()["online"])
            created = self.current()["created_at"]
            self.assertEqual(self.api("PATCH", path, {"display_name": "小麦"})[0], 200)
            state = json.loads(player.recv(timeout=3))
            self.assertEqual(state["players"][welcome["playerId"]]["name"], "小麦")
            self.assertEqual(self.api("PATCH", path, {"active": False})[0], 200)
            self.assertEqual(json.loads(player.recv(timeout=3))["message"], "User disabled")
        self.assertFalse(self.current()["online"])
        with self.socket() as blocked:
            self.assertEqual(json.loads(blocked.recv(timeout=3))["message"], "User disabled")
        self.api("PATCH", path, {"active": True})
        with self.socket() as returning:
            self.assertEqual(json.loads(returning.recv(timeout=3))["displayName"], "小麦")
        self.assertEqual(self.current()["created_at"], created)
        self.assertEqual(sum(u["user_id"] == self.user_id for u in self.api()[1]), 1)

    def test_delete_disconnects_active_player(self):
        with self.socket() as player:
            json.loads(player.recv(timeout=3))
            json.loads(player.recv(timeout=3))
            self.assertEqual(self.api("DELETE", f"/api/admin/users/{self.user_id}")[0], 200)
            self.assertEqual(json.loads(player.recv(timeout=3))["message"], "User deleted")
        self.assertFalse(any(u["user_id"] == self.user_id for u in self.api()[1]))

    def test_expanded_world_movement_and_farming_bounds(self):
        room = f"world-{uuid.uuid4().hex[:10]}"
        with connect(f"ws://127.0.0.1:{self.port}/ws/{room}?user_id={self.user_id}", open_timeout=3) as player:
            welcome = json.loads(player.recv(timeout=3))
            self.assertEqual(welcome["world"], {"width": 72, "height": 48, "tileSize": 32, "borderTiles": 1})
            json.loads(player.recv(timeout=3))
            for x, y, expected in ((1900, 1200, (1900, 1200)), (9999, 9999, (2256, 1488)), (-1, -1, (48, 48)), (-1, 9999, (48, 1488)), (9999, -1, (2256, 48))):
                player.send(json.dumps({"type": "move", "x": x, "y": y, "facing": "right", "moving": True}))
                actor = json.loads(player.recv(timeout=3))["player"]
                self.assertEqual((actor["x"], actor["y"]), expected)
            for action, field, value in (("hoe", "tilled", True), ("water", "watered", True), ("seed", "seed", "turnip")):
                player.send(json.dumps({"type": "plot", "x": 70, "y": 46, "action": action}))
                event = json.loads(player.recv(timeout=3))
                while event["type"] != "plot":
                    event = json.loads(player.recv(timeout=3))
                plot = event["plot"]
                self.assertEqual((plot["x"], plot["y"]), (70, 46))
                self.assertEqual(plot[field], value)
            # Invalid plots must be ignored, with no broadcast before the reset.
            for x, y in ((72, 47), (71, 48), (-1, 0), (0, -1), (0, 20), (71, 20), (20, 0), (20, 47), (0, 0), (71, 47)):
                player.send(json.dumps({"type": "plot", "x": x, "y": y, "action": "hoe"}))
            player.send(json.dumps({"type": "reset"}))
            state = json.loads(player.recv(timeout=3))
            while state["type"] == "inventory":
                state = json.loads(player.recv(timeout=3))
            self.assertEqual(state["type"], "state")
            self.assertEqual(state["plots"], {})

    def test_npc_receives_expanded_world_and_can_enter_extension(self):
        room = f"npc-world-{uuid.uuid4().hex[:10]}"
        with connect(f"ws://127.0.0.1:{self.port}/ws/npc/{room}?npc_id=world-check&name=Scout&character=xinghe", open_timeout=3) as npc:
            welcome = json.loads(npc.recv(timeout=3))
            self.assertEqual(welcome["world"], {"width": 72, "height": 48, "tileSize": 32, "borderTiles": 1})
            json.loads(npc.recv(timeout=3))
            npc.send(json.dumps({"type": "move", "x": 2000, "y": 1300, "facing": "down", "moving": True}))
            actor = json.loads(npc.recv(timeout=3))["player"]
            self.assertEqual((actor["x"], actor["y"]), (2000, 1300))
            for x, y, expected in ((-999, -999, (48, 48)), (9999, 9999, (2256, 1488))):
                npc.send(json.dumps({"type": "move", "x": x, "y": y, "facing": "down", "moving": True}))
                actor = json.loads(npc.recv(timeout=3))["player"]
                self.assertEqual((actor["x"], actor["y"]), expected)

    def test_game_and_admin_production_pages(self):
        for path in ("/", "/admin", "/admin.html"):
            with urlopen(self.base + path, timeout=3) as response:
                self.assertEqual(response.status, 200)
                self.assertIn("Little Acre", response.read().decode())


if __name__ == "__main__":
    unittest.main()

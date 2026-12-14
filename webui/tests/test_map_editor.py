"""Real HTTP/WebSocket tests for map validation, persistence and publication."""
import copy
import json
import os
import socket
import subprocess
import sys
import time
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from websockets.sync.client import connect
from test_support import PostgresTestDatabase


class MapIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database = PostgresTestDatabase()
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            cls.port = listener.getsockname()[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.start_server()

    @classmethod
    def start_server(cls):
        env = cls.database.env
        cls.server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(cls.port)],
            cwd=Path(__file__).resolve().parents[1], env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        for _ in range(100):
            try:
                with urlopen(cls.base + "/api/health", timeout=1):
                    return
            except (URLError, OSError):
                if cls.server.poll() is not None:
                    break
                time.sleep(.1)
        cls.server.terminate()
        cls.server.wait(timeout=5)
        raise RuntimeError("Map test server did not start")

    @classmethod
    def tearDownClass(cls):
        cls.server.terminate()
        cls.server.wait(timeout=5)
        cls.database.cleanup()

    def setUp(self):
        self.room = 'maps-' + uuid.uuid4().hex[:8]
        self.api('POST', '/api/admin/rooms', {'room_id': self.room})

    def api(self, method="GET", path="/api/map", body=None):
        if path in ("/api/map", "/api/admin/map"):
            path += "?room_id=" + self.room
        request = Request(self.base + path, method=method,
                          data=None if body is None else json.dumps(body).encode(),
                          headers={"Content-Type": "application/json"})
        try:
            response = urlopen(request, timeout=5)
        except HTTPError as error:
            response = error
        with response:
            return response.status, json.load(response)

    def save(self, snapshot, document=None):
        return self.api("PUT", "/api/admin/map", {
            "map": document if document is not None else snapshot["map"],
            "expectedRevision": snapshot["revision"],
        })

    def receive_map(self, client):
        for _ in range(10):
            message = json.loads(client.recv(timeout=3))
            if message["type"] == "map":
                return message
        self.fail("Map update was not broadcast")

    def test_editor_routes_and_map_contract(self):
        status, data = self.api()
        self.assertEqual(status, 200)
        self.assertEqual((data["map"]["width"], data["map"]["height"]), (72, 48))
        self.assertEqual(data["map"]["borderTiles"], 1)
        self.assertTrue(data["map"]["terrain"])
        self.assertTrue(data["map"]["objects"])
        for path in ("/editor", "/editor.html"):
            with urlopen(self.base + path, timeout=3) as response:
                page = response.read().decode()
                self.assertIn("地图工坊", page)
                self.assertIn("map-editor", page)

    def test_save_broadcasts_to_players_npcs_and_new_connections(self):
        before = self.api()[1]
        document = copy.deepcopy(before["map"])
        document["name"] = "测试地图发布"
        document["terrain"] = [cell for cell in document["terrain"] if (cell["x"], cell["y"]) != (68, 42)]
        document["terrain"].append({"x": 68, "y": 42, "type": "water"})
        room = self.room
        with connect(f"ws://127.0.0.1:{self.port}/ws/{room}?user_id=map-test", proxy=None) as player:
            welcome = json.loads(player.recv(timeout=3))
            self.assertEqual(welcome["map"], before["map"])
            with connect(f"ws://127.0.0.1:{self.port}/ws/{room}?user_id=xinghe", proxy=None) as npc:
                self.assertEqual(json.loads(npc.recv(timeout=3))["map"], before["map"])
                status, saved = self.save(before, document)
                self.assertEqual(status, 200)
                self.assertEqual(saved["revision"], before["revision"] + 1)
                self.assertEqual(self.receive_map(player)["map"], document)
                self.assertEqual(self.receive_map(npc)["revision"], saved["revision"])
        with connect(f"ws://127.0.0.1:{self.port}/ws/{room}?user_id=new-map-test", proxy=None) as player:
            self.assertEqual(json.loads(player.recv(timeout=3))["map"], document)
        self.assertEqual(self.api()[1]["map"], document)

    def test_concurrent_saves_never_silently_overwrite(self):
        before = self.api()[1]
        a = copy.deepcopy(before["map"])
        b = copy.deepcopy(before["map"])
        a["name"], b["name"] = "编辑器一", "编辑器二"
        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(workers.map(lambda doc: self.save(before, doc), (a, b)))
        self.assertEqual(sorted(status for status, _ in results), [200, 409])
        saved = next(body for status, body in results if status == 200)
        self.assertEqual(self.api()[1]["map"], saved["map"])

    def test_invalid_maps_are_rejected_without_changing_saved_map(self):
        before = self.api()[1]
        invalid = []
        def altered(field, value):
            document = copy.deepcopy(before["map"])
            document[field] = value
            invalid.append(document)
        altered("width", 73)
        altered("borderTiles", 0)
        altered("name", "  ")
        altered("unknown", True)
        altered("terrain", [{"x": 0, "y": 5, "type": "path"}])
        altered("terrain", [{"x": 70, "y": 47, "type": "water"}])
        altered("terrain", [{"x": 1.5, "y": 5, "type": "path"}])
        altered("terrain", [{"x": 5, "y": 5, "type": "grass"}])
        altered("terrain", [{"x": 5, "y": 5, "type": "path"}] * 2)
        altered("objects", [{"id": "test", "type": "not-an-asset", "x": 5, "y": 5}])
        altered("objects", [{"id": "test", "type": "cottage", "x": 71, "y": 5}])
        altered("objects", [{"id": "test", "type": "cottage", "x": float("nan"), "y": 5}])
        altered("objects", [{"id": "test", "type": "cottage", "x": float("inf"), "y": 5}])
        altered("objects", [{"id": "test", "type": "cottage", "x": 5, "y": 5}] * 2)
        for index, document in enumerate(invalid):
            with self.subTest(index=index):
                self.assertEqual(self.save(before, document)[0], 422)
        self.assertEqual(self.api()[1], before)
        self.assertEqual(self.api("PUT", "/api/admin/map", {"map": before["map"], "expectedRevision": -1})[0], 422)

    def test_saved_soil_supports_farming_without_hoeing(self):
        before = self.api()[1]
        document = copy.deepcopy(before["map"])
        document["terrain"] = [cell for cell in document["terrain"]
                               if (cell["x"], cell["y"]) not in ((68, 42), (69, 42))]
        document["terrain"].extend([
            {"x": 68, "y": 42, "type": "soil"},
            {"x": 69, "y": 42, "type": "soil"},
        ])
        room = self.room
        with connect(f"ws://127.0.0.1:{self.port}/ws/{room}?user_id=soil-test", proxy=None) as player:
            player.recv(timeout=3)
            status, saved = self.save(before, document)
            self.assertEqual(status, 200)
            self.assertEqual(self.receive_map(player)["map"], saved["map"])
            for action, x in (("seed", 68), ("water", 68), ("hoe", 69), ("hoe", 69)):
                player.send(json.dumps({"type": "plot", "action": action, "x": x, "y": 42}))
                for _ in range(10):
                    message = json.loads(player.recv(timeout=3))
                    if message["type"] == "action_result":
                        self.fail(message)
                    if message["type"] == "plot":
                        break
                else:
                    self.fail("Soil action was not broadcast")
                self.assertTrue(message["plot"]["tilled"])
                if action == "seed":
                    self.assertEqual(message["plot"]["seed"], "turnip")
                if action == "water":
                    self.assertTrue(message["plot"]["watered"])
                    self.assertIn("maturesAt", message["plot"])
        self.assertEqual(self.api()[1], saved)

    def test_terrain_changes_protect_crops_and_clear_empty_runtime_tiles(self):
        before = self.api()[1]
        document = copy.deepcopy(before["map"])
        document["terrain"] = [cell for cell in document["terrain"]
                               if (cell["x"], cell["y"]) not in ((65, 44), (66, 44))]
        status, saved = self.save(before, document)
        self.assertEqual(status, 200)
        room = self.room
        with connect(f"ws://127.0.0.1:{self.port}/ws/{room}?user_id=terrain-test", proxy=None) as player:
            player.recv(timeout=3)

            def action(name, x):
                player.send(json.dumps({"type": "plot", "action": name, "x": x, "y": 44}))
                for _ in range(20):
                    message = json.loads(player.recv(timeout=3))
                    if message["type"] in ("plot", "action_result"):
                        return message
                self.fail("Missing action response")

            self.assertEqual(action("hoe", 65)["type"], "plot")
            self.assertEqual(action("seed", 65)["type"], "plot")
            self.assertEqual(action("hoe", 66)["type"], "plot")
            self.assertEqual(action("water", 66)["type"], "plot")
            blocked = copy.deepcopy(document)
            blocked["terrain"].append({"x": 65, "y": 44, "type": "water"})
            status, error = self.save(saved, blocked)
            self.assertEqual(status, 409)
            self.assertIn("65,44", error["detail"])
            self.assertEqual(self.api()[1], saved)
            # Changes elsewhere preserve the crop and clear incompatible temporary soil.
            changed = copy.deepcopy(document)
            changed["terrain"].append({"x": 66, "y": 44, "type": "path"})
            status, updated = self.save(saved, changed)
            self.assertEqual(status, 200)
            self.assertEqual(self.receive_map(player)["map"], changed)
            for _ in range(20):
                event = json.loads(player.recv(timeout=3))
                if event["type"] == "state":
                    break
            else:
                self.fail("Missing reconciled state")
            self.assertEqual(event["plots"]["65,44"]["seed"], "turnip")
            self.assertNotIn("66,44", event["plots"])
            for name in ("hoe", "seed", "water", "harvest"):
                rejected = action(name, 66)
                self.assertEqual(rejected["type"], "action_result")
                self.assertEqual(rejected["status"], 409)
            # Leave no seeded tile behind for later map tests.
            player.send(json.dumps({"type": "reset"}))
            for _ in range(20):
                if json.loads(player.recv(timeout=3))["type"] == "state":
                    break

    def test_saved_map_survives_backend_restart(self):
        before = self.api()[1]
        document = copy.deepcopy(before["map"])
        document["name"] = "重启后保留的农场"
        document["terrain"] = [{"x": 60, "y": 40, "type": "soil"}]
        document["objects"].append({"id": "persistent-test", "type": "tree-apple", "x": 60.5, "y": 40.5})
        status, saved = self.save(before, document)
        self.assertEqual(status, 200)
        self.server.terminate()
        self.server.wait(timeout=5)
        self.start_server()
        self.assertEqual(self.api()[1], saved)


if __name__ == "__main__":
    unittest.main()

"""Real database and sockets: starvation death, persistence, observer sync and admin revival."""
import json
import os
import socket
import subprocess
import sys
import time
import unittest
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from websockets.sync.client import connect
from test_support import PostgresTestDatabase


class LifecycleIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database = PostgresTestDatabase()
        cls.database.env["STARVATION_DEATH_SECONDS"] = "2"
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            cls.port = listener.getsockname()[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.start_server()

    @classmethod
    def start_server(cls):
        cls.server = subprocess.Popen([sys.executable, "-c", f"import main, uvicorn; from functools import partial; from nutrition import OnlineSatiety; original = OnlineSatiety.run; OnlineSatiety.run = lambda self, notify: original(self, notify, interval=.05); uvicorn.run(main.app, host='127.0.0.1', port={cls.port})"], cwd=Path(__file__).resolve().parents[1], env=cls.database.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                with urlopen(cls.base + "/api/health", timeout=1):
                    return
            except (URLError, OSError):
                if cls.server.poll() is not None:
                    break
                time.sleep(.1)
        raise RuntimeError("Lifecycle test server did not start")

    @classmethod
    def tearDownClass(cls):
        cls.server.terminate()
        cls.server.wait(timeout=5)
        cls.database.cleanup()

    def setUp(self):
        self.user = "life-" + uuid.uuid4().hex[:10]
        self.api("POST", "/api/admin/rooms", {"room_id": self.user})
        self.path = f"/api/admin/users/{self.user}/revive"
        self.api("GET", f"/api/me/inventory?user_id={self.user}")
        self.slots = [{"itemId": "bread", "quantity": 2}] + [None] * 23
        with self.database.connection(self.user) as connection:
            connection.execute("UPDATE user_inventories SET body=%s WHERE user_id=%s", (json.dumps(self.slots), self.user))

    def api(self, method, path, body=None):
        if path.startswith(('/api/admin/users', '/api/me')) and 'room_id=' not in path:
            path += ('&' if '?' in path else '?') + 'room_id=' + self.user
        request = Request(self.base + path, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method=method)
        try:
            response = urlopen(request, timeout=5)
        except HTTPError as error:
            response = error
        with response:
            return response.status, json.loads(response.read())

    def open(self, observer=False, room=None):
        ws = connect(f"ws://127.0.0.1:{self.port}/ws/{room or self.user}?user_id={self.user}" + ("&mode=observer" if observer else ""), open_timeout=3)
        self.addCleanup(ws.close)
        welcome = json.loads(ws.recv(timeout=3))
        self.assertEqual(welcome["type"], "welcome")
        self.receive(ws, lambda event: event["type"] == "state")
        return ws, welcome

    def receive(self, ws, predicate):
        for _ in range(100):
            event = json.loads(ws.recv(timeout=5))
            if predicate(event):
                return event
        self.fail("Expected socket event was not received")

    def test_online_death_blocks_actions_survives_restart_and_revives_live(self):
        with self.database.connection(self.user) as connection:
            connection.execute("UPDATE user_inventories SET satiety=0, starvation_seconds=1.4 WHERE user_id=%s", (self.user,))
        observer, _ = self.open(observer=True)
        player, welcome = self.open()
        other_room = self.user + "-other"
        self.api("POST", "/api/admin/rooms", {"room_id": other_room})
        other, _ = self.open(room=other_room)
        dead_event = lambda event: event["type"] == "inventory" and event["inventory"]["lifeState"] == "dead"
        dead = self.receive(player, dead_event)["inventory"]
        self.assertEqual(dead["slots"], self.slots)
        self.assertEqual(dead["starvationSeconds"], 2)
        self.assertIsNotNone(dead["diedAt"])
        self.assertEqual(self.receive(observer, dead_event)["inventory"], dead)
        self.assertEqual(self.api("GET", f"/api/me/inventory?user_id={self.user}&room_id={other_room}")[1]["lifeState"], "alive")
        for action in ({"type": "move", "x": 400, "y": 300}, {"type": "eat", "item_id": "bread"}, {"type": "plot", "action": "hoe", "x": 68, "y": 44}, {"type": "machine", "action": "start", "machine_id": "test", "job_id": "test"}, {"type": "reset"}, {"type": "inventory", "action": "sort"}):
            player.send(json.dumps(action))
            self.assertEqual(self.receive(player, lambda event: event["type"] == "action_result")["status"], 409)
            self.assertEqual(self.api("POST", f"/api/me/actions?user_id={self.user}&room_id={self.user}", action)[0], 409)
        status, users = self.api("GET", "/api/admin/users")
        self.assertEqual(next(user for user in users if user["user_id"] == self.user)["lifeState"], "dead")
        type(self).server.terminate()
        type(self).server.wait(timeout=5)
        type(self).start_server()
        player, restored = self.open()
        self.assertEqual(restored["inventory"]["diedAt"], dead["diedAt"])
        self.assertTrue(restored["player"]["dead"])
        observer, _ = self.open(observer=True)
        status, revived = self.api("POST", self.path)
        self.assertEqual(status, 200)
        self.assertEqual((revived["inventory"]["lifeState"], revived["inventory"]["satiety"], revived["inventory"]["starvationSeconds"]), ("alive", 100, 0))
        self.assertEqual(revived["inventory"]["slots"], self.slots)
        alive_event = lambda event: event["type"] == "inventory" and event["inventory"]["lifeState"] == "alive"
        self.receive(player, alive_event)
        self.receive(observer, alive_event)
        player.send(json.dumps({"type": "move", "x": 300, "y": 240, "moving": False}))
        moved = self.receive(player, lambda event: event["type"] == "player")
        self.assertFalse(moved["player"]["dead"])
        self.assertEqual(self.api("POST", self.path)[0], 409)
        self.assertEqual(self.api("POST", "/api/admin/users/missing-life-user/revive")[0], 404)

    def test_offline_and_observer_only_do_not_starve_and_eating_resets_hunger(self):
        with self.database.connection(self.user) as connection:
            connection.execute("UPDATE user_inventories SET satiety=0, starvation_seconds=.25 WHERE user_id=%s", (self.user,))
        observer, welcome = self.open(observer=True)
        time.sleep(.2)
        inventory = self.api("GET", f"/api/me/inventory?user_id={self.user}")[1]
        self.assertEqual(inventory["starvationSeconds"], .25)
        self.assertEqual(inventory["lifeState"], "alive")
        self.assertEqual(self.api("POST", self.path)[0], 409)
        player, _ = self.open()
        player.send(json.dumps({"type": "eat", "item_id": "bread"}))
        event = self.receive(player, lambda event: event["type"] == "inventory" and event["inventory"]["satiety"] == 35)
        self.assertEqual(event["inventory"]["starvationSeconds"], 0)
        self.assertEqual(event["inventory"]["slots"][0]["quantity"], 1)
        player.close()
        time.sleep(.2)
        inventory = self.api("GET", f"/api/me/inventory?user_id={self.user}")[1]
        self.assertEqual((inventory["lifeState"], inventory["satiety"]), ("alive", 35))


    def test_reviving_disabled_character_keeps_account_disabled(self):
        with self.database.connection(self.user) as connection:
            connection.execute("UPDATE user_inventories SET dead=TRUE, satiety=0, starvation_seconds=2 WHERE user_id=%s", (self.user,))
            connection.execute("UPDATE users SET active=FALSE WHERE user_id=%s", (self.user,))
        self.assertEqual(self.api("POST", self.path)[0], 200)
        users = self.api("GET", "/api/admin/users")[1]
        user = next(user for user in users if user["user_id"] == self.user)
        self.assertEqual(user["lifeState"], "alive")
        self.assertFalse(user["active"])
        self.assertEqual(self.api("POST", f"/api/me/actions?user_id={self.user}", {"type": "move", "x": 300, "y": 240})[0], 403)

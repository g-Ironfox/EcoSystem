"""Integration checks against a real isolated HTTP/WebSocket server.

Run from webui: python -m unittest discover -s tests -v
"""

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

from websockets.exceptions import ConnectionClosed
from websockets.sync.client import connect
from test_support import PostgresTestDatabase


class UserIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database = PostgresTestDatabase()
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            cls.port = listener.getsockname()[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        env = cls.database.env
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
        cls.database.cleanup()
        raise RuntimeError("Test API did not start")

    @classmethod
    def tearDownClass(cls):
        cls.server.terminate()
        cls.server.wait(timeout=5)
        cls.database.cleanup()

    def setUp(self):
        self.api("POST", "/api/admin/rooms", {"room_id": "test"})
        self.user_id = f"test-{uuid.uuid4().hex[:10]}"

    def api(self, method="GET", path="/api/admin/users", data=None):
        if path.startswith(('/api/admin/users', '/api/me')) and 'room_id=' not in path:
            path += ('&' if '?' in path else '?') + 'room_id=test'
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

    def observer_socket(self, user_id=None):
        return connect(f"ws://127.0.0.1:{self.port}/ws/test?user_id={user_id or self.user_id}&mode=observer", open_timeout=3)

    def current(self):
        return next(user for user in self.api()[1] if user["user_id"] == self.user_id)

    def test_room_game_settings_validate_persist_and_apply(self):
        path = '/api/admin/settings?room_id=test'
        status, before = self.api(path=path)
        self.assertEqual(status, 200)
        self.assertEqual(self.api(path='/api/admin/settings')[0], 422)
        self.assertEqual(self.api('PUT', path, {**before, 'growth_seconds': 0})[0], 422)
        self.assertEqual(self.api('PUT', path, {**before, 'growth_seconds': 2.5})[0], 422)
        self.assertEqual(self.api('PUT', path, {**before, 'task_costs': {'hoe': -1}})[0], 422)
        self.assertEqual(self.api('PUT', path, {**before, 'task_costs': {'walk': 1}})[0], 422)
        updated = {**before, 'growth_seconds': 12, 'starvation_seconds': 120, 'thresher_seconds': 25,
                   'online_satiety_per_minute': 2,
                   'task_costs': {**before['task_costs'], 'hoe': 4, 'seed': 6, 'water': 7}}
        try:
            with self.socket() as ws:
                self.assertEqual(self.receive_type(ws, 'welcome')['settings'], before)
                self.assertEqual(self.api('PUT', path, updated), (200, updated))
                self.assertEqual(self.receive_type(ws, 'settings')['settings'], updated)
                self.assertEqual(self.api(path=path), (200, updated))
                self.assertEqual(self.api(path='/api/admin/settings?room_id=meadow'), (200, before))
                self.assertEqual(self.api_as('GET', '/api/me/inventory')[1]['starvationLimitSeconds'], 120)
                for action in ('hoe', 'seed', 'water'):
                    ws.send(json.dumps({'type': 'plot', 'action': action, 'x': 70, 'y': 46}))
                    plot = self.receive_type(ws, 'plot')['plot']
                ws.send(json.dumps({'type': 'plot', 'action': 'seed', 'x': 70, 'y': 46}))
                self.assertEqual(self.receive_type(ws, 'action_result')['status'], 409)
                self.assertEqual(self.api_as('GET', '/api/me/inventory')[1]['satiety'], 83)
                self.assertAlmostEqual(plot['maturesAt'] / 1000 - time.time(), 12, delta=2)
            self.assertEqual(self.api('POST', '/api/admin/rooms/test/disable')[0], 200)
            self.assertEqual(self.api('POST', '/api/admin/rooms/test/enable')[0], 200)
            self.assertEqual(self.api(path=path), (200, updated))
        finally:
            self.api('PUT', path, before)
            self.api_as('POST', '/api/me/actions', {'type': 'reset'})

    def test_world_management_and_save_isolation(self):
        a = "a-" + self.user_id
        b = "b-" + self.user_id
        for room in (a, b):
            self.assertEqual(self.api("POST", "/api/admin/rooms", {"room_id": room})[0], 201)
        self.assertEqual(self.api(path="/api/map")[0], 422)
        self.assertEqual(self.api(path="/api/map?room_id=missing-world")[0], 404)
        _, original = self.api(path=f"/api/map?room_id={a}")
        _, untouched = self.api(path=f"/api/map?room_id={b}")
        document = {**original["map"], "name": "World A"}
        self.assertEqual(self.api("PUT", f"/api/admin/map?room_id={a}",
                                  {"map": document, "expectedRevision": original["revision"]})[0], 200)
        self.assertEqual(self.api(path=f"/api/map?room_id={b}")[1], untouched)
        with connect(f"ws://127.0.0.1:{self.port}/ws/{a}?user_id={self.user_id}") as player:
            self.assertEqual(self.receive_type(player, "welcome")["roomId"], a)
            player.send(json.dumps({"type": "plot", "action": "hoe", "x": 70, "y": 46}))
            self.receive_type(player, "plot")
            self.assertEqual(self.api("POST", f"/api/admin/rooms/{a}/reset")[0], 409)
            self.assertEqual(self.api("POST", f"/api/admin/rooms/{a}/disable")[0], 200)
            self.assertEqual(self.receive_type(player, "error")["message"], "Room disabled")
        self.assertEqual(self.api(path=f"/api/rooms/{a}")[0], 403)
        self.assertEqual(self.api("POST", f"/api/admin/rooms/{a}/enable")[0], 200)
        self.assertIn("70,46", self.api(path=f"/api/rooms/{a}")[1]["plots"])
        self.assertFalse(self.api(path=f"/api/rooms/{b}")[1]["plots"])
        for action in ("disable", "reset", "enable"):
            self.assertEqual(self.api("POST", f"/api/admin/rooms/{a}/{action}")[0], 200)
        self.assertFalse(self.api(path=f"/api/rooms/{a}")[1]["plots"])
        self.assertEqual(self.api(path=f"/api/map?room_id={b}")[1], untouched)
        for action in ("disable", "delete"):
            self.assertEqual(self.api("POST", f"/api/admin/rooms/{a}/{action}")[0], 200)
        self.assertEqual(self.api(path=f"/api/rooms/{a}")[0], 404)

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
        self.api("POST", "/api/admin/rooms", {"room_id": room})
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
        self.api("POST", "/api/admin/rooms", {"room_id": room})
        with connect(f"ws://127.0.0.1:{self.port}/ws/{room}?user_id=xinghe", open_timeout=3) as npc:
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


    def api_as(self, method, path, data=None, user_id=None):
        if path.startswith(('/api/admin/users', '/api/me')) and 'room_id=' not in path:
            path += ('&' if '?' in path else '?') + 'room_id=test'
        request = Request(self.base + path, data=None if data is None else json.dumps(data).encode(),
                          headers={"Content-Type": "application/json", "X-User-Id": user_id or self.user_id}, method=method)
        try:
            response = urlopen(request, timeout=5)
        except HTTPError as error:
            response = error
        with response:
            return response.status, json.loads(response.read())

    def receive_type(self, client, kind):
        for _ in range(30):
            event = json.loads(client.recv(timeout=3))
            if event["type"] == kind:
                return event
        self.fail("Missing event " + kind)

    def test_all_profiles_have_persistent_interchangeable_skins(self):
        skins = self.api(path="/api/skins")[1]
        self.assertEqual(len(skins), 16)
        self.assertEqual(self.api_as("GET", "/api/me")[1]["skin_id"], "farmer-0")
        path = f"/api/admin/users/{self.user_id}"
        self.assertEqual(self.api("PATCH", path, {"skin_id": "resident-xinghe"})[0], 200)
        with self.socket() as player:
            welcome = json.loads(player.recv(timeout=3))
            self.assertEqual(welcome["player"]["skinId"], "resident-xinghe")
            self.assertNotIn("kind", welcome["player"])
            self.assertIsNotNone(welcome["inventory"])
            self.receive_type(player, "state")
            self.assertEqual(self.api_as("PATCH", "/api/me", {"skin_id": "farmer-2"})[0], 200)
            state = self.receive_type(player, "state")
            self.assertEqual(state["players"][self.user_id]["skinId"], "farmer-2")
        self.assertEqual(self.api_as("PATCH", "/api/me", {"skin_id": "missing"})[0], 400)
        self.assertEqual(self.api_as("PATCH", "/api/me", {"active": False})[0], 422)
        self.assertEqual(self.api_as("GET", "/api/me", user_id="xinghe")[1]["skin_id"], "resident-xinghe")
        # The same public profile API can change an automated resident's appearance.
        self.assertEqual(self.api_as("PATCH", "/api/me", {"skin_id": "farmer-1"}, "xinghe")[0], 200)
        self.assertEqual(self.api_as("PATCH", "/api/me", {"skin_id": "resident-xinghe"}, "xinghe")[0], 200)

    def test_http_and_websocket_share_actions_inventory_and_disabled_checks(self):
        with self.socket() as player:
            welcome = json.loads(player.recv(timeout=3))
            self.receive_type(player, "state")
            status, result = self.api_as("POST", "/api/me/actions?room_id=test", {"type": "move", "x": 400, "y": 300})
            self.assertEqual(status, 200)
            self.assertEqual(result["player"]["id"], welcome["playerId"])
            self.assertEqual(self.receive_type(player, "player")["player"]["x"], 400)
            for action in ("hoe", "seed"):
                status, result = self.api_as("POST", "/api/me/actions?room_id=test", {"type": "plot", "action": action, "x": 20, "y": 20})
                self.assertEqual(status, 200)
                self.receive_type(player, "plot")
            inventory = self.receive_type(player, "inventory")["inventory"]
            self.assertEqual(next(s["quantity"] for s in inventory["slots"] if s and s["itemId"] == "turnip_seed"), 11)
            self.assertEqual(self.api_as("GET", "/api/me/inventory")[1], inventory)
            self.assertEqual(self.api_as("POST", "/api/me/actions?room_id=test", {"type": "plot", "action": "seed", "x": 20, "y": 20})[0], 409)
            self.assertEqual(self.api_as("POST", "/api/me/actions", {"type": "move", "x": float("nan")})[0], 400)
            self.assertEqual(self.api_as("POST", "/api/me/actions", {"type": "inventory", "action": "sort", "quantity": 999})[0], 422)
            self.assertEqual(self.api_as("POST", "/api/me/actions", {"type": "plot", "action": "hoe", "x": 2.5, "y": 3})[0], 400)
        self.api("PATCH", f"/api/admin/users/{self.user_id}", {"active": False})
        for path in ("/api/me", "/api/me/inventory"):
            self.assertEqual(self.api_as("GET", path)[0], 403)
        self.assertEqual(self.api_as("POST", "/api/me/actions", {"type": "reset"})[0], 403)

    def test_duplicate_connection_is_rejected_and_identity_can_reconnect_after_disconnect(self):
        with self.socket() as first:
            welcome = json.loads(first.recv(timeout=3))
            self.receive_type(first, "state")
            with self.socket() as second:
                rejection = json.loads(second.recv(timeout=3))
                self.assertEqual(rejection, {"type": "error", "message": "User already connected"})
                with self.assertRaises(ConnectionClosed) as closed:
                    second.recv(timeout=3)
                self.assertEqual(closed.exception.rcvd.code, 1008)
            # The rejected attempt does not affect the existing connection.
            first.send(json.dumps({"type": "move", "x": 450, "y": 320}))
            self.assertEqual(self.receive_type(first, "player")["player"]["x"], 450)
            self.assertTrue(self.current()["online"])
        self.assertFalse(self.current()["online"])
        with self.socket() as returning:
            self.assertEqual(json.loads(returning.recv(timeout=3))["playerId"], welcome["playerId"])

    def test_observers_can_watch_offline_position_without_creating_or_controlling_actor(self):
        with self.socket() as player:
            json.loads(player.recv(timeout=3))
            self.receive_type(player, "state")
            with self.observer_socket() as live_observer:
                live_welcome = json.loads(live_observer.recv(timeout=3))
                self.assertEqual(live_welcome["mode"], "observer")
                live_observer.send(json.dumps({"type": "move", "x": 900, "y": 900}))
                player.send(json.dumps({"type": "move", "x": 500, "y": 400, "facing": "left"}))
                self.assertEqual(self.receive_type(player, "player")["player"]["x"], 500)
                observed = self.receive_type(live_observer, "player")["player"]
                self.assertEqual((observed["x"], observed["y"]), (500, 400))

        self.assertFalse(self.current()["online"])
        with self.observer_socket() as first, self.observer_socket() as second, self.observer_socket() as third:
            for observer in (first, second, third):
                welcome = json.loads(observer.recv(timeout=3))
                self.assertEqual(welcome["mode"], "observer")
                self.assertEqual((welcome["player"]["x"], welcome["player"]["y"], welcome["player"]["facing"]), (500, 400, "left"))
                self.assertIsNotNone(welcome["inventory"])
            first.send(json.dumps({"type": "move", "x": 900, "y": 900}))
            self.assertEqual(self.api(path="/api/rooms/test")[1]["players"], {})
            self.assertFalse(self.current()["online"])

    def test_observer_connection_rejects_every_mutation_even_with_forged_identity(self):
        with self.socket() as controller:
            self.receive_type(controller, "welcome")
            self.receive_type(controller, "state")
            controller.send(json.dumps({"type": "move", "x": 510, "y": 410, "facing": "left"}))
            self.receive_type(controller, "player")
            controller.send(json.dumps({"type": "reset"}))
            self.receive_type(controller, "state")
            controller.send(json.dumps({"type": "plot", "action": "hoe", "x": 20, "y": 20}))
            self.receive_type(controller, "plot")
            before_inventory = self.api_as("GET", "/api/me/inventory")[1]
            with self.observer_socket() as observer:
                self.receive_type(observer, "welcome")
                self.receive_type(observer, "state")
                for action in (
                    {"type": "move", "x": 900, "y": 900},
                    {"type": "plot", "action": "seed", "x": 20, "y": 20},
                    {"type": "inventory", "action": "sort"},
                    {"type": "reset"}, {"type": "leave"},
                ):
                    observer.send(json.dumps(action))
                    rejection = self.receive_type(observer, "action_result")
                    self.assertEqual((rejection["status"], rejection["message"]), (403, "Observer is read-only"))
                # A message cannot upgrade the role established by this WebSocket handshake.
                observer.send(json.dumps({"type": "move", "x": 900, "y": 900,
                                          "mode": "player", "user_id": self.user_id}))
                controller.send(json.dumps({"type": "move", "x": 511, "y": 410}))
                self.assertEqual(self.receive_type(observer, "player")["player"]["x"], 511)
                room = self.api(path="/api/rooms/test")[1]
                self.assertEqual(room["players"][self.user_id]["x"], 511)
                self.assertIn("20,20", room["plots"])
                self.assertFalse(room["plots"]["20,20"].get("seed"))
                self.assertEqual(self.api_as("GET", "/api/me/inventory")[1], before_inventory)

    def test_background_flush_persists_last_http_movement_without_another_action(self):
        room_id = "tail-" + self.user_id
        self.api("POST", "/api/admin/rooms", {"room_id": room_id})
        for x in (300, 301, 302):
            self.assertEqual(self.api_as("POST", f"/api/me/actions?room_id={room_id}",
                                       {"type": "move", "x": x, "y": 350, "facing": "right"})[0], 200)
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            with self.database.connection(room_id) as connection:
                row = connection.execute("SELECT x, y, facing FROM player_positions WHERE room_id = %s AND user_id = %s",
                                         (room_id, self.user_id)).fetchone()
            if row and row["x"] == 302:
                break
            time.sleep(0.05)
        self.assertIsNotNone(row)
        self.assertEqual((row["x"], row["y"], row["facing"]), (302, 350, "right"))
        self.api_as("POST", f"/api/me/actions?room_id={room_id}", {"type": "leave"})

    def test_http_actor_can_leave_without_leaking_a_room_entity(self):
        room = "api-" + self.user_id
        self.api("POST", "/api/admin/rooms", {"room_id": room})
        self.assertEqual(self.api_as("POST", f"/api/me/actions?room_id={room}", {"type": "move", "x": 200, "y": 200})[0], 200)
        self.assertIn(self.user_id, self.api(path=f"/api/rooms/{room}")[1]["players"])
        self.assertEqual(self.api_as("POST", f"/api/me/actions?room_id={room}", {"type": "leave"})[0], 200)
        self.assertEqual(self.api(path=f"/api/rooms/{room}")[1]["players"], {})


if __name__ == "__main__":
    unittest.main()

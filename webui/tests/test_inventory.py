"""Inventory invariants plus real HTTP/WebSocket persistence and gameplay."""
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

from inventory import CAPACITY, InventoryError, change_item, sort_slots, starter_slots, STARTER_TOOLS, grant_legacy_tools, require_plot_item, transfer_stack, STORAGE_CAPACITY


def count(slots, item_id):
    return sum(slot["quantity"] for slot in slots if slot and slot["itemId"] == item_id)


class InventoryRulesTests(unittest.TestCase):
    def test_stack_split_merge_and_atomic_capacity_failure(self):
        slots = change_item([None] * CAPACITY, "turnip", 100)
        self.assertEqual([slot["quantity"] for slot in slots if slot], [99, 1])
        slots = change_item(slots, "turnip", -99)
        self.assertIsNone(slots[0])
        self.assertEqual(count(slots, "turnip"), 1)
        self.assertEqual(sort_slots(slots)[0], {"itemId": "turnip", "quantity": 1})
        full = [{"itemId": "wood", "quantity": 99} for _ in range(CAPACITY)]
        before = json.dumps(full)
        with self.assertRaises(InventoryError):
            change_item(full, "turnip", 1)
        self.assertEqual(json.dumps(full), before)
        full[0]["quantity"] = 98
        with self.assertRaises(InventoryError):
            change_item(full, "wood", 2)
        self.assertEqual(full[0]["quantity"], 98)

    def test_exhausted_seeds_free_slot_and_cannot_underflow(self):
        slots = starter_slots()
        empty = change_item(slots, "turnip_seed", -12)
        self.assertIsNone(empty[0])
        with self.assertRaises(InventoryError):
            change_item(empty, "turnip_seed", -1)
        self.assertEqual(count(slots, "turnip_seed"), 12)
        for item, delta in (("unknown", 1), ("wood", True), ("wood", 0), ("wood", 1.5)):
            with self.assertRaises(InventoryError):
                change_item(slots, item, delta)

    def test_sort_merges_stacks_and_preserves_totals(self):
        slots = [None, {"itemId": "wood", "quantity": 50}, {"itemId": "wood", "quantity": 60}, {"itemId": "turnip_seed", "quantity": 1}] + [None] * 20
        sorted_slots = sort_slots(slots)
        self.assertEqual(len(sorted_slots), CAPACITY)
        self.assertEqual([s["quantity"] for s in sorted_slots if s], [1, 99, 11])
        self.assertEqual(count(sorted_slots, "wood"), 110)
        self.assertIsNone(slots[0])

    def test_transfer_moves_only_clicked_stack_and_preserves_other_stacks(self):
        source = [{"itemId": "wheat", "quantity": 99}, None, {"itemId": "wheat", "quantity": 17}]
        before = json.dumps(source)
        remaining, destination = transfer_stack(source, [None] * CAPACITY, 2, "wheat", 17)
        self.assertEqual(remaining, [source[0], None, None])
        self.assertEqual(count(destination, "wheat"), 17)
        self.assertEqual(json.dumps(source), before)
        # A chest holding more than an entire backpack still permits one stack.
        huge = [{"itemId": "wheat", "quantity": 99} for _ in range(STORAGE_CAPACITY)]
        remaining, destination = transfer_stack(huge, [None] * CAPACITY, 100, "wheat", 99)
        self.assertIsNone(remaining[100])
        self.assertEqual(count(destination, "wheat"), 99)
        self.assertEqual(count(remaining, "wheat") + count(destination, "wheat"), count(huge, "wheat"))

    def test_transfer_rejects_stale_slots_invalid_input_and_full_destination_atomically(self):
        source = [{"itemId": "wheat", "quantity": 40}, None, {"itemId": "wheat", "quantity": 9}]
        destination = [{"itemId": "wood", "quantity": 99}] * CAPACITY
        before = json.dumps([source, destination])
        for index, item, quantity in [(0, "wheat", 40), (1, "wheat", 40), (0, "stone", 40),
                                      (0, "wheat", 39), (3, "wheat", 40), (-1, "wheat", 40),
                                      (True, "wheat", 40), (0, "wheat", True), (0, "wheat", 100),
                                      (None, "wheat", 40)]:
            with self.assertRaises(InventoryError):
                transfer_stack(source, destination, index, item, quantity)
            self.assertEqual(json.dumps([source, destination]), before)

    def test_equipment_is_inventory_and_legacy_grants_are_atomic(self):
        slots = starter_slots()
        for item_id, action in [("hoe", "hoe"), ("water", "water"), ("scythe", "harvest")]:
            self.assertEqual(count(slots, item_id), 1)
            require_plot_item(slots, item_id, action)
            with self.assertRaises(InventoryError):
                require_plot_item(change_item(slots, item_id, -1), item_id, action)
        with self.assertRaises(InventoryError):
            require_plot_item(slots, "wood", "hoe")
        self.assertEqual(sort_slots(slots), sort_slots(sort_slots(slots)))
        full = [{"itemId": "wood", "quantity": 99} for _ in range(CAPACITY)]
        upgraded, pending = grant_legacy_tools(full)
        self.assertEqual(upgraded, full)
        self.assertEqual(pending, list(STARTER_TOOLS))
        full[-3:] = [None] * 3
        upgraded, pending = grant_legacy_tools(full)
        self.assertEqual(pending, [])
        self.assertEqual(count(upgraded, "wood"), 99 * 21)
        for item_id in STARTER_TOOLS:
            self.assertEqual(count(upgraded, item_id), 1)
        self.assertEqual(grant_legacy_tools(upgraded), (upgraded, []))


class InventoryIntegrationTests(unittest.TestCase):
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
        # Only the isolated test process grows crops faster; production stays 60s.
        cls.server = subprocess.Popen(
            [sys.executable, "-c", f"import main, machines, uvicorn; main.GROWTH_SECONDS = 1; [definition.update(durationMs=1000) for definition in machines.RULES.values() if isinstance(definition, dict)]; uvicorn.run(main.app, host='127.0.0.1', port={cls.port})"],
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
        raise RuntimeError("Inventory test server did not start")

    @classmethod
    def tearDownClass(cls):
        cls.server.terminate()
        cls.server.wait(timeout=5)
        cls.database.cleanup()

    def setUp(self):
        self.user = "bag-" + uuid.uuid4().hex[:10]
        self.room = self.user

    def open_player(self, user=None, room=None):
        request = Request(self.base + '/api/admin/rooms', method='POST', headers={'Content-Type': 'application/json'}, data=json.dumps({'room_id': room or self.room}).encode())
        try:
            with urlopen(request, timeout=3):
                pass
        except HTTPError as error:
            if error.code != 409:
                raise
        ws = connect(f"ws://127.0.0.1:{self.port}/ws/{room or self.room}?user_id={user or self.user}", open_timeout=3)
        welcome = json.loads(ws.recv(timeout=3))
        self.assertEqual(welcome["type"], "welcome")
        self.receive(ws, "state")
        return ws, welcome

    def receive(self, ws, kind):
        for _ in range(50):
            event = json.loads(ws.recv(timeout=3))
            if event["type"] == kind:
                return event
        self.fail(f"Missing {kind} event")

    def action(self, ws, action, x=68, y=44, expected="plot"):
        ws.send(json.dumps({"type": "plot", "action": action, "x": x, "y": y}))
        return self.receive(ws, expected)

    def replace_slots(self, slots):
        with self.database.connection(self.room) as connection:
            connection.execute("UPDATE user_inventories SET body = %s WHERE user_id = %s", (json.dumps(slots), self.user))

    def test_storage_stack_transfer_sync_stale_rejection_and_persistence(self):
        ws, welcome = self.open_player()
        other, _ = self.open_player(user="storage-" + self.user)
        with ws, other:
            crate = next(obj for obj in welcome["map"]["objects"] if obj["type"] == "crate")
            ws.send(json.dumps({"type": "move", "x": crate["x"] * 32, "y": crate["y"] * 32, "moving": False}))
            self.replace_slots([{"itemId": "wheat", "quantity": 7}, {"itemId": "wheat", "quantity": 13}] + [None] * (CAPACITY - 2))
            huge = [{"itemId": "wheat", "quantity": 99} for _ in range(40)] + [None] * (STORAGE_CAPACITY - 40)
            with self.database.connection(self.room) as connection:
                connection.execute("UPDATE game_storage SET body = %s WHERE storage_id = 'main'", (json.dumps(huge),))
            def transfer(action, index, quantity):
                ws.send(json.dumps({"type": "storage", "action": action, "slot_index": index, "item_id": "wheat", "quantity": quantity}))
                return self.receive(ws, "inventory")["inventory"]
            inventory = transfer("deposit", 1, 13)
            self.assertEqual(count(inventory["slots"], "wheat"), 7)
            self.assertEqual(inventory["slots"][0]["quantity"], 7)
            self.assertIsNone(inventory["slots"][1])
            self.assertEqual(count(inventory["storage"]["slots"], "wheat"), 3973)
            self.assertEqual(count(self.receive(other, "storage")["storage"]["slots"], "wheat"), 3973)
            # Select a deep chest slot, not the first stack with the same item ID.
            inventory = transfer("withdraw", 30, 99)
            self.assertIsNone(inventory["storage"]["slots"][30])
            self.assertEqual(count(inventory["slots"], "wheat"), 106)
            stale = transfer("withdraw", 30, 99)
            self.assertEqual(stale, inventory)
            self.assertIn("已变化", self.receive(ws, "action_result")["message"])
            with self.database.connection(self.room) as connection:
                saved = connection.execute("SELECT body FROM game_storage WHERE storage_id = 'main'").fetchone()
                self.assertEqual(json.loads(saved["body"]), inventory["storage"]["slots"])
                connection.execute("UPDATE game_storage SET body = %s WHERE storage_id = 'main'", (json.dumps([None] * STORAGE_CAPACITY),))

    def test_bulk_storage_keeps_tools_and_skips_only_stacks_that_do_not_fit(self):
        ws, welcome = self.open_player()
        with ws:
            crate = next(obj for obj in welcome["map"]["objects"] if obj["type"] == "crate")
            ws.send(json.dumps({"type": "move", "x": crate["x"] * 32, "y": crate["y"] * 32, "moving": False}))
            slots = [{"itemId": "wheat", "quantity": 99}, {"itemId": "wheat", "quantity": 1},
                     {"itemId": "hoe", "quantity": 1}, {"itemId": "wheat_seed", "quantity": 6}] + [None] * (CAPACITY - 4)
            self.replace_slots(slots)
            storage = [{"itemId": "stone", "quantity": 99}] * (STORAGE_CAPACITY - 1) + [{"itemId": "wheat", "quantity": 98}]
            with self.database.connection(self.room) as connection:
                connection.execute("UPDATE game_storage SET body = %s WHERE storage_id = 'main'", (json.dumps(storage),))
            ws.send(json.dumps({"type": "storage", "action": "deposit_all"}))
            inventory = self.receive(ws, "inventory")["inventory"]
            self.assertEqual(inventory["slots"][0], slots[0])
            self.assertIsNone(inventory["slots"][1])
            self.assertEqual(inventory["slots"][2:4], slots[2:4])
            self.assertEqual(inventory["storage"]["slots"][-1]["quantity"], 99)
            # Single-stack failure must leave both persisted containers unchanged.
            ws.send(json.dumps({"type": "storage", "action": "deposit", "slot_index": 0, "item_id": "wheat", "quantity": 99}))
            self.assertEqual(self.receive(ws, "inventory")["inventory"], inventory)
            self.assertIn("已满", self.receive(ws, "action_result")["message"])
            with self.database.connection(self.room) as connection:
                connection.execute("UPDATE game_storage SET body = %s WHERE storage_id = 'main'", (json.dumps([None] * STORAGE_CAPACITY),))

    def test_thresher_hold_cancel_complete_and_persist(self):
        ws, welcome = self.open_player()
        machine = next(obj for obj in welcome["map"]["objects"] if obj["type"] == "thresher")
        slots = [{"itemId": "wheat", "quantity": 2}] + [None] * (CAPACITY - 1)
        with ws:
            self.replace_slots(slots)
            ws.send(json.dumps({"type": "move", "x": machine["x"] * 32, "y": machine["y"] * 32 + 16, "moving": False}))
            self.receive(ws, "player")
            def machine_action(action, job="batch"):
                ws.send(json.dumps({"type": "machine", "action": action, "machine_id": machine["id"], "job_id": job}))
                return self.receive(ws, "machine")
            self.assertEqual(machine_action("start")["state"], "working")
            self.assertEqual(machine_action("hold")["state"], "working")
            self.assertEqual(machine_action("cancel")["state"], "cancelled")
            self.assertEqual(machine_action("hold")["state"], "error")
            with self.database.connection(self.room) as connection:
                row = connection.execute("SELECT body FROM user_inventories WHERE user_id = %s", (self.user,)).fetchone()
                self.assertEqual(json.loads(row["body"]), slots)
            self.assertEqual(machine_action("start", "next")["state"], "working")
            result = None
            for _ in range(15):
                time.sleep(.1)
                result = machine_action("hold", "next")
                if result["state"] == "complete":
                    break
            self.assertEqual(result["state"], "complete")
            inventory = self.receive(ws, "inventory")["inventory"]
            self.assertEqual((count(inventory["slots"], "wheat"), count(inventory["slots"], "wheat_seed"), count(inventory["slots"], "straw")), (1, 2, 1))
            self.assertEqual(machine_action("hold", "next")["state"], "error")
        with self.database.connection(self.room) as connection:
            row = connection.execute("SELECT body FROM user_inventories WHERE user_id = %s", (self.user,)).fetchone()
            self.assertEqual(json.loads(row["body"]), inventory["slots"])

    def test_eating_persists_consumes_one_and_updates_observers(self):
        ws, _ = self.open_player()
        observer = connect(f"ws://127.0.0.1:{self.port}/ws/{self.room}?user_id={self.user}&mode=observer", open_timeout=3)
        with ws, observer:
            self.receive(observer, "welcome")
            self.receive(observer, "state")
            self.replace_slots([{"itemId": "bread", "quantity": 2}] + [None] * (CAPACITY - 1))
            with self.database.connection(self.room) as connection:
                connection.execute("UPDATE user_inventories SET satiety = 40 WHERE user_id = %s", (self.user,))
            ws.send(json.dumps({"type": "eat", "item_id": "bread"}))
            inventory = self.receive(ws, "inventory")["inventory"]
            self.assertEqual(inventory["satiety"], 75)
            self.assertEqual(count(inventory["slots"], "bread"), 1)
            self.assertEqual(self.receive(observer, "inventory")["inventory"], inventory)
            observer.send(json.dumps({"type": "eat", "item_id": "bread"}))
            self.assertEqual(self.receive(observer, "action_result")["status"], 403)
        ws, welcome = self.open_player()
        with ws:
            self.assertEqual(welcome["inventory"]["satiety"], 75)
            self.assertEqual(count(welcome["inventory"]["slots"], "bread"), 1)

    def test_eating_rejects_full_stomach_nonfood_and_missing_food_without_mutation(self):
        ws, _ = self.open_player()
        slots = [{"itemId": "bread", "quantity": 1}, {"itemId": "wood", "quantity": 2}] + [None] * (CAPACITY - 2)
        with ws:
            self.replace_slots(slots)
            for item_id in ("bread", "wood", "unknown"):
                ws.send(json.dumps({"type": "eat", "item_id": item_id}))
                self.assertEqual(self.receive(ws, "action_result")["status"], 409)
            with self.database.connection(self.room) as connection:
                row = connection.execute("SELECT body, satiety FROM user_inventories WHERE user_id = %s", (self.user,)).fetchone()
                self.assertEqual(json.loads(row["body"]), slots)
                self.assertEqual(row["satiety"], 100)
                connection.execute("UPDATE user_inventories SET satiety = 80 WHERE user_id = %s", (self.user,))
            ws.send(json.dumps({"type": "eat", "item_id": "bread"}))
            inventory = self.receive(ws, "inventory")["inventory"]
            self.assertEqual(inventory["satiety"], 100)
            self.assertEqual(count(inventory["slots"], "bread"), 0)
            with self.database.connection(self.room) as connection:
                connection.execute("UPDATE user_inventories SET satiety = 10 WHERE user_id = %s", (self.user,))
            ws.send(json.dumps({"type": "eat", "item_id": "bread"}))
            self.assertEqual(self.receive(ws, "action_result")["status"], 409)
            with self.database.connection(self.room) as connection:
                row = connection.execute("SELECT satiety FROM user_inventories WHERE user_id = %s", (self.user,)).fetchone()
                self.assertEqual(row["satiety"], 10)

    def test_partial_online_time_survives_reconnect_and_never_charges_offline_time(self):
        from nutrition import consume_online_time
        from unittest.mock import patch
        ws, _ = self.open_player()
        ws.close()
        # Exercise the production persistence code in this disposable schema.
        from database import world_schema
        with self.database.connection(self.room) as conn:
            schema = conn.execute('SELECT current_schema() AS schema').fetchone()['schema']
        token = world_schema.set(schema)
        try:
            with patch.dict(os.environ, self.database.env):
                consume_online_time({self.user: 30})
                consume_online_time({self.user: 31})
        finally:
            world_schema.reset(token)
        with self.database.connection(self.room) as connection:
            row = connection.execute("SELECT satiety, satiety_seconds FROM user_inventories WHERE user_id = %s", (self.user,)).fetchone()
            self.assertEqual(row["satiety"], 99)
            self.assertLess(row["satiety_seconds"], 3)
        ws, welcome = self.open_player()
        with ws:
            self.assertEqual(welcome["inventory"]["satiety"], 99)

    def test_starter_inventory_persistence_restart_isolation_and_delete(self):
        ws, welcome = self.open_player()
        with ws:
            self.assertEqual(welcome["inventory"]["capacity"], 24)
            self.assertEqual(count(welcome["inventory"]["slots"], "turnip_seed"), 12)
            self.action(ws, "hoe")
            self.action(ws, "seed")
            self.assertEqual(count(self.receive(ws, "inventory")["inventory"]["slots"], "turnip_seed"), 11)
        type(self).server.terminate()
        type(self).server.wait(timeout=5)
        type(self).start_server()
        ws, welcome = self.open_player()
        with ws:
            self.assertEqual(count(welcome["inventory"]["slots"], "turnip_seed"), 11)
        other, welcome = self.open_player(user="other-" + self.user)
        with other:
            self.assertEqual(count(welcome["inventory"]["slots"], "turnip_seed"), 12)
        request = Request(self.base + f"/api/admin/users/{self.user}?room_id={self.room}", method="DELETE")
        with urlopen(request, timeout=3):
            pass
        ws, welcome = self.open_player()
        with ws:
            self.assertEqual(count(welcome["inventory"]["slots"], "turnip_seed"), 12)

    def test_consumption_rejections_and_same_user_tabs_across_rooms(self):
        one, _ = self.open_player()
        two, welcome = self.open_player(room=self.room + "-other")
        self.assertEqual(count(welcome["inventory"]["slots"], "turnip_seed"), 12)
        with one, two:
            self.action(one, "seed", expected="action_result")
            self.action(one, "hoe")
            self.action(one, "seed")
            self.assertEqual(count(self.receive(one, "inventory")["inventory"]["slots"], "turnip_seed"), 11)

            self.assertIn("已经播种", self.action(one, "seed", expected="action_result")["message"])
            self.assertIn("已经种下", self.action(one, "hoe", expected="action_result")["message"])
            self.assertIn("浇水", self.action(one, "harvest", expected="action_result")["message"])
            # Client-provided grant quantities are ignored; sort only rearranges.
            one.send(json.dumps({"type": "inventory", "action": "sort", "itemId": "turnip_seed", "quantity": 999}))
            one.send(json.dumps({"type": "inventory", "action": "sort"}))
            self.assertEqual(count(self.receive(one, "inventory")["inventory"]["slots"], "turnip_seed"), 11)


    def test_seed_exhaustion_does_not_change_plot(self):
        ws, _ = self.open_player()
        with ws:
            self.replace_slots([{ "itemId": item_id, "quantity": 1 } for item_id in STARTER_TOOLS] + [None] * (CAPACITY - 3))
            self.action(ws, "hoe")
            self.assertIn("没有", self.action(ws, "seed", expected="action_result")["message"])
            self.action(ws, "water")
            self.assertNotIn("seed", self.action(ws, "water")["plot"])

    def test_maturity_full_bag_and_single_harvest(self):
        ws, _ = self.open_player()
        with ws:
            self.action(ws, "hoe")
            self.action(ws, "water")
            seeded = self.action(ws, "seed")["plot"]
            self.assertIn("maturesAt", seeded)
            self.receive(ws, "inventory")
            self.assertIn("没成熟", self.action(ws, "harvest", expected="action_result")["message"])
            time.sleep(1.1)
            full = [{"itemId": "scythe", "quantity": 1}] + [{"itemId": "wood", "quantity": 99} for _ in range(CAPACITY - 1)]
            self.replace_slots(full)
            self.assertIn("已满", self.action(ws, "harvest", expected="action_result")["message"])
            full[-1] = None
            self.replace_slots(full)
            harvested = self.action(ws, "harvest")["plot"]
            self.assertTrue(harvested["tilled"])
            self.assertNotIn("seed", harvested)
            self.assertNotIn("maturesAt", harvested)
            self.assertEqual(count(self.receive(ws, "inventory")["inventory"]["slots"], "turnip"), 1)
            self.assertIn("没有", self.action(ws, "harvest", expected="action_result")["message"])

    def test_shared_crop_only_one_player_can_harvest_and_inventory_is_private(self):
        one, _ = self.open_player()
        two, other_welcome = self.open_player(user="other-" + self.user)
        with one, two:
            self.action(one, "hoe")
            self.action(one, "seed")
            self.receive(one, "inventory")
            self.action(one, "water")
            # Other identities receive shared plots, never a private inventory.
            for _ in range(3):
                self.assertEqual(json.loads(two.recv(timeout=3))["type"], "plot")
            time.sleep(1.1)
            self.action(two, "harvest")
            self.assertEqual(count(self.receive(two, "inventory")["inventory"]["slots"], "turnip"), 1)
            self.assertIn("没有", self.action(one, "harvest", expected="action_result")["message"])
            one.send(json.dumps({"type": "inventory", "action": "sort"}))
            self.assertEqual(count(self.receive(one, "inventory")["inventory"]["slots"], "turnip"), 0)
            self.assertEqual(count(other_welcome["inventory"]["slots"], "turnip_seed"), 12)


    def test_legacy_grant_persists_once_and_defers_without_losing_full_bags(self):
        ws, welcome = self.open_player()
        with ws:
            legacy = [{"itemId": "wood", "quantity": 99} for _ in range(CAPACITY)]
            with self.database.connection(self.room) as connection:
                connection.execute("UPDATE user_inventories SET body = %s, starter_tools_granted = FALSE WHERE user_id = %s", (json.dumps(legacy), self.user))
            def inventory():
                with urlopen(self.base + f"/api/me/inventory?user_id={self.user}&room_id={self.room}", timeout=3) as response:
                    return json.load(response)
            pending = inventory()
            self.assertEqual(pending["slots"], legacy)
            self.assertEqual(pending["pendingStarterItems"], list(STARTER_TOOLS))
            legacy[-3:] = [None] * 3
            self.replace_slots(legacy)
            granted = inventory()
            self.assertEqual(granted["pendingStarterItems"], [])
            self.assertEqual(count(granted["slots"], "wood"), 99 * 21)
            self.assertEqual(granted, inventory())
            self.replace_slots(change_item(granted["slots"], "hoe", -1))
            self.assertEqual(count(inventory()["slots"], "hoe"), 0, "a claimed tool is never respawned on read")

    def test_missing_or_mismatched_held_item_cannot_change_plots(self):
        ws, welcome = self.open_player()
        with ws:
            self.replace_slots(change_item(welcome["inventory"]["slots"], "hoe", -1))
            self.assertIn("背包中没有锄头", self.action(ws, "hoe", expected="action_result")["message"])
            ws.send(json.dumps({"type": "plot", "action": "hoe", "item_id": "water", "x": 68, "y": 44}))
            self.assertIn("不能", self.receive(ws, "action_result")["message"])
            self.replace_slots(welcome["inventory"]["slots"])
            self.assertTrue(self.action(ws, "hoe")["plot"]["tilled"])
            with urlopen(self.base + f"/api/me/inventory?user_id={self.user}&room_id={self.room}", timeout=3) as response:
                inventory = json.load(response)
            for item_id in STARTER_TOOLS:
                self.assertEqual(count(inventory["slots"], item_id), 1)

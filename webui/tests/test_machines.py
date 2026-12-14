"""Held timing, complete exchanges and replay/cancellation invariants."""
import asyncio
import copy
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
import main
from inventory import CAPACITY, InventoryError, change_items, inventory_state, starter_slots
from map_data import with_starter_thresher, with_starter_bakery
from machines import DURATION_MS, RECIPE, MachineError, advance_job, machine_recipe, machine_rules, start_job

MACHINE = {"id": "mill", "type": "thresher", "x": 10.5, "y": 8}
DOCUMENT = {"objects": [MACHINE], "terrain": []}
PLAYER = {"id": "farmer", "userId": "farmer", "x": 336, "y": 272, "moving": False}


def quantity(slots, item):
    return sum(slot["quantity"] for slot in slots if slot and slot["itemId"] == item)


class MachineRulesTests(unittest.TestCase):
    def test_only_continuous_server_time_completes_a_job(self):
        job = start_job(DOCUMENT, PLAYER, "mill", "job", "socket", 100)
        for step in range(1, 100):
            self.assertFalse(advance_job(job, DOCUMENT, PLAYER, 100 + step / 10))
        self.assertTrue(advance_job(job, DOCUMENT, PLAYER, 110))
        self.assertEqual(job.elapsed_ms, DURATION_MS)

    def test_timeout_movement_relocation_and_missing_machine_interrupt(self):
        for document, player, now in [
            (DOCUMENT, PLAYER, 101.001),
            (DOCUMENT, {**PLAYER, "x": 337}, 100.2),
            (DOCUMENT, {**PLAYER, "moving": True}, 100.2),
            ({"objects": [{**MACHINE, "x": 11}]}, PLAYER, 100.2),
            ({"objects": []}, PLAYER, 100.2),
        ]:
            with self.subTest(document=document, player=player, now=now):
                job = start_job(DOCUMENT, PLAYER, "mill", "job", "socket", 100)
                with self.assertRaises(MachineError):
                    advance_job(job, document, player, now)
        with self.assertRaises(MachineError):
            start_job(DOCUMENT, {**PLAYER, "x": 100}, "mill", "job", "socket", 100)

    def test_starter_machine_avoids_existing_building_footprints_and_duplicate_ids(self):
        document = {"terrain": [], "objects": [{"id": "starter-thresher", "type": "cottage", "x": 10, "y": 8}]}
        upgraded = with_starter_thresher(document)
        self.assertEqual(len(document["objects"]), 1)
        machine = upgraded["objects"][-1]
        self.assertNotEqual(machine["id"], "starter-thresher")
        self.assertFalse(8 <= machine["x"] - .5 < 12 and 4.25 <= machine["y"] - .5 < 8.25)
        self.assertEqual(with_starter_thresher(upgraded), upgraded)

    def test_exchange_is_atomic_including_second_output_capacity_failure(self):
        full = [{"itemId": "wheat", "quantity": 1}] + [{"itemId": "wood", "quantity": 99} for _ in range(CAPACITY - 1)]
        original = copy.deepcopy(full)
        with self.assertRaises(InventoryError):
            change_items(full, RECIPE)
        self.assertEqual(full, original)
        full[-1] = None
        output = change_items(full, RECIPE)
        self.assertEqual((quantity(output, "wheat"), quantity(output, "wheat_seed"), quantity(output, "straw")), (0, 2, 1))
        self.assertEqual(quantity(full, "wheat"), 1)
        self.assertEqual(len(starter_slots()), CAPACITY)


class MachineActionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.enterContext(main.worlds.bind(main.worlds.Runtime("test", "unused", {})))
        self.now = 100
        self.slots = [{"itemId": "wheat", "quantity": 2}] + [None] * (CAPACITY - 1)
        self.player = copy.deepcopy(PLAYER)
        self.saved = 0
        self.patches = [
            patch.object(main, "rooms", {}),
            patch.object(main, "load_map", return_value={"map": DOCUMENT}),
            patch.object(main, "time", SimpleNamespace(monotonic=lambda: self.now)),
            patch.object(main, "user_inventory", side_effect=self.inventory),
            patch.object(main, "broadcast", new_callable=AsyncMock),
            patch.object(main, "sync_inventory", new_callable=AsyncMock),
        ]
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)

    def inventory(self, user_id, *, changes, preview=False):
        result = change_items(self.slots, changes)
        if not preview:
            self.slots = result
            self.saved += 1
        return inventory_state(result)

    async def action(self, action, job_id="job", source="socket", read_only=False, machine_id="mill"):
        return await main.apply_action("test", self.player, {"type": "machine", "action": action, "machine_id": machine_id, "job_id": job_id}, source, read_only=read_only)

    async def finish(self):
        for step in range(1, 21):
            self.now = 100 + step / 2
            result = await self.action("hold")
        return result

    async def test_incomplete_hold_ack_is_sent_only_to_owner_socket(self):
        await self.action("start")
        socket = AsyncMock()
        main.get_room("test")["player_sockets"]["farmer"] = {socket}
        main.broadcast.reset_mock()
        self.now += .1
        result = await self.action("hold")
        self.assertEqual(result["state"], "working")
        socket.send_text.assert_awaited_once()
        main.broadcast.assert_not_awaited()

    async def test_concurrent_starts_cannot_occupy_one_machine_twice(self):
        player_a = {**self.player, "id": "farmer-a", "userId": "farmer-a"}
        player_b = {**self.player, "id": "farmer-b", "userId": "farmer-b"}

        async def cooperative_run_blocking(function, /, *args, **kwargs):
            # Make both requests yield at each server-side check so this test
            # deterministically exercises the gap that used to be racy.
            await asyncio.sleep(0)
            return function(*args, **kwargs)

        async def start(player, job_id):
            return await main.apply_action(
                "test", player,
                {"type": "machine", "action": "start", "machine_id": "mill", "job_id": job_id},
                f"socket-{player['id']}",
            )

        with patch.object(main, "run_blocking", new=cooperative_run_blocking):
            results = await asyncio.gather(
                start(player_a, "job-a"), start(player_b, "job-b"), return_exceptions=True)

        successes = [result for result in results if isinstance(result, dict)]
        conflicts = [result for result in results if isinstance(result, HTTPException)]
        self.assertEqual(len(successes), 1)
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0].status_code, 409)
        room = main.get_room("test")
        self.assertEqual(len(room["machine_tasks"]), 1)
        self.assertEqual(len(room["machine_jobs"]), 1)
        self.assertEqual(next(iter(room["machine_tasks"].values())).machine_id, "mill")
    async def test_no_early_reward_and_duplicate_completion_cannot_repeat_exchange(self):
        self.assertEqual((await self.action("start"))["state"], "working")
        self.assertEqual(self.saved, 0)
        self.now = 100.2
        self.assertEqual((await self.action("hold"))["state"], "working")
        self.assertEqual(self.saved, 0)
        result = await self.finish()
        self.assertEqual(result["state"], "complete")
        self.assertEqual(self.saved, 1)
        self.assertEqual((quantity(self.slots, "wheat"), quantity(self.slots, "wheat_seed"), quantity(self.slots, "straw")), (1, 2, 1))
        self.assertEqual((await self.action("hold"))["state"], "error")
        self.assertEqual(self.saved, 1)

    async def test_release_timeout_and_read_only_never_consume(self):
        await self.action("start")
        self.assertEqual((await self.action("cancel"))["state"], "cancelled")
        self.assertEqual((await self.action("hold"))["state"], "error")
        await self.action("start", job_id="new")
        self.now += 1.001
        self.assertEqual((await self.action("hold", job_id="new"))["state"], "error")
        with self.assertRaises(HTTPException) as error:
            await self.action("start", read_only=True)
        self.assertEqual(error.exception.status_code, 403)
        self.assertEqual(self.saved, 0)

    async def test_stale_cancel_does_not_cancel_current_job(self):
        await self.action("start")
        await self.action("start", job_id="new")
        await self.action("cancel")
        self.assertEqual(main.get_room("test")["machine_jobs"]["farmer"].job_id, "new")
        await self.action("cancel", job_id="new", source="other-socket")
        self.assertEqual(main.get_room("test")["machine_jobs"]["farmer"].job_id, "new")

    async def test_capacity_failure_at_completion_preserves_input(self):
        await self.action("start")
        self.slots = [{"itemId": "wheat", "quantity": 1}] + [{"itemId": "wood", "quantity": 99} for _ in range(CAPACITY - 1)]
        original = copy.deepcopy(self.slots)
        self.assertEqual((await self.finish())["state"], "error")
        self.assertEqual(self.saved, 0)
        self.assertEqual(self.slots, original)

    async def test_move_cancels_before_any_further_holds(self):
        await self.action("start")
        await main.apply_action("test", self.player, {"type": "move", "x": 337, "y": 272, "moving": True}, "socket")
        self.assertNotIn("farmer", main.get_room("test")["machine_jobs"])
        self.assertEqual((await self.action("hold"))["state"], "error")
        self.assertEqual(self.saved, 0)


    async def test_seed_to_flour_to_dough_to_bread_chain_is_server_timed_and_persisted_once(self):
        self.slots = [{"itemId": "wheat_seed", "quantity": 2}] + [None] * (CAPACITY - 1)
        for machine_type, ingredient, output in [("stone-mill", "wheat_seed", "flour"), ("prep-board", "flour", "dough"), ("oven", "dough", "bread")]:
            with self.subTest(machine_type=machine_type), patch.object(main, "load_map", return_value={"map": {"objects": [{**MACHINE, "type": machine_type}], "terrain": []}}):
                self.assertEqual((await self.action("start"))["state"], "working")
                original = copy.deepcopy(self.slots)
                self.assertEqual((await self.action("hold"))["state"], "working")
                self.assertEqual(self.slots, original)
                self.assertEqual((await self.action("cancel"))["state"], "cancelled")
                self.assertEqual(self.slots, original)
                self.assertEqual((await self.action("start"))["state"], "working")
                duration = machine_rules(machine_type)["durationMs"]
                for step in range(duration // 500):
                    self.now += .5
                    result = await self.action("hold")
                    if step < duration // 500 - 1:
                        self.assertEqual(result["state"], "working")
                        self.assertEqual(self.slots, original)
                self.assertEqual(result["state"], "complete")
                self.assertEqual(result["machineType"], machine_type)
                self.assertEqual(quantity(self.slots, ingredient), 0)
                self.assertEqual(quantity(self.slots, output), 1)
                saved = self.saved
                self.assertEqual((await self.action("hold"))["state"], "error")
                self.assertEqual(self.saved, saved)
        self.assertEqual(quantity(self.slots, "bread"), 1)
        self.assertEqual(self.saved, 3)

    async def test_bakery_missing_inputs_and_capacity_failure_do_not_consume(self):
        for machine_type, ingredient in [("prep-board", "flour"), ("oven", "dough")]:
            with self.subTest(machine_type=machine_type), patch.object(main, "load_map", return_value={"map": {"objects": [{**MACHINE, "type": machine_type}], "terrain": []}}):
                self.slots = [None] * CAPACITY
                self.assertEqual((await self.action("start"))["state"], "error")
                self.slots[0] = {"itemId": ingredient, "quantity": 2}
                self.assertEqual((await self.action("start"))["state"], "working")
                self.slots[1:] = [{"itemId": "wood", "quantity": 99} for _ in range(CAPACITY - 1)]
                original = copy.deepcopy(self.slots)
                duration = machine_rules(machine_type)["durationMs"]
                for _ in range(duration // 500):
                    self.now += .5
                    result = await self.action("hold")
                self.assertEqual(result["state"], "error")
                self.assertEqual(self.slots, original)
                self.assertEqual(self.saved, 0)


class BakeryMigrationTests(unittest.TestCase):
    def test_adds_both_stations_without_overwriting_or_duplicate_ids(self):
        document = {"terrain": [{"x": 6, "y": 7, "type": "soil"}], "objects": [{"id": "starter-prep-board", "type": "cottage", "x": 6, "y": 8}]}
        original = copy.deepcopy(document)
        upgraded = with_starter_bakery(document)
        self.assertEqual(document, original)
        self.assertEqual(upgraded["objects"][:-2], original["objects"])
        self.assertEqual(upgraded["terrain"], original["terrain"])
        self.assertEqual({obj["type"] for obj in upgraded["objects"][-2:]}, {"prep-board", "oven"})
        self.assertEqual(len({obj["id"] for obj in upgraded["objects"]}), 3)
        for obj in upgraded["objects"][-2:]:
            self.assertFalse(4 <= obj["x"] - .5 < 8 and 4.25 <= obj["y"] - .5 < 8.25)
        self.assertEqual(with_starter_bakery(upgraded), upgraded)

"""Deterministic NPC runs against the actual crop, inventory and machine rules."""
import copy
import unittest

from npc.farming import WheatFarmer
from webui.inventory import change_item, change_items, inventory_state, require_plot_item, starter_slots
from webui.machines import advance_job, job_event, start_job
from webui.plots import interact, terrain_at

WORLD = {"width": 18, "height": 12, "tileSize": 32, "borderTiles": 1}
DOCUMENT = {"terrain": [], "objects": [{"id": "mill", "type": "thresher", "x": 10.5, "y": 8}]}


class FarmGame:
    def __init__(self):
        self.now = 1000.0
        self.player = {"id": "farmer", "x": 256, "y": 240, "moving": False}
        self.slots = starter_slots()
        self.plots = {}
        self.jobs = {}
        self.actions = []
        self.document = copy.deepcopy(DOCUMENT)
        self.farmer = self.connect()

    def connect(self):
        farmer = WheatFarmer({"player": self.player, "world": WORLD, "map": self.document,
                              "inventory": inventory_state(self.slots)}, 0, 12, speed=80)
        farmer.receive({"type": "state", "plots": self.plots, "serverTime": self.now * 1000}, self.now)
        return farmer

    def tick(self):
        self.now += .1
        for message in self.farmer.step(self.now, .1):
            self.actions.append(message)
            self.apply(message)

    def apply(self, message):
        kind = message["type"]
        if kind == "move":
            self.player.update(message)
            return
        if kind == "plot":
            x, y = message["x"], message["y"]
            self.assert_stopped()
            assert abs(self.player["x"] - (x + .5) * 32) < .1
            assert abs(self.player["y"] - (y + .5) * 32) < .1
            transition = interact(terrain_at(self.document, x, y), self.plots.get(f"{x},{y}", {"x": x, "y": y}),
                                  message["action"], now_ms=self.now * 1000, growth_ms=60000,
                                  seed_id=message["item_id"] if message["action"] == "seed" else "turnip_seed")
            require_plot_item(self.slots, message["item_id"], message["action"])
            if transition.item:
                self.slots = change_item(self.slots, transition.item, transition.delta)
            self.plots[f"{x},{y}"] = transition.plot
            self.farmer.receive({"type": "plot", "actorId": self.player["id"], "plot": transition.plot}, self.now)
            if transition.item:
                self.sync_inventory()
            return
        self.assert_stopped()
        action, job_id = message["action"], message["job_id"]
        if action == "start":
            job = start_job(self.document, self.player, message["machine_id"], job_id, "socket", self.now)
            change_items(self.slots, job.recipe)
            self.jobs[job_id] = job
            event = job_event(job)
        elif action == "hold":
            job = self.jobs[job_id]
            if advance_job(job, self.document, self.player, self.now):
                self.slots = change_items(self.slots, job.recipe)
                del self.jobs[job_id]
                event = job_event(job, "complete")
            else:
                event = job_event(job)
        else:
            event = job_event(self.jobs.pop(job_id), "cancelled")
        self.farmer.receive(event, self.now)
        if event["state"] == "complete":
            self.sync_inventory()

    def assert_stopped(self):
        assert not self.player["moving"]

    def sync_inventory(self):
        self.farmer.receive({"type": "inventory", "inventory": inventory_state(self.slots)}, self.now)

    def until(self, condition, limit=2500):
        for _ in range(limit):
            if condition():
                return
            self.tick()
        raise AssertionError(f"NPC did not finish: {self.farmer.phase}, {self.farmer.last_error}")


class WheatFarmerTests(unittest.TestCase):
    def food_farmer(self, slots, satiety=70, document=None):
        document = document or {"terrain": [], "objects": [{"id": "oven", "type": "oven", "x": 8.5, "y": 8}]}
        inventory = inventory_state(slots)
        inventory.update({"satiety": satiety, "starvationSeconds": 0,
                          "starvationLimitSeconds": 600, "lifeState": "alive"})
        farmer = WheatFarmer({"player": {"id": "farmer", "x": 272, "y": 272,
                                          "moving": False}, "world": WORLD,
                             "map": document, "inventory": inventory}, 0, 1, speed=80)
        farmer.receive({"type": "state", "plots": {}, "serverTime": 1000000}, 1000)
        farmer.receive({"type": "inventory", "inventory": inventory}, 1000)
        return farmer

    def test_food_is_consumed_before_starvation_becomes_critical(self):
        slots = change_item(starter_slots(), "bread", 1)
        farmer = self.food_farmer(slots, satiety=60)
        actions = farmer.decide(1000.1, .1)
        self.assertEqual(actions, [{"type": "eat", "item_id": "bread"}])
        self.assertEqual(farmer.phase, "eating")

    def test_food_chain_selects_oven_and_predicts_busy_machine(self):
        slots = change_item(starter_slots(), "dough", 1)
        farmer = self.food_farmer(slots, satiety=70)
        actions = farmer.decide(1000.1, .1)
        self.assertEqual(actions[-1]["type"], "machine")
        self.assertEqual(actions[-1]["action"], "start")
        self.assertEqual(actions[-1]["machine_id"], "oven")

        busy = self.food_farmer(slots, satiety=35)
        busy.receive({"type": "machine", "actorId": "other", "machineId": "oven",
                      "jobId": "other-job", "state": "working", "elapsedMs": 1000,
                      "durationMs": 15000}, 1000)
        busy.decide(1000.1, .1)
        self.assertAlmostEqual(busy._machine_wait("oven", 1000.1), 13.9, places=1)
        self.assertFalse(any(action.get("machine_id") == "oven" and action.get("action") == "start"
                             for action in busy.decide(1000.2, .1)))

    def test_two_real_crop_and_thresher_cycles_replenish_seeds(self):
        game = FarmGame()
        game.until(lambda: game.farmer.batches == 2
                       and game.farmer.quantity("wheat_seed") == 8
                       and game.farmer.quantity("straw") == 2)
        self.assertEqual(game.farmer.quantity("wheat_seed"), 8)
        self.assertEqual(game.farmer.quantity("straw"), 2)
        self.assertEqual(game.farmer.quantity("wheat"), 0)
        plot_actions = [m["action"] for m in game.actions if m["type"] == "plot"]
        self.assertEqual(plot_actions[:7], ["hoe", "seed", "water", "harvest", "seed", "water", "harvest"])
        starts = [m for m in game.actions if m["type"] == "machine" and m["action"] == "start"]
        self.assertEqual(len({m["job_id"] for m in starts}), 2)
        working = False
        for message in game.actions:
            if message["type"] == "machine":
                working = True
            elif message["type"] == "plot":
                working = False
            if working and message["type"] == "move":
                self.assertFalse(message["moving"])

    def test_all_twelve_residents_get_distinct_fields(self):
        game = FarmGame()
        fields = []
        for slot in range(12):
            farmer = WheatFarmer({"player": game.player, "world": WORLD, "map": DOCUMENT}, slot, 12)
            farmer._choose_field()
            fields.append(farmer.field)
        self.assertNotIn(None, fields)
        self.assertEqual(len(set(fields)), 12)

    def test_waits_for_initial_state_and_respects_other_crops(self):
        game = FarmGame()
        farmer = WheatFarmer({"player": game.player, "world": WORLD, "map": DOCUMENT,
                              "inventory": inventory_state(game.slots)}, 0, 12)
        self.assertEqual(farmer.step(game.now, .1), [])
        blocked = farmer.fields[0]
        farmer.receive({"type": "state", "plots": {f"{blocked[0]},{blocked[1]}": {"seed": "turnip"}},
                        "serverTime": game.now * 1000}, game.now)
        farmer.step(game.now, .1)
        self.assertNotEqual(farmer.field, blocked)

    def test_reconnect_resumes_existing_wheat(self):
        game = FarmGame()
        game.until(lambda: game.farmer.phase == "growing")
        field = game.farmer.field
        reconnect_action_index = len(game.actions)
        game.farmer = game.connect()
        game.until(lambda: game.farmer.batches == 1)
        harvest_index = next(i for i, message in enumerate(game.actions[reconnect_action_index:], reconnect_action_index)
                            if message.get("action") == "harvest")
        game.tick()
        self.assertEqual(game.farmer.field, field)
        self.assertFalse(any(message.get("action") == "seed"
                             for message in game.actions[reconnect_action_index:harvest_index]))

    def test_harvest_waits_for_inventory_and_ignores_other_actors(self):
        game = FarmGame()
        game.until(lambda: game.farmer.phase == "growing")
        game.now += 61
        messages = game.farmer.step(game.now, .1)
        harvest = messages[-1]
        self.assertEqual(harvest["action"], "harvest")
        plot = {"x": harvest["x"], "y": harvest["y"], "tilled": True}
        game.farmer.receive({"type": "plot", "actorId": "other", "plot": plot}, game.now)
        self.assertEqual(game.farmer.pending["kind"], "plot")
        game.farmer.receive({"type": "plot", "actorId": "farmer", "plot": plot}, game.now)
        self.assertEqual(game.farmer.pending["kind"], "plot")
        self.assertEqual(game.farmer.step(game.now + .1, .1), [])
        self.assertEqual(game.farmer.pending["kind"], "inventory")
        self.assertEqual(game.farmer.step(game.now + .2, .2), [])
        with self.assertRaises(TimeoutError):
            game.farmer.step(game.now + 4, .1)

    def test_no_seeds_or_machine_waits_without_sending_failed_actions(self):
        game = FarmGame()
        game.slots = change_item(game.slots, "wheat_seed", -6)
        game.sync_inventory()
        self.assertEqual(game.farmer.step(game.now, .1), [])
        self.assertEqual(game.farmer.phase, "waiting_seeds")
        game.farmer.receive({"type": "map", "map": {"terrain": [], "objects": []}}, game.now)
        self.assertEqual(game.farmer.step(game.now + .1, .1), [])
        self.assertEqual(game.farmer.phase, "waiting_seeds")

    def test_machine_occupancy_events_apply_only_during_tick_and_resume_on_release(self):
        game = FarmGame()
        machine_id = "mill"
        game.farmer.receive({"type": "machine", "actorId": "other", "machineId": machine_id,
                             "jobId": "other-job", "state": "working"}, game.now)
        self.assertNotIn(machine_id, game.farmer.occupied_machines)
        game.farmer.step(game.now + .1, .1)
        self.assertIn(machine_id, game.farmer.occupied_machines)
        self.assertEqual(game.farmer.phase, "walking_to_field")
        game.farmer.receive({"type": "machine", "actorId": "other", "machineId": machine_id,
                             "jobId": "other-job", "state": "cancelled"}, game.now + .2)
        self.assertIn(machine_id, game.farmer.occupied_machines)
        game.farmer.step(game.now + .3, .1)
        self.assertNotIn(machine_id, game.farmer.occupied_machines)
        self.assertNotEqual(game.farmer.phase, "waiting_machine")
    def test_busy_machine_does_not_stop_field_work(self):
        game = FarmGame()
        machine_id = "mill"
        game.farmer.receive({"type": "machine", "actorId": "other", "machineId": machine_id,
                             "jobId": "other-job", "state": "working"}, game.now)
        self.assertNotIn(machine_id, game.farmer.occupied_machines)
        actions = game.farmer.step(game.now + .1, .1)
        self.assertIn(machine_id, game.farmer.occupied_machines)
        self.assertTrue(actions)
        self.assertNotEqual(game.farmer.phase, "waiting_machine")

    def test_stale_machine_release_does_not_clear_new_occupant(self):
        game = FarmGame()
        game.farmer.receive({"type": "machine", "actorId": "other", "machineId": "mill",
                             "jobId": "new-job", "state": "working"}, game.now)
        game.farmer.step(game.now + .1, .1)
        game.farmer.receive({"type": "machine", "actorId": "old", "machineId": "mill",
                             "jobId": "old-job", "state": "cancelled"}, game.now + .2)
        game.farmer.step(game.now + .3, .1)
        self.assertEqual(game.farmer.occupied_machines["mill"], "new-job")

    def test_machine_conflict_does_not_create_permanent_local_occupancy(self):
        game = FarmGame()
        game.farmer.receive({"type": "action_result", "status": 409, "machineId": "mill",
                             "message": "这台机器正被其他玩家使用"}, game.now)
        game.farmer.step(game.now + .1, .1)
        self.assertNotIn("mill", game.farmer.occupied_machines)
    def test_unwatered_crop_can_recover_without_spare_seeds(self):
        game = FarmGame()
        game.until(lambda: any(m.get("action") == "seed" for m in game.actions))
        game.slots = change_item(game.slots, "wheat_seed", -5)
        game.sync_inventory()
        game.until(lambda: game.farmer.batches == 1)
        self.assertEqual(game.farmer.quantity("wheat_seed"), 2)

    def test_machine_holds_require_ack_and_cancel_if_map_changes(self):
        game = FarmGame()
        game.until(lambda: game.farmer.job is not None)
        game.farmer.step(game.now + .1, .1)
        job = game.farmer.job
        job.pop("acknowledged_at")
        job["awaiting_ack"] = True
        self.assertEqual(game.farmer.step(game.now + .3, .1), [])
        with self.assertRaises(TimeoutError):
            game.farmer.step(game.now + 2.1, .1)
        job["acknowledged_at"] = game.now
        game.farmer.receive({"type": "machine", "actorId": "other", "machineId": job["machine_id"],
                             "jobId": job["id"], "state": "complete"}, game.now)
        self.assertIsNotNone(game.farmer.job)
        game.farmer.step(game.now + .1, .1)
        game.farmer.receive({"type": "map", "map": {"terrain": [], "objects": []}}, game.now)
        message = game.farmer.step(game.now + .4, .1)[0]
        self.assertEqual(message["action"], "cancel")
        self.assertIsNone(game.farmer.job)

    def test_only_one_hold_can_be_waiting_for_server_confirmation(self):
        game = FarmGame()
        game.until(lambda: game.farmer.job is not None)
        first = game.farmer.step(game.now + .2, .1)
        self.assertEqual(first[0]["action"], "hold")
        self.assertEqual(game.farmer.step(game.now + .5, .1), [])
        game.farmer.receive(job_event(game.jobs[first[0]["job_id"]]), game.now + .5)
        second = game.farmer.step(game.now + .6, .1)
        self.assertEqual(second[0]["action"], "hold")

    def test_error_backs_off_and_server_clock_drives_maturity(self):
        game = FarmGame()
        game.farmer.receive({"type": "action_result", "status": 409, "message": "背包已满"}, game.now)
        self.assertEqual(game.farmer.last_error, None)
        self.assertEqual(game.farmer.step(game.now + 1, .1), [])
        self.assertEqual(game.farmer.last_error, "背包已满")
        game.farmer.receive({"type": "state", "plots": {}, "serverTime": 500000}, game.now)
        game.farmer.step(game.now + 4, .1)
        self.assertEqual(game.farmer.clock_offset, -500)


if __name__ == "__main__":
    unittest.main()

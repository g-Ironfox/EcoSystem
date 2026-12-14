"""State transitions, time boundaries and failure atomicity for tile interactions."""
import copy
import unittest
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
import main
from inventory import InventoryError
from plots import PlotError, changed_terrain, interact, plot_state


class PlotStateTests(unittest.TestCase):
    def step(self, plot, action, terrain="grass", now=1000):
        return interact(terrain, plot, action, now_ms=now, growth_ms=60000)

    def test_complete_lifecycle_and_both_watering_orders(self):
        for water_first in (False, True):
            with self.subTest(water_first=water_first):
                original = {"x": 2, "y": 3}
                tilled = self.step(original, "hoe")
                self.assertEqual(tilled.state, "empty")
                self.assertEqual(original, {"x": 2, "y": 3})
                plot = tilled.plot
                if water_first:
                    plot = self.step(plot, "water").plot
                    self.assertNotIn("maturesAt", plot)
                seeded = self.step(plot, "seed")
                self.assertEqual((seeded.item, seeded.delta), ("turnip_seed", -1))
                self.assertEqual(seeded.state, "planted")
                plot = seeded.plot
                if not water_first:
                    self.assertNotIn("maturesAt", plot)
                    with self.assertRaisesRegex(PlotError, "浇水"):
                        self.step(plot, "harvest")
                    plot = self.step(plot, "water").plot
                self.assertEqual(plot["maturesAt"], 61000)
                self.assertEqual(self.step(plot, "water", now=2000).plot["maturesAt"], 61000)
                self.assertEqual(plot_state("grass", plot, 60999), "planted")
                with self.assertRaisesRegex(PlotError, "没成熟"):
                    self.step(plot, "harvest", now=60999)
                self.assertEqual(plot_state("grass", plot, 61000), "mature")
                harvested = self.step(plot, "harvest", now=61000)
                self.assertEqual((harvested.item, harvested.delta), ("turnip", 1))
                self.assertEqual(harvested.plot, {"x": 2, "y": 3, "tilled": True})
                self.assertEqual(harvested.state, "empty")
                with self.assertRaisesRegex(PlotError, "没有"):
                    self.step(harvested.plot, "harvest", now=61000)

    def test_path_and_water_reject_every_action_even_with_stale_crops(self):
        for terrain in ("path", "water"):
            for plot in ({"x": 2, "y": 3}, {"x": 2, "y": 3, "tilled": True, "seed": "turnip", "watered": True, "maturesAt": 1}):
                before = copy.deepcopy(plot)
                self.assertEqual(plot_state(terrain, plot, 1000), "blocked")
                for action in ("hoe", "seed", "water", "harvest"):
                    with self.subTest(terrain=terrain, action=action), self.assertRaisesRegex(PlotError, "不能耕种"):
                        self.step(plot, action, terrain)
                    self.assertEqual(plot, before)

    def test_hoe_restores_temporary_grass_but_preserves_saved_soil(self):
        plot = {"x": 2, "y": 3, "tilled": True, "watered": True}
        self.assertEqual(self.step(plot, "hoe").plot, {"x": 2, "y": 3, "tilled": False})
        for action in ("hoe", "water", "seed"):
            result = self.step({"x": 2, "y": 3}, action, "soil")
            self.assertTrue(result.plot["tilled"])
        self.assertTrue(self.step(plot, "hoe", "soil").plot["tilled"])
        self.assertEqual(plot_state("soil", {"x": 2, "y": 3, "tilled": False}, 1000), "empty")

    def test_invalid_transitions_do_not_modify_the_input(self):
        for state in ("untilled", "empty", "planted", "mature"):
            plot = {"x": 2, "y": 3}
            if state != "untilled":
                plot["tilled"] = True
            if state in ("planted", "mature"):
                plot["seed"] = "turnip"
            if state == "mature":
                plot.update(watered=True, maturesAt=500)
            for action in ("hoe", "water", "seed", "harvest", "unknown"):
                before = copy.deepcopy(plot)
                try:
                    self.step(plot, action)
                except PlotError:
                    pass
                self.assertEqual(plot, before)
        with self.assertRaisesRegex(PlotError, "Unknown"):
            self.step({"x": 2, "y": 3}, "unknown")

    def test_transition_guards_cover_every_state_and_action(self):
        cases = [
            ({"x": 2, "y": 3}, {"hoe"}),
            ({"x": 2, "y": 3, "tilled": True}, {"hoe", "water", "seed"}),
            ({"x": 2, "y": 3, "tilled": True, "seed": "turnip"}, {"water"}),
            ({"x": 2, "y": 3, "tilled": True, "seed": "turnip", "watered": True, "maturesAt": 500}, {"water", "harvest"}),
        ]
        for plot, allowed in cases:
            for action in ("hoe", "water", "seed", "harvest"):
                with self.subTest(plot=plot, action=action):
                    if action in allowed:
                        self.step(plot, action)
                    else:
                        with self.assertRaises(PlotError):
                            self.step(plot, action)
        for action in (None, [], {}, True, 1):
            with self.subTest(action=action), self.assertRaises(PlotError):
                self.step({"x": 2, "y": 3}, action)

    def test_changed_tiles_include_erased_terrain_but_not_name_or_objects(self):
        before = {"terrain": [{"x": 2, "y": 3, "type": "soil"}, {"x": 4, "y": 5, "type": "water"}]}
        after = {"terrain": [{"x": 2, "y": 3, "type": "soil"}, {"x": 6, "y": 7, "type": "path"}]}
        self.assertEqual(changed_terrain(before, after), {"4,5", "6,7"})
        self.assertEqual(changed_terrain(before, {**before, "name": "new"}), set())


class PlotCommitTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        import main
        self.enterContext(main.worlds.bind(main.worlds.Runtime("test", "unused", {})))

    async def test_inventory_rejection_preserves_plot_and_sends_no_success(self):
        player = {"id": "test", "userId": "test"}
        for action, plot in (
            ("seed", {"x": 2, "y": 3, "tilled": True, "watered": True}),
            ("harvest", {"x": 2, "y": 3, "tilled": True, "watered": True, "seed": "turnip", "maturesAt": 1}),
        ):
            with self.subTest(action=action), patch.object(main, "rooms", {}), \
                 patch.object(main, "load_map", return_value={"map": {"terrain": [], "objects": []}}), \
                 patch.object(main, "user_inventory", side_effect=InventoryError("背包操作失败")), \
                 patch.object(main, "broadcast", new_callable=AsyncMock) as broadcast:
                room = main.get_room("test")
                room["plots"]["2,3"] = copy.deepcopy(plot)
                with self.assertRaises(HTTPException) as error:
                    await main.apply_action("test", player, {"type": "plot", "action": action, "x": 2, "y": 3})
                self.assertEqual(error.exception.status_code, 409)
                self.assertEqual(room["plots"]["2,3"], plot)
                broadcast.assert_not_awaited()

    async def test_two_concurrent_harvests_grant_one_reward(self):
        import asyncio
        with patch.object(main, "rooms", {}), \
             patch.object(main, "load_map", return_value={"map": {"terrain": [], "objects": []}}), \
             patch.object(main, "user_inventory", return_value={}) as inventory, \
             patch.object(main, "broadcast", new_callable=AsyncMock), \
             patch.object(main, "sync_inventory", new_callable=AsyncMock):
            room = main.get_room("test")
            room["plots"]["2,3"] = {"x": 2, "y": 3, "tilled": True, "seed": "turnip", "watered": True, "maturesAt": 1}
            results = await asyncio.gather(*[
                main.apply_action("test", {"id": user, "userId": user}, {"type": "plot", "action": "harvest", "x": 2, "y": 3})
                for user in ("one", "two")
            ], return_exceptions=True)
            self.assertEqual(sum(isinstance(result, HTTPException) for result in results), 1)
            inventory.assert_called_once_with("one", "turnip", 1, required_item="scythe", plot_action="harvest",
                                              plot_update=("2,3", {"x": 2, "y": 3, "tilled": True}))

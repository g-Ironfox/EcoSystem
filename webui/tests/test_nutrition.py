"""Online-time accounting, reconnection, observer isolation and retry behavior."""
import unittest
import asyncio
from unittest.mock import patch

from nutrition import OnlineSatiety, advance_nutrition, STARVATION_DEATH_SECONDS


class OnlineSatietyTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.now = 0
        self.clock = OnlineSatiety(lambda: self.now)

    async def test_offline_time_excluded_and_connections_do_not_multiply_consumption(self):
        self.clock.connect("one", "room-a")
        self.now = 20
        self.clock.connect("one", "room-b")
        self.now = 35
        self.clock.disconnect("one", "room-a")
        self.now = 50
        self.clock.disconnect("one", "room-b")
        self.now = 10000
        with patch("nutrition.consume_online_time", return_value=[]) as save:
            await self.clock.flush()
        self.assertEqual(save.call_args.args[0], {"one": 50})
        self.clock.connect("one", "reconnected")
        self.now += 10
        with patch("nutrition.consume_online_time", return_value=["one"]) as save:
            self.assertEqual(await self.clock.flush(), ["one"])
        self.assertEqual(save.call_args.args[0], {"one": 10})

    async def test_failed_flush_retains_elapsed_seconds_without_charging_twice(self):
        self.clock.connect("one", "controller")
        self.now = 30
        with patch("nutrition.consume_online_time", side_effect=RuntimeError("db unavailable")):
            with self.assertRaises(RuntimeError):
                await self.clock.flush()
        self.now = 45
        with patch("nutrition.consume_online_time", return_value=[]) as save:
            await self.clock.flush()
        self.assertEqual(save.call_args.args[0], {"one": 45})
        self.assertFalse(self.clock.pending)

    async def test_no_controller_means_no_consumption_and_forget_drops_pending(self):
        self.now = 600
        with patch("nutrition.consume_online_time") as save:
            await self.clock.flush()
            save.assert_not_called()
        self.clock.connect("deleted", "controller")
        self.now = 700
        self.clock.disconnect("deleted", "controller")
        self.clock.forget("deleted")
        with patch("nutrition.consume_online_time") as save:
            await self.clock.flush()
            save.assert_not_called()


    async def test_failed_death_notification_retries_without_new_state_change(self):
        self.clock.connect("one", "controller")
        calls = []

        async def notify(user_id):
            calls.append(user_id)
            if len(calls) == 1:
                raise RuntimeError("temporary notification failure")
            self.clock.stop.set()

        with patch("nutrition.consume_online_time", side_effect=[["one"], []]), self.assertLogs("nutrition", level="ERROR"):
            await asyncio.wait_for(self.clock.run(notify, interval=.01), timeout=1)
        self.assertEqual(calls, ["one", "one"])
        self.assertFalse(self.clock.notifications)


class StarvationRulesTests(unittest.TestCase):
    def test_room_online_rate_controls_partial_consumption_and_zero_pauses_it(self):
        row = {"satiety": 100, "satiety_seconds": 0, "starvation_seconds": 0,
               "dead": False, "died_at": None}
        twice = advance_nutrition(row, 30, seconds_per_point=30)
        self.assertEqual((twice["satiety"], twice["satiety_seconds"]), (99, 0))
        paused = advance_nutrition(row, 3600, seconds_per_point=None)
        self.assertEqual(paused, row)

    def row(self, **changes):
        return {"satiety": 1, "satiety_seconds": 50, "starvation_seconds": 0, "dead": False, "died_at": None, **changes}

    def test_zero_boundary_charges_only_remaining_online_seconds(self):
        state = advance_nutrition(self.row(), 15)
        self.assertEqual((state["satiety"], state["starvation_seconds"], state["satiety_seconds"]), (0, 5, 0))
        self.assertFalse(state["dead"])
        self.assertEqual(advance_nutrition(self.row(), 10)["starvation_seconds"], 0)

    def test_death_boundary_and_dead_state_are_stable(self):
        row = self.row(satiety=0, satiety_seconds=0, starvation_seconds=STARVATION_DEATH_SECONDS - 1)
        state = advance_nutrition(row, .5)
        self.assertFalse(state["dead"])
        state = advance_nutrition(state, .5)
        self.assertTrue(state["dead"])
        self.assertIsNotNone(state["died_at"])
        self.assertEqual(advance_nutrition(state, 999999), state)

    def test_large_elapsed_batch_and_negative_clock(self):
        state = advance_nutrition(self.row(satiety=100, satiety_seconds=0), 6000 + STARVATION_DEATH_SECONDS)
        self.assertTrue(state["dead"])
        self.assertEqual(state["starvation_seconds"], STARVATION_DEATH_SECONDS)
        self.assertEqual(advance_nutrition(self.row(), -1), self.row())

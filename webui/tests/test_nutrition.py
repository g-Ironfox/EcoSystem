"""Online-time accounting, reconnection, observer isolation and retry behavior."""
import unittest
from unittest.mock import patch

from nutrition import OnlineSatiety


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

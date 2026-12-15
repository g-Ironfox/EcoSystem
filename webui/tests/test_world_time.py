import unittest

from world_time import WorldTime


class WorldTimeTests(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.clock = WorldTime(lambda: self.now)

    def advance_ms(self, milliseconds):
        self.now += milliseconds * 1_000_000

    def test_rate_change_preserves_elapsed_minutes_and_fraction(self):
        self.clock.heartbeat('player')
        self.advance_ms(250)
        self.clock.set_minute_ms(1000)
        old_stamp = self.clock.snapshot()
        self.assertEqual(old_stamp['elapsedMinutes'], 2)

        self.advance_ms(500)
        self.clock.set_minute_ms(200)
        self.assertEqual(self.clock.snapshot()['elapsedMinutes'], 3)
        self.advance_ms(200)
        self.assertEqual(self.clock.snapshot()['elapsedMinutes'], 4)
        self.assertEqual(old_stamp['elapsedMinutes'], 2)

    def test_rate_change_while_offline_does_not_backfill(self):
        self.clock.heartbeat('player')
        self.advance_ms(300)
        self.clock.disconnect('player')
        self.advance_ms(60_000)
        self.clock.set_minute_ms(1000)
        self.assertEqual(self.clock.snapshot()['elapsedMinutes'], 3)

        self.clock.heartbeat('npc')
        self.advance_ms(1000)
        self.assertEqual(self.clock.snapshot()['elapsedMinutes'], 4)

    def test_checkpoint_restores_fraction_without_counting_downtime(self):
        self.clock.heartbeat('player')
        self.advance_ms(250)
        elapsed_ns = self.clock.checkpoint()
        self.advance_ms(60_000)
        restarted = WorldTime(lambda: self.now, minute_ms=1000, elapsed_ns=elapsed_ns)
        self.assertEqual(restarted.checkpoint(), elapsed_ns)
        self.assertFalse(restarted.snapshot()['running'])
        restarted.heartbeat('npc')
        self.advance_ms(500)
        self.assertEqual(restarted.snapshot()['elapsedMinutes'], 3)

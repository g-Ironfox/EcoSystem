import math
import random
import unittest
from unittest.mock import patch

from npc.behavior import RESIDENTS, RandomWalker
from npc.service import NpcService, Settings

WORLD = {"width": 18, "height": 12, "tileSize": 32}


class RandomWalkerTests(unittest.TestCase):
    def walker(self, seed=7, x=256, y=192):
        return RandomWalker(WORLD, x, y, random.Random(seed), speed=40)

    def test_bounded_cardinal_walking_and_pauses(self):
        walker = self.walker(x=24, y=24)
        directions, phases = set(), set()
        for _ in range(12000):
            before = walker.x, walker.y
            message = walker.step(0.1)
            phases.add(walker.phase)
            if message["moving"]:
                directions.add(message["facing"])
            self.assertGreaterEqual(walker.x, 24)
            self.assertLessEqual(walker.x, 18 * 32 - 24)
            self.assertGreaterEqual(walker.y, 24)
            self.assertLessEqual(walker.y, 12 * 32 - 24)
            dx, dy = walker.x - before[0], walker.y - before[1]
            self.assertLessEqual(math.hypot(dx, dy), 4.000001)
            self.assertFalse(abs(dx) > 0.000001 and abs(dy) > 0.000001)
        self.assertEqual(directions, {"up", "down", "left", "right"})
        self.assertEqual(phases, {"idle", "walking"})

    def test_expanded_world_wandering_uses_new_bounds(self):
        world = {"width": 72, "height": 48, "tileSize": 32, "borderTiles": 1}
        walker = RandomWalker(world, 2200, 1450, random.Random(7), speed=40)
        self.assertEqual((walker.x, walker.y), (2200, 1450))
        self.assertEqual((walker.min_x, walker.min_y), (48, 48))
        self.assertEqual((walker.max_x, walker.max_y), (2256, 1488))
        for _ in range(1200):
            walker.step(0.1)
            self.assertGreaterEqual(walker.x, 48)
            self.assertLessEqual(walker.x, 2256)
            self.assertGreaterEqual(walker.y, 48)
            self.assertLessEqual(walker.y, 1488)

    def test_wall_margin_clamps_npc_start_in_all_corners(self):
        world = {"width": 72, "height": 48, "tileSize": 32, "borderTiles": 1}
        for x, y, expected in ((0, 0, (48, 48)), (9999, 9999, (2256, 1488)),
                               (0, 9999, (48, 1488)), (9999, 0, (2256, 48))):
            with self.subTest(position=(x, y)):
                walker = RandomWalker(world, x, y, random.Random(7))
                self.assertEqual((walker.x, walker.y), expected)

    def test_seed_is_reproducible_and_different_seeds_diverge(self):
        a, b, c = self.walker(42), self.walker(42), self.walker(43)
        route_a = [a.step(0.1) for _ in range(200)]
        self.assertEqual(route_a, [b.step(0.1) for _ in range(200)])
        self.assertNotEqual(route_a, [c.step(0.1) for _ in range(200)])

    def test_large_or_invalid_time_does_not_teleport(self):
        walker = self.walker()
        walker.idle_remaining = 0
        walker.step(0.1)
        for dt in (1000, float("nan"), float("inf"), -1):
            before = walker.x, walker.y
            walker.step(dt)
            self.assertLessEqual(math.hypot(walker.x - before[0], walker.y - before[1]), 10.000001)

    def test_disabled_roster_starts_no_controllers(self):
        with patch.dict("os.environ", {"NPC_COUNT": "0"}, clear=True):
            settings = Settings.from_env()
        self.assertEqual(settings.count, 0)
        service = NpcService(settings)
        service.start()
        try:
            self.assertEqual(service.controllers, [])
            self.assertEqual(service.status()["status"], "ok")
            self.assertEqual(service.status()["expected"], 0)
            self.assertEqual(service.status()["connected"], 0)
        finally:
            service.stop()

    def test_settings_reject_invalid_runtime_configuration(self):
        for options in ({"count": len(RESIDENTS) + 1}, {"count": -1}, {"speed": 0}, {"speed": float("nan")},
                        {"tick_hz": 0}, {"tick_hz": 31}, {"game_url": "http://webui:8000"},
                        {"game_url": "ws://webui/ws/meadow"}, {"room": "a/b"}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                Settings(**options)


if __name__ == "__main__":
    unittest.main()

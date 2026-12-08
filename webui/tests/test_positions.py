"""Regressions for background position writes and event-loop responsiveness."""
import asyncio
import threading
import unittest
from unittest.mock import patch

from positions import PositionWriter


class PositionWriterTests(unittest.IsolatedAsyncioTestCase):
    async def test_coalesces_latest_snapshot_per_room_without_retaining_mutable_actor(self):
        writer = PositionWriter()
        player = {"userId": "same", "x": 1, "y": 2, "facing": "down"}
        writer.queue("a", player)
        player["x"] = 3
        writer.queue("a", player)
        writer.queue("b", player)
        player["x"] = 99
        with patch("positions.write_positions") as save:
            await writer.flush()
        batch = save.call_args.args[0]
        self.assertEqual(set(batch), {("a", "same"), ("b", "same")})
        self.assertEqual(batch[("a", "same")]["x"], 3)
        self.assertFalse(writer.pending)

    async def test_slow_database_does_not_block_loop_or_overwrite_final_position(self):
        writer = PositionWriter()
        started = asyncio.Event()
        release = threading.Event()
        loop = asyncio.get_running_loop()
        saved = []

        def slow_save(batch):
            saved.append(batch[("a", "same")]["x"])
            loop.call_soon_threadsafe(started.set)
            if len(saved) == 1 and not release.wait(timeout=3):
                raise TimeoutError("Test did not release database writer")

        writer.queue("a", {"userId": "same", "x": 1, "y": 2, "facing": "down"})
        with patch("positions.write_positions", side_effect=slow_save):
            first = asyncio.create_task(writer.flush())
            try:
                # This cannot complete if the database write blocks the game loop.
                await asyncio.wait_for(started.wait(), timeout=1)
                writer.queue("a", {"userId": "same", "x": 2, "y": 2, "facing": "left"})
                final = asyncio.create_task(writer.flush())
                await asyncio.sleep(0)
                self.assertFalse(final.done())
            finally:
                release.set()
            await asyncio.gather(first, final)
        self.assertEqual(saved, [1, 2])
        self.assertFalse(writer.pending)

    async def test_failed_write_retries_latest_position(self):
        writer = PositionWriter()
        player = {"userId": "same", "x": 1, "y": 2, "facing": "down"}
        writer.queue("a", player)
        with patch("positions.write_positions", side_effect=RuntimeError("offline")):
            with self.assertRaises(RuntimeError):
                await writer.flush()
        player["x"] = 4
        writer.queue("a", player)
        with patch("positions.write_positions") as save:
            await writer.flush()
        self.assertEqual(save.call_args.args[0][("a", "same")]["x"], 4)

    async def test_periodic_writer_flushes_stopped_actor_and_shuts_down(self):
        writer = PositionWriter()
        writer.queue("a", {"userId": "same", "x": 1, "y": 2, "facing": "down"})
        saved = asyncio.Event()
        loop = asyncio.get_running_loop()
        with patch("positions.write_positions", side_effect=lambda _: loop.call_soon_threadsafe(saved.set)):
            worker = asyncio.create_task(writer.run(0.01))
            await asyncio.wait_for(saved.wait(), timeout=1)
            writer.stop.set()
            await asyncio.wait_for(worker, timeout=1)
        self.assertFalse(writer.pending)

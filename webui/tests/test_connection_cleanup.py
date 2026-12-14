"""Connection revocation and room cleanup survive position-store failures."""
import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import WebSocketDisconnect

import main
from positions import PositionWriter


class Socket:
    headers = {}
    query_params = {"user_id": "target"}

    def __init__(self, fail_send=False):
        self.messages = []
        self.closed = False
        self.fail_send = fail_send

    async def accept(self):
        pass

    async def send_json(self, message):
        if self.fail_send:
            raise OSError("broken transport")
        self.messages.append(message)

    async def send_text(self, message):
        self.messages.append(message)

    async def close(self, **kwargs):
        self.closed = True

    async def receive_json(self):
        raise WebSocketDisconnect()


class ConnectionCleanupTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.writer = PositionWriter()
        self.patch_rooms = patch.object(main, "rooms", {})
        self.patch_rooms.start()
        self.addCleanup(self.patch_rooms.stop)
        self.runtime = main.worlds.Runtime("test", "unused", main.get_room("test"), writer=self.writer)

    async def asyncSetUp(self):
        self.enterContext(main.worlds.bind(self.runtime))
        self.player = {"id": "target", "userId": "target", "x": 450, "y": 320, "facing": "left"}

    def room(self, room_id="test"):
        room = main.get_room(room_id)
        room["players"]["target"] = dict(self.player)
        room["api_players"].add("target")
        return room

    def connect(self, room, socket, observer=False):
        registry = "observer_sockets" if observer else "player_sockets"
        room[registry].setdefault("target", set()).add(socket)
        room["sockets"].add(socket)

    async def test_disable_revokes_only_current_room_before_slow_save_finishes(self):
        controller, observer = Socket(), Socket()
        room = self.room()
        other_room = self.room("other")
        self.connect(room, controller)
        self.connect(other_room, observer, observer=True)
        spectator = Socket()
        room["sockets"].add(spectator)
        entered, release = asyncio.Event(), asyncio.Event()

        async def slow_flush():
            entered.set()
            await release.wait()

        with patch.object(self.writer, "flush", side_effect=slow_flush):
            task = asyncio.create_task(main.disconnect_user("target", "User disabled"))
            try:
                await asyncio.wait_for(entered.wait(), timeout=1)
                self.assertTrue(controller.closed)
                self.assertFalse(observer.closed)
                self.assertEqual(controller.messages[0]["message"], "User disabled")
                for current in (room,):
                    self.assertNotIn("target", current["players"])
                    self.assertNotIn("target", current["player_sockets"])
                    self.assertNotIn("target", current["observer_sockets"])
                    self.assertNotIn("target", current["api_players"])
                self.assertTrue(spectator.messages)
                self.assertIn("target", other_room["players"])
                self.assertEqual(set(self.writer.pending), {("test", "target")})
                self.assertFalse(task.done())
            finally:
                release.set()
                await task

    async def test_disable_closes_broken_socket_and_retries_failed_position_save(self):
        room = self.room()
        controller = Socket(fail_send=True)
        self.connect(room, controller)
        with patch("positions.write_positions", side_effect=RuntimeError("database unavailable")), self.assertLogs("main", level="ERROR"):
            await main.disconnect_user("target", "User disabled")
        self.assertTrue(controller.closed)
        self.assertFalse(room["players"])
        self.assertFalse(room["sockets"])
        self.assertEqual(self.writer.pending[("test", "target")]["x"], 450)
        with patch("positions.write_positions") as save:
            await self.writer.flush()
        self.assertEqual(save.call_args.args[0][("test", "target")]["x"], 450)
        self.assertFalse(self.writer.pending)

    async def test_disconnected_controller_is_removed_even_when_final_save_fails(self):
        room = self.room()
        room["api_players"].clear()
        spectator, controller = Socket(), Socket()
        room["sockets"].add(spectator)
        user = {"user_id": "target", "display_name": "Target", "skin_id": "farmer-0", "active": True}
        with patch.object(main, "ensure_user", return_value=user), patch.object(main, "user_inventory", return_value={}), patch.object(main, "load_map", return_value={}), patch("positions.write_positions", side_effect=RuntimeError("database unavailable")), self.assertLogs("main", level="ERROR"):
            await main.room_socket(controller, "test")
        self.assertFalse(room["players"])
        self.assertFalse(room["player_sockets"])
        self.assertEqual(room["sockets"], {spectator})
        self.assertIn('"players": {}', spectator.messages[-1])
        self.assertIn(("test", "target"), self.writer.pending)

    async def test_controller_released_before_slow_satiety_save(self):
        room = self.room()
        room["api_players"].clear()
        controller = Socket()
        user = {"user_id": "target", "display_name": "Target", "skin_id": "farmer-0", "active": True}
        entered, release = asyncio.Event(), asyncio.Event()

        async def slow_flush():
            entered.set()
            await release.wait()
            return []

        with patch.object(main, "ensure_user", return_value=user), patch.object(main, "user_inventory", return_value={}), patch.object(main, "load_map", return_value={}), patch.object(self.runtime.clock, "flush", side_effect=slow_flush), patch.object(main, "save_position", new_callable=AsyncMock):
            task = asyncio.create_task(main.room_socket(controller, "test"))
            try:
                await asyncio.wait_for(entered.wait(), timeout=1)
                self.assertNotIn("target", room["player_sockets"])
                self.assertNotIn("target", self.runtime.clock.sessions)
                self.assertNotIn(controller, room["sockets"])
            finally:
                release.set()
                await task

    async def test_http_leave_cleans_room_even_when_final_save_fails(self):
        room = self.room()
        with patch("positions.write_positions", side_effect=RuntimeError("database unavailable")), self.assertLogs("main", level="ERROR"):
            result = await main.apply_action("test", room["players"]["target"], {"type": "leave"})
        self.assertEqual(result, {"ok": True})
        self.assertFalse(room["players"])
        self.assertFalse(room["api_players"])
        self.assertIn(("test", "target"), self.writer.pending)

    async def test_deleted_user_does_not_queue_a_new_position(self):
        room = self.room()
        controller = Socket()
        self.connect(room, controller)
        with patch.object(self.writer, "flush", new_callable=AsyncMock) as flush:
            await main.disconnect_user("target", "User deleted")
        self.assertTrue(controller.closed)
        self.assertFalse(room["players"])
        self.assertFalse(self.writer.pending)
        flush.assert_not_awaited()


    async def test_death_cancels_machine_and_stops_actor_only_in_current_room(self):
        room = self.room()
        other = self.room("other")
        controller, observer = Socket(), Socket()
        self.connect(room, controller)
        self.connect(other, observer, observer=True)
        job = SimpleNamespace(job_id="batch", actor_id="target", machine_id="oven", machine_type="oven", elapsed_ms=500, duration_ms=15000)
        room["machine_jobs"]["target"] = job
        room["machine_tasks"]["batch"] = job
        watcher = asyncio.create_task(asyncio.Event().wait())
        room["machine_watchers"]["batch"] = watcher
        try:
            with patch.object(main, "user_inventory", return_value={"lifeState": "dead", "satiety": 0}):
                await main.sync_inventory("target")
            self.assertTrue(room["players"]["target"]["dead"])
            self.assertFalse(other["players"]["target"].get("dead"))
            self.assertFalse(room["players"]["target"]["moving"])
            self.assertFalse(room["machine_jobs"])
            self.assertFalse(room["machine_tasks"])
            self.assertTrue(watcher.cancelling())
            self.assertEqual(controller.messages[-1]["inventory"]["lifeState"], "dead")
            self.assertFalse(observer.messages)
        finally:
            watcher.cancel()
            await asyncio.gather(watcher, return_exceptions=True)

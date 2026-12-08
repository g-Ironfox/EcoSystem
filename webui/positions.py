"""Coalesce position snapshots and write PostgreSQL batches outside the game loop."""
import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from database import db_session

LOG = logging.getLogger(__name__)


def write_positions(batch: dict[tuple[str, str], dict[str, Any]]) -> None:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with db_session() as connection:
        with connection.cursor() as cursor:
            cursor.executemany("""INSERT INTO player_positions (room_id, user_id, x, y, facing, updated_at)
                SELECT %s, user_id, %s, %s, %s, %s FROM users WHERE user_id = %s
                ON CONFLICT (room_id, user_id) DO UPDATE SET
                    x = EXCLUDED.x, y = EXCLUDED.y, facing = EXCLUDED.facing,
                    updated_at = EXCLUDED.updated_at""",
                [(room_id, p["x"], p["y"], p["facing"], now, user_id)
                 for (room_id, user_id), p in batch.items()])


class PositionWriter:
    def __init__(self):
        self.pending: dict[tuple[str, str], dict[str, Any]] = {}
        self.lock = asyncio.Lock()
        self.stop = asyncio.Event()

    def queue(self, room_id: str, player: dict[str, Any]) -> None:
        self.pending[(room_id, player["userId"])] = {
            "x": player["x"], "y": player["y"], "facing": player["facing"]}

    def forget(self, user_id: str) -> None:
        for key in tuple(self.pending):
            if key[1] == user_id:
                self.pending.pop(key, None)

    async def flush(self) -> None:
        # All writers share this lock so an older batch cannot overwrite a final save.
        async with self.lock:
            if not self.pending:
                return
            batch, self.pending = self.pending, {}
            try:
                await asyncio.to_thread(write_positions, batch)
            except Exception:
                for key, snapshot in batch.items():
                    self.pending.setdefault(key, snapshot)
                raise

    async def run(self, interval: float) -> None:
        while not self.stop.is_set():
            try:
                await asyncio.wait_for(self.stop.wait(), timeout=interval)
            except TimeoutError:
                pass
            try:
                await self.flush()
            except Exception:
                LOG.exception("Position batch failed; latest snapshots will be retried")

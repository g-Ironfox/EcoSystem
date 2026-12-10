"""Server-owned online time. Observers do not create sessions; failed saves retry."""
import asyncio
import logging
import time
from collections import defaultdict

from database import db_session

LOG = logging.getLogger(__name__)
SECONDS_PER_POINT = 60


def consume_online_time(batch):
    changed = []
    with db_session() as connection:
        for user_id, seconds in sorted(batch.items()):
            row = connection.execute(
                "SELECT satiety, satiety_seconds FROM user_inventories WHERE user_id = %s FOR UPDATE", (user_id,)
            ).fetchone()
            # Deleting a user must never recreate their inventory.
            if row is None:
                continue
            points, remainder = divmod(row["satiety_seconds"] + seconds, SECONDS_PER_POINT)
            value = max(0, row["satiety"] - int(points))
            connection.execute(
                "UPDATE user_inventories SET satiety = %s, satiety_seconds = %s WHERE user_id = %s",
                (value, remainder if value else 0, user_id),
            )
            if value != row["satiety"]:
                changed.append(user_id)
    return changed


class OnlineSatiety:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.sessions = defaultdict(set)
        self.sampled = {}
        self.pending = defaultdict(float)
        self.lock = asyncio.Lock()
        self.stop = asyncio.Event()

    def connect(self, user_id, token):
        if not self.sessions[user_id]:
            self.sampled[user_id] = self.clock()
        self.sessions[user_id].add(token)

    def sample(self, user_id):
        now = self.clock()
        self.pending[user_id] += max(0, now - self.sampled[user_id])
        self.sampled[user_id] = now

    def disconnect(self, user_id, token):
        if token not in self.sessions.get(user_id, ()):
            return
        self.sample(user_id)
        self.sessions[user_id].discard(token)
        if not self.sessions[user_id]:
            self.sessions.pop(user_id)
            self.sampled.pop(user_id)

    def forget(self, user_id):
        self.sessions.pop(user_id, None)
        self.sampled.pop(user_id, None)
        self.pending.pop(user_id, None)

    async def flush(self):
        async with self.lock:
            for user_id in tuple(self.sessions):
                self.sample(user_id)
            batch, self.pending = dict(self.pending), defaultdict(float)
            if not batch:
                return []
            try:
                return await asyncio.to_thread(consume_online_time, batch)
            except Exception:
                for user_id, seconds in batch.items():
                    self.pending[user_id] += seconds
                raise

    async def run(self, notify, interval=10):
        while not self.stop.is_set():
            try:
                await asyncio.wait_for(self.stop.wait(), timeout=interval)
            except TimeoutError:
                pass
            try:
                for user_id in await self.flush():
                    await notify(user_id)
            except Exception:
                LOG.exception("Satiety save failed; online time retained for retry")

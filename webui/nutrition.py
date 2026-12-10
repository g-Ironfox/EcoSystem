"""Server-owned online time. Observers do not create sessions; failed saves retry."""
import asyncio
import logging
import os
from datetime import datetime, timezone
import time
from collections import defaultdict

from database import db_session

LOG = logging.getLogger(__name__)
SECONDS_PER_POINT = 60
STARVATION_DEATH_SECONDS = int(os.environ.get("STARVATION_DEATH_SECONDS", "600"))
if STARVATION_DEATH_SECONDS < 1:
    raise ValueError("STARVATION_DEATH_SECONDS must be positive")


def life_state(row):
    return {"lifeState": "dead" if row["dead"] else "alive",
            "starvationSeconds": row["starvation_seconds"],
            "starvationLimitSeconds": STARVATION_DEATH_SECONDS,
            "diedAt": row["died_at"]}


def advance_nutrition(row, seconds):
    """Charge only the part of elapsed online time spent at zero satiety."""
    if row["dead"]:
        return dict(row)
    elapsed = max(0, seconds)
    until_empty = max(0, row["satiety"] * SECONDS_PER_POINT - row["satiety_seconds"])
    points, remainder = divmod(row["satiety_seconds"] + elapsed, SECONDS_PER_POINT)
    value = max(0, row["satiety"] - int(points))
    starving = min(STARVATION_DEATH_SECONDS,
                   (row["starvation_seconds"] if row["satiety"] == 0 else 0) + max(0, elapsed - until_empty)) if value == 0 else 0
    dead = starving >= STARVATION_DEATH_SECONDS
    return {**row, "satiety": value, "satiety_seconds": remainder if value else 0,
            "starvation_seconds": starving, "dead": dead,
            "died_at": datetime.now(timezone.utc).isoformat(timespec="seconds") if dead else None}


def consume_online_time(batch):
    changed = []
    with db_session() as connection:
        for user_id, seconds in sorted(batch.items()):
            row = connection.execute(
                "SELECT satiety, satiety_seconds, starvation_seconds, dead, died_at FROM user_inventories WHERE user_id = %s FOR UPDATE", (user_id,)
            ).fetchone()
            # Deleting a user must never recreate their inventory.
            if row is None:
                continue
            if row["dead"]:
                continue
            state = advance_nutrition(row, seconds)
            connection.execute(
                "UPDATE user_inventories SET satiety = %s, satiety_seconds = %s, starvation_seconds = %s, dead = %s, died_at = %s WHERE user_id = %s",
                (state["satiety"], state["satiety_seconds"], state["starvation_seconds"], state["dead"], state["died_at"], user_id),
            )
            if any(state[key] != row[key] for key in ("satiety", "starvation_seconds", "dead")):
                changed.append(user_id)
    return changed


class OnlineSatiety:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.sessions = defaultdict(set)
        self.sampled = {}
        self.pending = defaultdict(float)
        self.notifications = set()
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
        self.notifications.discard(user_id)

    async def flush(self):
        async with self.lock:
            for user_id in tuple(self.sessions):
                self.sample(user_id)
            batch, self.pending = dict(self.pending), defaultdict(float)
            if not batch:
                return []
            try:
                changed = await asyncio.to_thread(consume_online_time, batch)
                self.notifications.update(changed)
                return changed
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
                await self.flush()
                for user_id in tuple(self.notifications):
                    await notify(user_id)
                    self.notifications.discard(user_id)
            except Exception:
                LOG.exception("Satiety save or notification failed; pending work retained for retry")

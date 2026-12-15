"""The controller captures activity, its supervisor batches Redis writes."""
import json
import logging
import time
from collections import deque
from threading import Lock


class Activity:
    def __init__(self, npc_id, room, clock=time.monotonic):
        self.key = f'npc:activity:{npc_id}'
        self.room = room
        self.clock = clock
        self.anchor = None
        self.lock = Lock()
        self.pending = deque(maxlen=5000)
        self.dropped = 0

    def record(self, kind, detail):
        now = self.clock()
        stamp = detail.get('worldTime')
        if stamp:
            self.anchor = (now, stamp)
        game_ms = None
        if self.anchor:
            at, world = self.anchor
            game_ms = world.get('elapsedGameMs', world['elapsedMinutes'] * 60000)
            if world.get('running') and world.get('minuteMs'):
                game_ms += int((now - at) * 60000000 / world['minuteMs'])
        entry = dict(kind=kind, room=self.room, game_ms=game_ms, estimated=not stamp, detail=detail)
        body = json.dumps(entry, ensure_ascii=False, separators=(',', ':'))
        with self.lock:
            if len(self.pending) == self.pending.maxlen:
                self.dropped += 1
            self.pending.append(body)

    def flush(self, db):
        with self.lock:
            batch = list(self.pending)
            dropped, self.dropped = self.dropped, 0
            self.pending.clear()
        if dropped:
            logging.warning('%s activity buffer lost %d entries', self.key, dropped)
        if not batch:
            return
        try:
            with db.pipeline() as pipe:
                for body in batch:
                    pipe.xadd(self.key, {'entry': body})
                pipe.xtrim(self.key, maxlen=5000, approximate=False)
                pipe.execute()
        except Exception:
            with self.lock:
                self.dropped += max(0, len(batch) + len(self.pending) - self.pending.maxlen)
                self.pending = deque([*batch, *self.pending], maxlen=self.pending.maxlen)
            raise

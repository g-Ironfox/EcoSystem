"""Elapsed controller-online time for one room."""
import time
from fractions import Fraction


DEFAULT_MINUTE_MS = 100
LEASE_NS = 10_000_000_000
GAME_MINUTE_NS = 60_000_000_000


class WorldTime:
    def __init__(self, clock=time.monotonic_ns, *, minute_ms=DEFAULT_MINUTE_MS, elapsed_ns=0):
        self._clock = clock
        self._elapsed_minutes = Fraction(elapsed_ns, GAME_MINUTE_NS)
        self._minute_ns = minute_ms * 1_000_000
        self._sampled_at = clock()
        self._leases = {}

    def _advance(self):
        now = self._clock()
        if self._leases:
            delta = max(0, min(now, max(self._leases.values())) - self._sampled_at)
            self._elapsed_minutes += Fraction(delta, self._minute_ns)
            self._leases = {key: expiry for key, expiry in self._leases.items() if expiry > now}
        self._sampled_at = now
        return now

    def set_minute_ms(self, minute_ms):
        # Settle the previous segment before changing the rate; retain fractional minutes.
        self._advance()
        self._minute_ns = minute_ms * 1_000_000

    def checkpoint(self):
        self._advance()
        return int(self._elapsed_minutes * GAME_MINUTE_NS)

    def heartbeat(self, connection):
        now = self._advance()
        self._leases[connection] = now + LEASE_NS

    def disconnect(self, connection):
        self._advance()
        self._leases.pop(connection, None)

    def snapshot(self):
        self._advance()
        elapsed = int(self._elapsed_minutes)
        day, within_day = divmod(elapsed, 1440)
        hour, minute = divmod(within_day, 60)
        return {"elapsedMinutes": elapsed, "day": day + 1, "hour": hour,
                "minute": minute, "running": bool(self._leases),
                "minuteMs": self._minute_ns // 1_000_000,
                "elapsedGameMs": int(self._elapsed_minutes * 60_000)}

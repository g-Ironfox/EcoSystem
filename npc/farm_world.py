from __future__ import annotations

from collections import deque
import math
from typing import Any


class FarmWorld:
    """Shared game observations, fixed slot partition and movement primitives."""

    HEARTBEAT_SECONDS = 0.2
    ACK_TIMEOUT = 3.0

    def __init__(self, welcome: dict[str, Any], slot: int, residents: int,
                 speed: float = 40.0):
        player, world = welcome["player"], welcome["world"]
        self.actor_id = player["id"]
        self.x, self.y = player["x"], player["y"]
        self.facing = player.get("facing", "down")
        self.tile, self.speed = world["tileSize"], speed
        self.border = world.get("borderTiles", 0)
        margin = max(24, self.border * self.tile + self.tile / 2)
        self.bounds = (margin, margin, world["width"] * self.tile - margin,
                       world["height"] * self.tile - margin)
        self.world, self.document = world, welcome.get("map", {})
        self.slot, self.residents = slot, residents
        self.inventory = welcome.get("inventory", {})
        self.plots: dict[str, dict[str, Any]] = {}
        self.field: tuple[int, int] | None = None
        self.phase = "syncing"
        self.last_error: str | None = None
        self.batches = 0
        self.ready = False
        self.clock_offset = 0.0
        self.retry_at = 0.0
        self.pending: dict[str, Any] | None = None
        self.job: dict[str, Any] | None = None
        self.occupied_machines: dict[str, str] = {}
        self.storage_offset = 0
        self.machine_observations: dict[str, dict[str, Any]] = {}
        self.satiety = float(self.inventory.get("satiety", 100))
        self.starvation_seconds = float(self.inventory.get("starvationSeconds", 0))
        self.starvation_limit = float(self.inventory.get("starvationLimitSeconds", 600))
        self.last_inventory_at: float | None = None
        self.inbox: deque[tuple[dict[str, Any], float]] = deque()
        self.fields = self._fields()

    def quantity(self, item: str) -> int:
        return sum(slot["quantity"] for slot in self.inventory.get("slots", [])
                   if slot and slot["itemId"] == item)

    def _fields(self) -> list[tuple[int, int]]:
        terrain = {(cell["x"], cell["y"]): cell["type"]
                   for cell in self.document.get("terrain", [])}
        objects = self.document.get("objects", [])
        machines = [obj for obj in objects if obj["type"] == "thresher"]
        anchor = machines[0] if machines else {"x": self.world["width"] / 2,
                                               "y": self.world["height"] / 2}
        candidates = []
        for y in range(max(1, self.border), self.world["height"] - max(1, self.border)):
            for x in range(max(1, self.border), self.world["width"] - max(1, self.border)):
                kind = terrain.get((x, y), "grass")
                if kind not in {"soil", "grass"}:
                    continue
                # Leave space around visible objects, including machine footprints.
                if any(abs(x + .5 - obj["x"]) < 1 and obj["y"] - 2 <= y + .5 < obj["y"]
                       for obj in objects):
                    continue
                px, py = (x + .5) * self.tile, (y + .5) * self.tile
                if not (self.bounds[0] <= px <= self.bounds[2] and self.bounds[1] <= py <= self.bounds[3]):
                    continue
                candidates.append((x, y))
        candidates.sort(key=lambda cell: (terrain.get(cell) != "soil",
                        (cell[0] + .5 - anchor["x"]) ** 2 + (cell[1] + .5 - anchor["y"]) ** 2,
                        cell[1], cell[0]))
        # Partition a stable list, independent of each client's position or crop state.
        return candidates[self.slot::self.residents]

    def _estimated_satiety(self, now: float) -> float:
        if self.last_inventory_at is None or self.satiety <= 0:
            return max(0.0, self.satiety)
        return max(0.0, self.satiety - max(0.0, now - self.last_inventory_at) / 60.0)

    def _estimated_starvation(self, now: float, satiety: float) -> float:
        if satiety > 0 or self.last_inventory_at is None:
            return 0.0
        return self.starvation_seconds + max(0.0, now - self.last_inventory_at)

    def _move(self, target: tuple[float, float], dt: float) -> dict[str, Any]:
        tx = max(self.bounds[0], min(self.bounds[2], target[0]))
        ty = max(self.bounds[1], min(self.bounds[3], target[1]))
        travel = self.speed * max(0, min(.25, dt))
        dx, dy = tx - self.x, ty - self.y
        if abs(dx) > .01:
            self.facing = "right" if dx > 0 else "left"
            self.x += math.copysign(min(abs(dx), travel), dx)
        elif abs(dy) > .01:
            self.facing = "down" if dy > 0 else "up"
            self.y += math.copysign(min(abs(dy), travel), dy)
        moving = abs(tx - self.x) > .01 or abs(ty - self.y) > .01
        return {"type": "move", "x": round(self.x, 2), "y": round(self.y, 2),
                "facing": self.facing, "moving": moving}

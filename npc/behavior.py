from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Resident:
    id: str
    name: str


RESIDENTS = (
    Resident("xinghe", "杏禾"), Resident("xiling", "汐铃"),
    Resident("shuoye", "朔野"), Resident("xingtai", "星苔"),
    Resident("lisui", "栗穗"), Resident("chengyu", "澄雨"),
    Resident("feixian", "绯弦"), Resident("lingsha", "铃砂"),
    Resident("yuejian", "月见"), Resident("feiyu", "绯羽"),
    Resident("youbai", "柚白"), Resident("canglin", "苍凛"),
    Resident("mainoha", "麦乃"), Resident("sayo", "小夜"), Resident("wakaba", "若叶"),
)


class RandomWalker:
    """Idle, choose a cardinal destination, walk there, then idle again.

    Positions use the same foot anchor as the game. Only world bounds are
    authoritative today; obstacle navigation can replace destination selection
    once the server publishes a collision map.
    """

    DIRECTIONS = (("up", 0, -1), ("down", 0, 1), ("left", -1, 0), ("right", 1, 0))

    def __init__(self, world: dict[str, Any], x: float, y: float,
                 rng: random.Random, speed: float = 40.0):
        self.tile = float(world["tileSize"])
        margin = max(24.0, float(world.get("borderTiles", 0)) * self.tile + self.tile / 2)
        self.min_x = self.min_y = margin
        self.max_x = float(world["width"]) * self.tile - margin
        self.max_y = float(world["height"]) * self.tile - margin
        if self.tile <= 0 or self.max_x <= self.min_x or self.max_y <= self.min_y:
            raise ValueError("World is too small for wandering")
        if not math.isfinite(speed) or speed <= 0:
            raise ValueError("NPC speed must be positive and finite")
        self.rng, self.speed = rng, speed
        self.x = max(self.min_x, min(self.max_x, x))
        self.y = max(self.min_y, min(self.max_y, y))
        self.facing = "down"
        self.target_x, self.target_y = self.x, self.y
        self.phase = "idle"
        self.idle_remaining = self.rng.uniform(0.3, 2.5)

    def _choose_destination(self) -> None:
        choices = []
        for facing, dx, dy in self.DIRECTIONS:
            distance = self.rng.uniform(1, 3) * self.tile
            x = max(self.min_x, min(self.max_x, self.x + dx * distance))
            y = max(self.min_y, min(self.max_y, self.y + dy * distance))
            if math.hypot(x - self.x, y - self.y) >= 1:
                choices.append((facing, x, y))
        if choices:
            self.facing, self.target_x, self.target_y = self.rng.choice(choices)
            self.phase = "walking"
        else:
            self.idle_remaining = 1.0

    def step(self, dt: float) -> dict[str, Any]:
        # A suspended process resumes gently instead of teleporting across town.
        dt = max(0.0, min(0.25, dt)) if math.isfinite(dt) else 0.0
        if self.phase == "idle":
            self.idle_remaining -= dt
            if self.idle_remaining <= 0:
                self._choose_destination()
        else:
            dx, dy = self.target_x - self.x, self.target_y - self.y
            distance = math.hypot(dx, dy)
            travel = min(distance, self.speed * dt)
            if distance:
                self.x += dx / distance * travel
                self.y += dy / distance * travel
            if distance <= travel:
                self.x, self.y = self.target_x, self.target_y
                self.phase = "idle"
                self.idle_remaining = self.rng.uniform(0.7, 3.0)
        return self.message()

    def message(self) -> dict[str, Any]:
        return {"type": "move", "x": round(self.x, 2), "y": round(self.y, 2),
                "facing": self.facing, "moving": self.phase == "walking"}

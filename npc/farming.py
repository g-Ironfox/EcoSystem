from __future__ import annotations

from collections import deque
import math
import uuid
from typing import Any


class WheatFarmer:
    """One field per resident; all crop and machine results come from the server."""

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

    def receive(self, event: dict[str, Any], now: float) -> None:
        """Synchronize observations; queue only events that can change a decision."""
        kind = event.get("type")
        if kind == "machine":
            machine_id, job_id = event.get("machineId"), event.get("jobId")
            state = event.get("state")
            if machine_id and state == "working":
                self.occupied_machines[machine_id] = job_id or ""
            elif machine_id and state in {"complete", "cancelled", "error"}:
                if self.occupied_machines.get(machine_id) in {job_id, ""}:
                    self.occupied_machines.pop(machine_id, None)
            # Progress broadcasts update the observed world, not the NPC policy.
            if state == "working" or event.get("actorId") != self.actor_id:
                return
            self.inbox.append((event, now))
            return
        if kind == "player":
            return
        if kind in {"state", "map", "plot", "inventory", "action_result"}:
            self.inbox.append((event, now))

    def _apply_event(self, event: dict[str, Any], now: float) -> None:
        kind = event.get("type")
        if kind == "state":
            self.plots = dict(event.get("plots", {}))
            self.occupied_machines = dict(event.get("occupiedMachines", {}))
            if "serverTime" in event:
                self.clock_offset = event["serverTime"] / 1000 - now
            self.ready = True
        elif kind == "map":
            self.document = event["map"]
            self.fields = self._fields()
            self.field = None
        elif kind == "plot":
            plot = event["plot"]
            self.plots[f'{plot["x"]},{plot["y"]}'] = plot
            pending = self.pending
            if (pending and pending["kind"] == "plot" and event.get("actorId") == self.actor_id
                    and (plot["x"], plot["y"]) == pending["field"]):
                if pending["action"] in {"seed", "harvest"}:
                    pending["kind"] = "inventory"
                else:
                    self.pending = None
        elif kind == "inventory":
            self.inventory = event["inventory"]
            if self.pending and self.pending["kind"] == "inventory":
                self.pending = None
        elif kind == "machine":
            job = self.job
            if (not job or event.get("actorId") != self.actor_id or event.get("jobId") != job["id"]
                    or event.get("machineId") != job["machine_id"]):
                return
            state = event.get("state")
            if state == "complete":
                self.job = None
                self.batches += 1
                self.pending = {"kind": "inventory", "sent_at": now}
                self.last_error = None
            elif state in {"error", "cancelled"}:
                self.job = None
                self._failed(event.get("message", "机器操作中断"), now)
        elif kind == "action_result":
            self.pending = None
            if event.get("status") == 409 and event.get("machineId"):
                if self.job and self.job["id"] == event.get("jobId"):
                    self.job = None
                self.occupied_machines[event["machineId"]] = ""
                self.last_error = event.get("message", "机器正忙")
                self.retry_at = now
            else:
                self._failed(event.get("message", "动作被拒绝"), now)
    def _failed(self, message: str, now: float) -> None:
        self.last_error = message
        self.phase = "blocked"
        self.retry_at = now + 3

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

    def _plot_action(self, action: str, now: float) -> dict[str, Any]:
        x, y = self.field
        item = {"hoe": "hoe", "seed": "wheat_seed", "water": "water", "harvest": "scythe"}[action]
        self.phase = {"hoe": "tilling", "seed": "sowing", "water": "watering", "harvest": "harvesting"}[action]
        self.pending = {"kind": "plot", "field": self.field, "action": action, "sent_at": now}
        return {"type": "plot", "x": x, "y": y, "action": action, "item_id": item}

    def decide(self, now: float, dt: float) -> list[dict[str, Any]]:
        """The sole policy entry point: consume relevant outcomes, then choose commands."""
        while self.inbox:
            event, received_at = self.inbox.popleft()
            self._apply_event(event, received_at)
        if not self.ready or now < self.retry_at:
            return []
        if self.pending:
            if now - self.pending["sent_at"] > self.ACK_TIMEOUT:
                # Reconnect and resync instead of guessing whether an action committed.
                raise TimeoutError("等待农场动作确认超时")
            return []
        if self.job:
            job = self.job
            machine = next((obj for obj in self.document.get("objects", [])
                            if obj["id"] == job["machine_id"]), None)
            if machine != job["machine"]:
                self.job = None
                self._failed("目标机器已改变", now)
                return [{"type": "machine", "action": "cancel", "machine_id": job["machine_id"], "job_id": job["id"]}]
            self.phase = "threshing"
            if now - job["last_sent"] >= self.HEARTBEAT_SECONDS - 1e-9:
                job["last_sent"] = now
                return [{"type": "machine", "action": "hold", "machine_id": job["machine_id"], "job_id": job["id"]}]
            return []
        # Build candidate actions, then compare their value against travel time.
        # Watering and harvesting protect work already in progress; for optional
        # sowing/tilling, compare farm progress with the value of replenishing seeds.
        terrain = {(cell["x"], cell["y"]): cell["type"]
                   for cell in self.document.get("terrain", [])}
        urgent_tasks = []
        optional_tasks = []
        for cell in self.fields:
            x, y = cell
            plot = self.plots.get(f"{x},{y}", {})
            seed = plot.get("seed")
            action = None
            if seed == "wheat":
                mature = (plot.get("maturesAt") is not None
                          and (now + self.clock_offset) * 1000 >= plot["maturesAt"])
                if mature and self.quantity("scythe"):
                    action = "harvest"
                elif not mature and not plot.get("watered") and self.quantity("water"):
                    action = "water"
            elif not seed and self.quantity("wheat_seed"):
                ground = terrain.get(cell, "grass")
                if plot.get("tilled") or ground == "soil":
                    action = "seed"
                elif ground == "grass" and not plot.get("tilled") and self.quantity("hoe"):
                    action = "hoe"
            if action:
                target = ((x + .5) * self.tile, (y + .5) * self.tile)
                distance = math.hypot(target[0] - self.x, target[1] - self.y)
                task = (distance, y, x, cell, action, target)
                if action in {"water", "harvest"}:
                    urgent_tasks.append(task)
                else:
                    optional_tasks.append(task)

        # Do not defer watering or a ripe harvest for a machine trip. Among
        # optional field work and threshing, compare expected useful work per
        # second, including the machine's occupied processing time.
        if urgent_tasks:
            _, _, _, self.field, action, target = min(urgent_tasks)
            self.phase = "walking_to_field"
            move = self._move(target, dt)
            if move["moving"]:
                return [move]
            self.last_error = None
            return [move, self._plot_action(action, now)]

        seed_count = self.quantity("wheat_seed")
        wheat_count = self.quantity("wheat")
        threshers = [obj for obj in self.document.get("objects", [])
                     if obj["type"] == "thresher" and obj["id"] not in self.occupied_machines]
        machine_tasks = []
        if wheat_count and threshers:
            seed_value = (220 if seed_count == 0 else 155 if seed_count <= 2
                          else 105 if seed_count <= 5 else 75)
            # More wheat makes a trip more worthwhile, with a capped bonus.
            machine_value = seed_value + min(max(0, wheat_count - 1), 3) * 12
            for machine in threshers:
                target = (machine["x"] * self.tile, machine["y"] * self.tile + self.tile / 2)
                distance = math.hypot(target[0] - self.x, target[1] - self.y)
                eta = distance / max(self.speed, 1)
                # Threshing takes about ten seconds; account for it so nearby
                # sowing can win when the seed supply is healthy.
                score = machine_value / (1 + eta + 10)
                machine_tasks.append((score, -distance, machine, target))

        farm_candidates = []
        for distance, y, x, cell, action, target in optional_tasks:
            eta = distance / max(self.speed, 1)
            value = 90 if action == "seed" else 38
            score = value / (1 + eta)
            farm_candidates.append((score, -distance, "field", cell, action, target))
        for score, neg_distance, machine, target in machine_tasks:
            farm_candidates.append((score, neg_distance, "machine", machine, None, target))

        if farm_candidates:
            _, _, kind, destination, action, target = max(farm_candidates,
                key=lambda candidate: (candidate[0], candidate[1]))
            move = self._move(target, dt)
            if move["moving"]:
                self.phase = "walking_to_machine" if kind == "machine" else "walking_to_field"
                if kind == "field":
                    self.field = destination
                return [move]
            if kind == "machine":
                machine = destination
                job_id = uuid.uuid4().hex
                self.job = {"id": job_id, "machine_id": machine["id"], "machine": dict(machine),
                            "sent_at": now, "last_sent": now}
                self.phase = "threshing"
                return [move, {"type": "machine", "action": "start",
                               "machine_id": machine["id"], "job_id": job_id}]
            self.field = destination
            self.last_error = None
            return [move, self._plot_action(action, now)]

        # No field action is currently possible and the machines are busy (or
        # there is no wheat to process). Drift back to an assigned plot instead
        # of standing in the machine approach lane.
        if self.fields:
            self.field = min(self.fields, key=lambda cell: math.hypot(
                (cell[0] + .5) * self.tile - self.x,
                (cell[1] + .5) * self.tile - self.y))
            x, y = self.field
            target = ((x + .5) * self.tile, (y + .5) * self.tile)
            if math.hypot(target[0] - self.x, target[1] - self.y) > 2:
                self.phase = "growing" if self.plots.get(f"{x},{y}", {}).get("seed") else "waiting_field"
                return [self._move(target, dt)]

        if not self.fields:
            self.phase = "waiting_field"
        elif any(self.plots.get(f"{x},{y}", {}).get("seed") == "wheat" for x, y in self.fields):
            self.phase = "growing"
        elif not self.quantity("wheat_seed"):
            self.phase = "waiting_seeds"
        else:
            self.phase = "waiting_tools"
        return []

    def step(self, now: float, dt: float) -> list[dict[str, Any]]:
        """Compatibility alias; new runtime code calls decide()."""
        return self.decide(now, dt)

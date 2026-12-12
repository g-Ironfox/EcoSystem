from __future__ import annotations

from collections import deque
import math
import uuid
from typing import Any


class WheatFarmer:
    """One field per resident; all crop and machine results come from the server."""

    HEARTBEAT_SECONDS = 0.2
    ACK_TIMEOUT = 3.0
    FOOD_ITEM = "bread"
    FOOD_CHAIN = (
        ("dough", "oven", "bread"),
        ("flour", "prep-board", "dough"),
        ("wheat_seed", "stone-mill", "flour"),
        ("wheat", "thresher", "wheat_seed"),
    )
    MACHINE_RECIPES = {
        "thresher": {"input": "wheat", "output": "wheat_seed", "duration": 10.0},
        "stone-mill": {"input": "wheat_seed", "output": "flour", "duration": 10.0},
        "prep-board": {"input": "flour", "output": "dough", "duration": 10.0},
        "oven": {"input": "dough", "output": "bread", "duration": 15.0},
    }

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

    def _storage_target(self) -> tuple[str, float, float] | None:
        crates = [obj for obj in self.document.get("objects", []) if obj["type"] == "crate"]
        if not crates:
            return None
        crate = crates[(self.slot + self.storage_offset) % len(crates)]
        return crate["id"], crate["x"] * self.tile, crate["y"] * self.tile

    def _needs_storage(self) -> bool:
        slots = self.inventory.get("slots", [])
        used = sum(slot is not None for slot in slots)
        if used < 18:
            return False
        return any(slot and slot["itemId"] not in {"hoe", "water", "scythe", "bread", "turnip_seed", "wheat_seed"}
                   for slot in slots)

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

    def _choose_field(self) -> tuple[int, int] | None:
        """Pick the nearest assigned field for compatibility and idle routing."""
        if not self.fields:
            self.field = None
            return None
        self.field = min(self.fields, key=lambda cell: math.hypot(
            (cell[0] + .5) * self.tile - self.x,
            (cell[1] + .5) * self.tile - self.y))
        return self.field

    def receive(self, event: dict[str, Any], now: float) -> None:
        """Synchronize observations; queue only events that can change a decision."""
        kind = event.get("type")
        if kind == "machine":
            machine_id, job_id = event.get("machineId"), event.get("jobId")
            state = event.get("state")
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
            self.machine_observations = {}
            for machine_id, task in event.get("machineTasks", {}).items():
                if task.get("state") == "working":
                    self.machine_observations[machine_id] = {
                        "job_id": task.get("jobId", ""),
                        "elapsed_ms": float(task.get("elapsedMs", 0)),
                        "duration_ms": float(task.get("durationMs", 0)),
                        "seen_at": now,
                    }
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
            self.satiety = float(self.inventory.get("satiety", 100))
            self.starvation_seconds = float(self.inventory.get("starvationSeconds", 0))
            self.starvation_limit = float(self.inventory.get("starvationLimitSeconds", 600))
            self.last_inventory_at = now
            if self.pending and self.pending["kind"] == "inventory":
                self.pending = None
        elif kind == "machine":
            machine_id, job_id, state = event.get("machineId"), event.get("jobId"), event.get("state")
            if machine_id and state == "working":
                self.occupied_machines[machine_id] = job_id or ""
                self.machine_observations[machine_id] = {
                    "job_id": job_id or "", "elapsed_ms": float(event.get("elapsedMs", 0)),
                    "duration_ms": float(event.get("durationMs", 0)), "seen_at": now,
                }
            elif machine_id and state in {"complete", "cancelled", "error"}:
                if self.occupied_machines.get(machine_id) in {job_id, ""}:
                    self.occupied_machines.pop(machine_id, None)
                    self.machine_observations.pop(machine_id, None)
            if state == "working" or event.get("actorId") != self.actor_id:
                return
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
                self.occupied_machines.pop(event["machineId"], None)
                self.machine_observations.pop(event["machineId"], None)
                self.last_error = event.get("message", "机器正忙")
                # Several NPCs can decide in the same heartbeat before the
                # winner's broadcast arrives. Back off instead of retrying the
                # same contested machine on every tick.
                self.retry_at = now + 2.0
            else:
                message = event.get("message", "动作被拒绝")
                if "箱子" in message or "存入" in message or "移动" in message:
                    crates = [obj for obj in self.document.get("objects", []) if obj["type"] == "crate"]
                    if crates:
                        self.storage_offset = (self.storage_offset + 1) % len(crates)
                    self.last_error = message
                    self.phase = "walking_to_storage"
                    self.retry_at = now + .2
                else:
                    self._failed(message, now)

    def _estimated_satiety(self, now: float) -> float:
        if self.last_inventory_at is None or self.satiety <= 0:
            return max(0.0, self.satiety)
        return max(0.0, self.satiety - max(0.0, now - self.last_inventory_at) / 60.0)

    def _estimated_starvation(self, now: float, satiety: float) -> float:
        if satiety > 0 or self.last_inventory_at is None:
            return 0.0
        return self.starvation_seconds + max(0.0, now - self.last_inventory_at)

    def _machine_wait(self, machine_id: str, now: float) -> float | None:
        """Return predicted wait; None means the machine is occupied but unknown."""
        if machine_id not in self.occupied_machines:
            return 0.0
        observation = self.machine_observations.get(machine_id)
        if not observation or observation["duration_ms"] <= 0:
            return None
        elapsed = observation["elapsed_ms"] + max(0.0, now - observation["seen_at"]) * 1000
        return max(0.0, (observation["duration_ms"] - elapsed) / 1000)

    def _food_machine_plan(self) -> tuple[str, str, str] | None:
        """Choose the next missing bread-chain step, preserving planting seed."""
        if self.quantity(self.FOOD_ITEM):
            return None
        reserved_seed = max(1, min(2, len(self.fields)))
        for input_item, machine_type, output_item in self.FOOD_CHAIN:
            quantity = self.quantity(input_item)
            if input_item == "wheat_seed":
                quantity -= reserved_seed
            if quantity > 0:
                return input_item, machine_type, output_item
        return None

    def _eat_if_needed(self, now: float) -> dict[str, Any] | None:
        satiety = self._estimated_satiety(now)
        starvation = self._estimated_starvation(now, satiety)
        remaining = self.starvation_limit - starvation
        if self.quantity(self.FOOD_ITEM) and (satiety <= 65 or remaining <= 120):
            self.phase = "eating"
            self.pending = {"kind": "inventory", "sent_at": now}
            return {"type": "eat", "item_id": self.FOOD_ITEM}
        return None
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
        if self.last_inventory_at is None:
            self.last_inventory_at = now
        if self.inventory.get("lifeState") == "dead":
            self.phase = "dead"
            return []
        if self.pending:
            if now - self.pending["sent_at"] > self.ACK_TIMEOUT:
                # Reconnect and resync instead of guessing whether an action committed.
                raise TimeoutError("等待农场动作确认超时")
            return []
        food_action = self._eat_if_needed(now)
        if food_action:
            return [food_action]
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
        storage_target = self._storage_target()
        if storage_target and self._needs_storage():
            storage_id, storage_x, storage_y = storage_target
            move = self._move((storage_x, storage_y), dt)
            if move["moving"]:
                self.phase = "walking_to_storage"
                return [move]
            self.phase = "storing"
            self.pending = {"kind": "inventory", "sent_at": now}
            return [move, {"type": "storage", "action": "deposit_all", "storage_id": storage_id}]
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

        machine_tasks = []
        satiety = self._estimated_satiety(now)
        starvation = self._estimated_starvation(now, satiety)
        food_urgent = satiety <= 45 or self.starvation_limit - starvation <= 180
        # Start the chain before the character is in immediate danger, but let
        # normal crop work dominate while the reserve is still comfortable.
        food_plan = self._food_machine_plan() if satiety <= 80 or food_urgent else None
        if food_plan:
            input_item, machine_type, output_item = food_plan
            recipe = self.MACHINE_RECIPES[machine_type]
            for machine in self.document.get("objects", []):
                if machine["type"] != machine_type:
                    continue
                wait = self._machine_wait(machine["id"], now)
                if wait is None:
                    continue
                target = (machine["x"] * self.tile, machine["y"] * self.tile + self.tile / 2)
                distance = math.hypot(target[0] - self.x, target[1] - self.y)
                eta = distance / max(self.speed, 1)
                # A known busy machine can still be worth approaching when it
                # is expected to finish before the NPC arrives. The server is
                # authoritative; a stale prediction is handled by the 409 path.
                if wait > eta + 1.0:
                    continue
                projected_wait = max(0.0, wait - eta)
                base_value = 4000 if food_urgent else 2500
                score = base_value / (1 + eta + projected_wait + recipe["duration"])
                machine_tasks.append((score, -distance, machine, target, machine_type, input_item, output_item))
        else:
            # Once a bread reserve exists, keep the old wheat-to-seed loop
            # running so NPCs continue to expand their food supply.
            wheat_count = self.quantity("wheat")
            threshers = [obj for obj in self.document.get("objects", [])
                         if obj["type"] == "thresher"]
            if wheat_count:
                seed_value = (220 if self.quantity("wheat_seed") == 0 else
                              155 if self.quantity("wheat_seed") <= 2 else
                              105 if self.quantity("wheat_seed") <= 5 else 75)
                machine_value = seed_value + min(max(0, wheat_count - 1), 3) * 12
                for machine in threshers:
                    wait = self._machine_wait(machine["id"], now)
                    if wait is None:
                        continue
                    target = (machine["x"] * self.tile, machine["y"] * self.tile + self.tile / 2)
                    distance = math.hypot(target[0] - self.x, target[1] - self.y)
                    eta = distance / max(self.speed, 1)
                    projected_wait = max(0.0, wait - eta)
                    score = machine_value / (1 + eta + projected_wait + 10)
                    machine_tasks.append((score, -distance, machine, target, "thresher", "wheat", "wheat_seed"))

        farm_candidates = []
        for distance, y, x, cell, action, target in optional_tasks:
            eta = distance / max(self.speed, 1)
            value = 90 if action == "seed" else 38
            score = value / (1 + eta)
            farm_candidates.append((score, -distance, "field", cell, action, target))
        for score, neg_distance, machine, target, machine_type, input_item, output_item in machine_tasks:
            farm_candidates.append((score, neg_distance, "machine", machine, machine_type, target))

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
                machine_type = action
                self.job = {"id": job_id, "machine_id": machine["id"], "machine": dict(machine),
                            "machine_type": machine_type,
                            "sent_at": now, "last_sent": now}
                self.phase = "threshing" if machine_type == "thresher" else f"working_{machine_type}"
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

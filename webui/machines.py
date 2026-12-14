"""Server-owned timing, reach and inventory recipes for held farm machines."""
from dataclasses import dataclass
import json
import math
from pathlib import Path

RULES = json.loads((Path(__file__).parent / "frontend/src/assets/thresher-rules.json").read_text(encoding="utf-8"))
DURATION_MS = RULES["thresher"]["durationMs"]
MACHINE_TYPES = {key: key for key, value in RULES.items() if isinstance(value, dict) and "input" in value and "output" in value}


def machine_rules(machine_type):
    key = MACHINE_TYPES.get(machine_type)
    if key is None:
        raise MachineError("这台机器暂时无法操作")
    return RULES[key]


def machine_recipe(machine_type):
    recipe = machine_rules(machine_type)
    return tuple((item, -quantity) for item, quantity in recipe["input"].items()) + tuple(recipe["output"].items())


RECIPE = machine_recipe("thresher")  # Backward compatibility for existing integrations.


class MachineError(ValueError):
    pass


@dataclass
class MachineJob:
    job_id: str
    machine_id: str
    actor_id: str
    source: str | None
    x: float
    y: float
    machine_x: float
    machine_y: float
    last_hold: float
    elapsed_ms: float = 0
    machine_type: str = "thresher"
    duration_ms: int = DURATION_MS
    recipe: tuple = ()
    last_progress_broadcast: float = 0
    satiety_cost: int = 0


def machine_in_reach(document, player, machine_id):
    machine = next((obj for obj in document["objects"] if obj["id"] == machine_id and obj["type"] in MACHINE_TYPES), None)
    if machine is None:
        raise MachineError("这台机器已不在这里")
    if math.hypot(player["x"] - machine["x"] * 32, player["y"] - (machine["y"] * 32 - 16)) > RULES["rangePixels"]:
        raise MachineError(f"请靠近{machine_rules(machine['type'])['name']}再操作")
    return machine


def start_job(document, player, machine_id, job_id, source, now):
    machine = machine_in_reach(document, player, machine_id)
    if player.get("moving"):
        raise MachineError(f"停下脚步后再操作{machine_rules(machine['type'])['name']}")
    definition = machine_rules(machine["type"])
    duration = definition["durationMs"]
    return MachineJob(job_id, machine_id, player["id"], source, player["x"], player["y"], machine["x"], machine["y"], now, machine_type=machine["type"], duration_ms=duration, recipe=machine_recipe(machine["type"]))


def advance_job(job, document, player, now):
    machine = machine_in_reach(document, player, job.machine_id)
    if player.get("moving") or (player["x"], player["y"]) != (job.x, job.y):
        raise MachineError(f"已中断{machine_rules(job.machine_type)['name']}操作，材料没有消耗")
    if (machine["type"], machine["x"], machine["y"]) != (job.machine_type, job.machine_x, job.machine_y):
        raise MachineError(f"{machine_rules(job.machine_type)['name']}位置已改变，请重新操作")
    gap_ms = (now - job.last_hold) * 1000
    if gap_ms < 0 or gap_ms > RULES["holdTimeoutMs"]:
        raise MachineError("操作已中断，请重新按住交互")
    job.elapsed_ms = min(job.duration_ms, job.elapsed_ms + gap_ms)
    job.last_hold = now
    return job.elapsed_ms >= job.duration_ms


def job_event(job, state="working", message=None, actor_name=None):
    event = {"type": "machine", "actorId": job.actor_id, "machineId": job.machine_id,
             "jobId": job.job_id, "machineType": job.machine_type, "state": state,
             "elapsedMs": job.elapsed_ms, "durationMs": job.duration_ms}
    if actor_name:
        event["actorName"] = actor_name
    if message:
        event["message"] = message
    return event

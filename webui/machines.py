"""Server-owned timing, reach and inventory recipe for held thresher interactions."""
from dataclasses import dataclass
import json
import math
from pathlib import Path

RULES = json.loads((Path(__file__).parent / "frontend/src/assets/thresher-rules.json").read_text(encoding="utf-8"))
DURATION_MS = RULES["durationMs"]
RECIPE = tuple((item, -quantity) for item, quantity in RULES["input"].items()) + tuple(RULES["output"].items())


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


def machine_in_reach(document, player, machine_id):
    machine = next((obj for obj in document["objects"] if obj["id"] == machine_id and obj["type"] == "thresher"), None)
    if machine is None:
        raise MachineError("这台脱粒机已不在这里")
    if math.hypot(player["x"] - machine["x"] * 32, player["y"] - (machine["y"] * 32 - 16)) > RULES["rangePixels"]:
        raise MachineError("请靠近脱粒机再操作")
    return machine


def start_job(document, player, machine_id, job_id, source, now):
    machine = machine_in_reach(document, player, machine_id)
    if player.get("moving"):
        raise MachineError("停下脚步后再操作脱粒机")
    return MachineJob(job_id, machine_id, player["id"], source, player["x"], player["y"], machine["x"], machine["y"], now)


def advance_job(job, document, player, now):
    machine = machine_in_reach(document, player, job.machine_id)
    if player.get("moving") or (player["x"], player["y"]) != (job.x, job.y):
        raise MachineError("已中断脱粒，小麦没有消耗")
    if (machine["x"], machine["y"]) != (job.machine_x, job.machine_y):
        raise MachineError("脱粒机位置已改变，请重新操作")
    gap_ms = (now - job.last_hold) * 1000
    if gap_ms < 0 or gap_ms > RULES["holdTimeoutMs"]:
        raise MachineError("操作已中断，请重新按住交互")
    job.elapsed_ms = min(DURATION_MS, job.elapsed_ms + gap_ms)
    job.last_hold = now
    return job.elapsed_ms >= DURATION_MS


def job_event(job, state="working", message=None):
    event = {"type": "machine", "actorId": job.actor_id, "machineId": job.machine_id,
             "jobId": job.job_id, "state": state, "elapsedMs": job.elapsed_ms, "durationMs": DURATION_MS}
    if message:
        event["message"] = message
    return event

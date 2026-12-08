"""Pure tile state machine. Inventory and room commits belong to the caller."""
from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

RULES = json.loads((Path(__file__).parent / "frontend/src/assets/plot-rules.json").read_text(encoding="utf-8"))
ACTIONS = frozenset(RULES["states"]["empty"])
SEED_CROPS = {"turnip_seed": "turnip", "wheat_seed": "wheat"}


class PlotError(ValueError):
    pass


def terrain_at(document, x, y):
    return next((cell["type"] for cell in document["terrain"] if cell["x"] == x and cell["y"] == y), "grass")


def effective_plot(terrain, plot):
    result = dict(plot)
    rule = RULES["terrain"][terrain]
    if not rule["cultivable"]:
        return {"x": plot["x"], "y": plot["y"]}
    if rule["permanentSoil"]:
        result["tilled"] = True
    return result


def plot_state(terrain, plot, now_ms):
    if not RULES["terrain"][terrain]["cultivable"]:
        return "blocked"
    plot = effective_plot(terrain, plot)
    if not plot.get("tilled"):
        return "untilled"
    if not plot.get("seed"):
        return "empty"
    if plot.get("maturesAt") is not None and now_ms >= plot["maturesAt"]:
        return "mature"
    return "planted"


@dataclass(frozen=True)
class PlotTransition:
    plot: dict[str, Any]
    state: str
    message: str
    item: str | None = None
    delta: int = 0


def interact(terrain, plot, action, *, now_ms, growth_ms, seed_id="turnip_seed"):
    """Plan a transition without mutating the input or consuming any inventory."""
    if not isinstance(action, str) or action not in ACTIONS:
        raise PlotError("Unknown plot action")
    state = plot_state(terrain, plot, now_ms)
    if state == "blocked":
        raise PlotError(RULES["terrain"][terrain]["error"])
    if action == "seed" and seed_id not in SEED_CROPS:
        raise PlotError("未知的种子")
    transition = RULES["states"][state][action]
    if "error" in transition:
        message = transition.get("unwateredError") if not plot.get("maturesAt") else None
        raise PlotError(message or transition["error"])
    result = effective_plot(terrain, plot)
    message = transition["message"]
    if action == "hoe":
        result["tilled"] = RULES["terrain"][terrain]["permanentSoil"] or transition["next"] == "empty"
        if not result["tilled"]:
            result.pop("watered", None)
        if RULES["terrain"][terrain]["permanentSoil"]:
            message = RULES["permanentSoilMessage"]
    elif action == "water":
        result["watered"] = True
    elif action == "seed":
        crop_id = SEED_CROPS[seed_id]
        crop_name = "小麦" if crop_id == "wheat" else "芜菁"
        result["seed"] = crop_id
        transition = dict(transition, item=seed_id, delta=-1, message=f"播下了 1 颗{crop_name}种子")
    elif action == "harvest":
        crop_id = plot.get("seed", "turnip")
        crop_name = "小麦" if crop_id == "wheat" else "芜菁"
        transition = dict(transition, item=crop_id, message=f"收获了 1 份{crop_name}，已放入背包")
        for field in ("seed", "watered", "maturesAt"):
            result.pop(field, None)
    if result.get("seed") and result.get("watered") and result.get("maturesAt") is None:
        result["maturesAt"] = now_ms + growth_ms
    return PlotTransition(result, plot_state(terrain, result, now_ms), message,
                          transition.get("item"), transition.get("delta", 0))


def changed_terrain(before, after):
    old = {(cell["x"], cell["y"]): cell["type"] for cell in before["terrain"]}
    new = {(cell["x"], cell["y"]): cell["type"] for cell in after["terrain"]}
    return {f"{x},{y}" for x, y in old.keys() | new.keys() if old.get((x, y), "grass") != new.get((x, y), "grass")}

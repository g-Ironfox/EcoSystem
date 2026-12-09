"""Validated static map format shared by the editor, storage and game clients."""
from copy import deepcopy
import math
from pathlib import Path
from typing import Literal
import json

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

ASSET_DIR = Path(__file__).parent / "frontend" / "src" / "assets"
CATALOG = json.loads((ASSET_DIR / "map-catalog.json").read_text(encoding="utf-8"))


class MapModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class TerrainCell(MapModel):
    x: StrictInt = Field(ge=1, le=70)
    y: StrictInt = Field(ge=1, le=46)
    type: Literal["path", "water", "soil"]


class MapObject(MapModel):
    id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    type: str
    x: float = Field(ge=1, lt=71, strict=True)
    y: float = Field(ge=1, lt=47, strict=True)

    @model_validator(mode="after")
    def known_type(self):
        if self.type not in CATALOG:
            raise ValueError("Unknown map object type")
        return self


class MapDocument(MapModel):
    version: Literal[1]
    name: str = Field(min_length=1, max_length=40)
    width: Literal[72]
    height: Literal[48]
    tileSize: Literal[32]
    borderTiles: Literal[1]
    terrain: list[TerrainCell] = Field(max_length=3220)
    objects: list[MapObject] = Field(max_length=1500)

    @model_validator(mode="after")
    def unique_entries(self):
        if not self.name.strip():
            raise ValueError("Map name cannot be blank")
        if len({(cell.x, cell.y) for cell in self.terrain}) != len(self.terrain):
            raise ValueError("Duplicate terrain coordinates")
        if len({obj.id for obj in self.objects}) != len(self.objects):
            raise ValueError("Duplicate object IDs")
        return self


class MapSave(MapModel):
    map: MapDocument
    expectedRevision: StrictInt = Field(ge=0)


DEFAULT_MAP = MapDocument.model_validate_json((ASSET_DIR / "default-map.json").read_text(encoding="utf-8")).model_dump()


def with_starter_thresher(document):
    """Add the prototype once while preserving saved map contents and prop footprints."""
    if any(obj["type"] == "thresher" for obj in document["objects"]) or len(document["objects"]) >= 1500:
        return document
    assemblies = json.loads((ASSET_DIR / "assemblies.json").read_text(encoding="utf-8"))
    occupied = set()
    for obj in document["objects"]:
        assembly = assemblies.get(obj["type"])
        width, height = (assembly["width"], assembly["height"]) if assembly else (32, 32)
        offset_y = height - 8 if assembly else height / 2 if obj["type"] in {"lily", "ripples"} else height
        left, top = obj["x"] - width / 64, obj["y"] - offset_y / 32
        occupied.update((x, y) for x in range(math.floor(left), math.ceil(left + width / 32))
                        for y in range(math.floor(top), math.ceil(top + height / 32)))
    terrain = {(cell["x"], cell["y"]) for cell in document["terrain"]}
    candidates = sorted(((x, y) for y in range(1, 46) for x in range(1, 71)), key=lambda cell: (cell[0] - 10) ** 2 + (cell[1] - 7) ** 2)
    location = next((cell for cell in candidates if cell not in occupied and cell not in terrain), None)
    if location is None:
        return document
    result = deepcopy(document)
    ids = {obj["id"] for obj in result["objects"]}
    machine_id = "starter-thresher"
    suffix = 1
    while machine_id in ids:
        machine_id = f"starter-thresher-{suffix}"
        suffix += 1
    x, y = location
    result["objects"].append({"id": machine_id, "type": "thresher", "x": x + .5, "y": y + 1})
    return result

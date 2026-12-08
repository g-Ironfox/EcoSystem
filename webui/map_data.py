"""Validated static map format shared by the editor, storage and game clients."""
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

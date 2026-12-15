"""Room-local gameplay overrides. A missing override uses the server default."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field
from psycopg.types.json import Jsonb

from world_time import DEFAULT_MINUTE_MS

Seconds = Annotated[int, Field(strict=True, ge=1, le=86400)]
Task = Literal["hoe", "seed", "water", "harvest", "thresher", "stone-mill", "prep-board", "oven"]
SatietyCost = Annotated[int, Field(strict=True, ge=0, le=100)]
OnlineRate = Annotated[int, Field(strict=True, ge=0, le=60)]


class GameSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    growth_seconds: Seconds
    starvation_seconds: Seconds
    thresher_seconds: Seconds
    stone_mill_seconds: Seconds
    prep_board_seconds: Seconds
    oven_seconds: Seconds
    task_costs: dict[Task, SatietyCost] = Field(default_factory=dict)
    online_satiety_per_minute: OnlineRate = 1
    world_minute_ms: Annotated[int, Field(strict=True, ge=100, le=60000)] = DEFAULT_MINUTE_MS


def read_overrides(connection):
    row = connection.execute("SELECT body FROM game_settings WHERE singleton").fetchone()
    return row["body"] if row else {}


def write_overrides(connection, settings):
    connection.execute("""INSERT INTO game_settings (singleton, body) VALUES (TRUE, %s)
        ON CONFLICT (singleton) DO UPDATE SET body = EXCLUDED.body""", (Jsonb(settings),))

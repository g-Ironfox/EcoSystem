"""Redis contract shared by the manager and the NPC supervisor."""
import json
import os

from pydantic import BaseModel, ConfigDict, Field, field_validator
from redis.asyncio import Redis

from .behavior import RESIDENTS

COMMANDS = 'npc:commands'


class Config(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, allow_inf_nan=False)
    enabled: bool
    room: str = Field(pattern=r'^[A-Za-z0-9_.-]{1,64}$')
    speed: float = Field(gt=0, le=200)
    tick_hz: float = Field(ge=1, le=30)
    seed: int = Field(ge=-(2**53-1), le=2**53-1)

    @field_validator('room')
    @classmethod
    def valid_room(cls, value):
        if value in ('.', '..'):
            raise ValueError('Invalid room')
        return value


def connection_options():
    return dict(host=os.getenv('REDIS_HOST', 'redis'), port=int(os.getenv('REDIS_PORT', '6379')),
                decode_responses=True, socket_connect_timeout=2, socket_timeout=5)


def client():
    return Redis(**connection_options())


async def snapshot(db):
    async with db.pipeline() as pipe:
        for resident in RESIDENTS:
            pipe.hmget(f'npc:config:{resident.id}', 'body', 'version')
            pipe.get(f'npc:status:{resident.id}')
        values = iter(await pipe.execute())
    rows = []
    for resident in RESIDENTS:
        body, version = next(values)
        status = next(values)
        rows.append(dict(id=resident.id, name=resident.name, version=int(version or 0),
                         config=Config.model_validate_json(body) if body else None,
                         status=json.loads(status) if status else None))
    return rows

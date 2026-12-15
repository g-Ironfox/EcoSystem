"""Redis contract shared by the manager and the NPC supervisor."""
import json
import os

from pydantic import BaseModel, ConfigDict, Field, field_validator
from redis.asyncio import Redis

from .behavior import RESIDENTS
from .vendor import aglang

COMMANDS = 'npc:commands'
MAX_ALGORITHM_LENGTH = 32_000
ACTION_TYPE = aglang.AgType.struct('Action')
DECIDE_PARAMS = (
    aglang.AgType.pointer(aglang.AgType.struct('Event', const=True)), aglang.AgType.int(),
    aglang.AgType.struct('View'),
    aglang.AgType.pointer(aglang.AgType.struct('Field', const=True)), aglang.AgType.int(),
    aglang.AgType.pointer(aglang.AgType.struct('Object', const=True)), aglang.AgType.int(),
    aglang.AgType.pointer(aglang.AgType.struct('Memory')),
)

def validate_algorithm(source: str) -> None:
    if len(source) > MAX_ALGORITHM_LENGTH:
        raise ValueError(f'AgLang 算法不能超过 {MAX_ALGORITHM_LENGTH} 个字符')
    if not source.strip():
        return
    try:
        aglang.compile(source)._resolve('decide', DECIDE_PARAMS, ACTION_TYPE)
    except aglang.AgError as exc:
        raise ValueError(f'AgLang 编译失败：{exc}') from exc


class Config(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, allow_inf_nan=False)
    enabled: bool
    room: str = Field(pattern=r'^[A-Za-z0-9_.-]{1,64}$')
    speed: float = Field(gt=0, le=200)
    tick_hz: float = Field(ge=1, le=30)
    seed: int = Field(ge=-(2**53-1), le=2**53-1)
    algorithm: str = Field(default='', max_length=MAX_ALGORITHM_LENGTH)

    @field_validator('algorithm')
    @classmethod
    def valid_algorithm(cls, value):
        validate_algorithm(value)
        return value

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
            pipe.hmget(f'npc:iteration:{resident.id}', 'token', 'phase')
        values = iter(await pipe.execute())
    rows = []
    for resident in RESIDENTS:
        body, version = next(values)
        status = next(values)
        token, phase = next(values)
        rows.append(dict(iteration=token, phase=phase, id=resident.id, name=resident.name, version=int(version or 0),
                         config=Config.model_validate_json(body) if body else None,
                         status=json.loads(status) if status else None))
    return rows

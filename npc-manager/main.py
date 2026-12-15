from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
from urllib.request import urlopen
from typing import Literal

from iteration import DEFAULT, Iterations

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from redis.exceptions import RedisError, WatchError
from starlette.concurrency import run_in_threadpool

from npc.control import COMMANDS, RESIDENTS, Config, client, snapshot

STATIC = Path(__file__).parent / 'static'
ROOMS = os.getenv('GAME_HTTP_URL', 'http://webui:8000').rstrip('/') + '/api/admin/rooms'
DEFAULT_ALGORITHM = DEFAULT
GAME_UI_URL = os.getenv('GAME_UI_URL', 'http://127.0.0.1:8077').rstrip('/')


class TaskPromptUpdate(BaseModel):
    prompt: str = Field(min_length=30, max_length=12000)


@asynccontextmanager
async def lifespan(app):
    async with client() as db:
        app.state.db = db
        app.state.iterations = Iterations(db)
        try:
            yield
        finally:
            await app.state.iterations.close()


app = FastAPI(title='Little Acre · NPC Manager', lifespan=lifespan)
app.mount('/static', StaticFiles(directory=STATIC))


@app.middleware('http')
async def local_writes(request: Request, call_next):
    if request.method in ('PUT', 'POST') and request.headers.get('origin') not in (None, str(request.base_url).rstrip('/')):
        return JSONResponse({'detail': '禁止跨站写入'}, status_code=403)
    response = await call_next(request)
    response.headers['Cache-Control'] = 'no-store'
    return response


@app.exception_handler(RedisError)
async def redis_error(request, exc):
    return JSONResponse({'detail': 'Redis 暂时不可用'}, status_code=503)


@app.get('/')
def index():
    return FileResponse(STATIC / 'index.html')


@app.get('/api/health')
async def health():
    await app.state.db.ping()
    return {'status': 'ok'}


@app.get('/api/ui-config')
def ui_config():
    return {'game_url': GAME_UI_URL}


@app.get('/api/algorithm/default')
def default_algorithm():
    return {'source': DEFAULT_ALGORITHM.read_text(encoding='utf-8')}


@app.get('/api/npcs')
async def npcs():
    return await snapshot(app.state.db)


@app.get('/api/npcs/{npc_id}/logs')
async def npc_logs(npc_id: str, limit: int = Query(150, ge=1, le=200),
                   day: int | None = Query(None, ge=1),
                   before: str = Query('', pattern=r'^(?:[0-9]{1,20}-[0-9]{1,20})?$')):
    if npc_id not in {r.id for r in RESIDENTS}:
        raise HTTPException(404, '未知住民')
    stream = f'npc:activity:{npc_id}'
    cursor = f'({before}' if before else '+'
    entries = []
    # A resident can change rooms, so game days need not be consecutive or monotonic.
    batch_size = limit if day is None else 200
    while len(entries) < limit:
        rows = await app.state.db.xrevrange(stream, max=cursor, count=batch_size)
        for key, fields in rows:
            entry = json.loads(fields['entry'])
            ms = entry.get('game_ms')
            if day is not None and (ms is None or ms // 86_400_000 + 1 != day):
                continue
            entries.append(dict(entry, id=key))
            if len(entries) == limit:
                break
        if len(rows) < batch_size:
            break
        cursor = '(' + rows[-1][0]
    return entries


@app.get('/api/rooms')
def rooms():
    try:
        with urlopen(ROOMS, timeout=3) as response:
            return [r['room_id'] for r in json.load(response) if r['active']]
    except (OSError, ValueError, KeyError) as exc:
        raise HTTPException(503, '无法获取游戏房间') from exc


@app.put('/api/npcs/{npc_id}')
async def update(npc_id: str, config: Config, version: int):
    if npc_id not in {r.id for r in RESIDENTS}:
        raise HTTPException(404, '未知住民')
    if config.enabled and config.room not in await run_in_threadpool(rooms):
        raise HTTPException(422, '房间不存在或已停用')
    key = f'npc:config:{npc_id}'
    try:
        async with app.state.db.pipeline() as pipe:
            session = f'npc:iteration:{npc_id}'
            await pipe.watch(key, session)
            if await pipe.hget(session, 'token'):
                raise HTTPException(409, '请先结束自迭代')
            body, current = await pipe.hmget(key, 'body', 'version')
            if not body or int(current or 0) != version:
                raise HTTPException(409, '配置已变化，请重新打开编辑器')
            pipe.multi()
            pipe.hset(key, mapping={'body': config.model_dump_json(), 'version': version + 1})
            pipe.rpush(COMMANDS, npc_id)
            await pipe.execute()
    except WatchError as exc:
        raise HTTPException(409, '配置已变化，请重新打开编辑器') from exc
    return {'version': version + 1}


@app.get('/api/npcs/{npc_id}/iteration')
async def iteration_status(npc_id: str):
    if npc_id not in {r.id for r in RESIDENTS}:
        raise HTTPException(404, '未知住民')
    return await app.state.iterations.read(npc_id)


@app.get('/api/iteration-prompt')
async def read_iteration_prompt():
    return {'prompt': await app.state.iterations.read_prompt()}


@app.put('/api/iteration-prompt')
async def save_iteration_prompt(body: TaskPromptUpdate):
    prompt = await app.state.iterations.save_prompt(body.prompt)
    return {'prompt': prompt}


@app.post('/api/npcs/{npc_id}/iteration/{action}')
async def iterate(npc_id: str, action: Literal['start', 'approve', 'cancel'], version: int, token: str = ''):
    return await app.state.iterations.command(npc_id, action, version, token)

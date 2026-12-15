from __future__ import annotations

import asyncio
import json
import logging
import math
import os
import re
import time
from functools import partial
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, get_args

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from fastapi import APIRouter, Depends
from psycopg.types.json import Jsonb
import worlds
from starlette.concurrency import run_in_threadpool

from database import db_session, execute, registry_session
from nutrition import STARVATION_DEATH_SECONDS, life_state
from world_time import DEFAULT_MINUTE_MS, WorldTime
from game_settings import GameSettings, Task, write_overrides
from map_data import DEFAULT_MAP, MapSave, with_starter_thresher, with_starter_stone_mill, with_starter_bakery
from plots import ACTIONS, PlotError, changed_terrain, interact, terrain_at
from inventory import GROWTH_SECONDS, ITEMS, InventoryError, STORAGE_CAPACITY, change_item, change_items, inventory_state, storage_state, transfer_stack, sort_slots, starter_slots, grant_legacy_tools, require_plot_item

from machines import MACHINE_TYPES, RULES, MachineError, advance_job, job_event, machine_rules, start_job

LOG = logging.getLogger(__name__)


async def run_blocking(function, /, *args, **kwargs):
    """Run a synchronous operation without blocking the asyncio event loop."""
    return await run_in_threadpool(partial(function, *args, **kwargs))

app = FastAPI(title="Little Acre", version="0.1.0")


@app.middleware("http")
async def prevent_frontend_cache(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    if not path.startswith(("/api/", "/ws/")):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response
WORLD = {"width": 72, "height": 48, "tileSize": 32, "borderTiles": 1}
MOVEMENT_MARGIN = WORLD["borderTiles"] * WORLD["tileSize"] + WORLD["tileSize"] / 2
rooms: dict[str, dict[str, Any]] = {}
POSITION_SAVE_INTERVAL = 1.0
WORLD_TIME_SAVE_INTERVAL = 1.0
webui_dir = Path(__file__).parent
frontend_dist = Path(os.environ.get("FRONTEND_DIST", webui_dir / "frontend" / "dist")).resolve()
SKINS = json.loads((webui_dir / "frontend/src/assets/skins.json").read_text(encoding="utf-8"))
RESIDENTS = json.loads((webui_dir / "residents.json").read_text(encoding="utf-8"))
USER_ID_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
FACINGS = {"up", "down", "left", "right"}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def initialize_world(connection):
    execute(connection, "CREATE TABLE IF NOT EXISTS game_settings (singleton BOOLEAN PRIMARY KEY CHECK (singleton), body JSONB NOT NULL)")
    execute(connection, "CREATE TABLE IF NOT EXISTS game_world_time (singleton BOOLEAN PRIMARY KEY CHECK (singleton), elapsed_ns BIGINT NOT NULL CHECK (elapsed_ns >= 0))")
    execute(connection, "CREATE TABLE IF NOT EXISTS game_plots (cell TEXT PRIMARY KEY, body JSONB NOT NULL)")
    execute(connection, """CREATE TABLE IF NOT EXISTS users (
        user_id TEXT PRIMARY KEY,
        display_name TEXT NOT NULL,
        skin_id TEXT NOT NULL DEFAULT 'farmer-0',
        active BOOLEAN NOT NULL DEFAULT TRUE,
        created_at TEXT NOT NULL,
        last_seen TEXT NOT NULL
    )""")
    execute(connection, "ALTER TABLE users ADD COLUMN IF NOT EXISTS skin_id TEXT NOT NULL DEFAULT 'farmer-0'")
    # Existing profiles, inventories and maps are retained; bootstrap only missing residents.
    for resident in RESIDENTS:
        execute(connection, "INSERT INTO users (user_id, display_name, skin_id, active, created_at, last_seen) VALUES (%s, %s, %s, TRUE, %s, %s) ON CONFLICT (user_id) DO NOTHING",
                (resident["user_id"], resident["display_name"], resident["skin_id"], utc_now(), utc_now()))
    execute(connection, """CREATE TABLE IF NOT EXISTS user_inventories (
        user_id TEXT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
        body TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )""")
    execute(connection, "ALTER TABLE user_inventories ADD COLUMN IF NOT EXISTS starter_tools_granted BOOLEAN NOT NULL DEFAULT FALSE")
    execute(connection, "ALTER TABLE user_inventories ADD COLUMN IF NOT EXISTS satiety INTEGER NOT NULL DEFAULT 100")
    execute(connection, "ALTER TABLE user_inventories ADD COLUMN IF NOT EXISTS satiety_seconds DOUBLE PRECISION NOT NULL DEFAULT 0")
    execute(connection, "ALTER TABLE user_inventories ADD COLUMN IF NOT EXISTS starvation_seconds DOUBLE PRECISION NOT NULL DEFAULT 0")
    execute(connection, "ALTER TABLE user_inventories ADD COLUMN IF NOT EXISTS dead BOOLEAN NOT NULL DEFAULT FALSE")
    execute(connection, "ALTER TABLE user_inventories ADD COLUMN IF NOT EXISTS died_at TEXT")
    # Retain the old per-user column for non-destructive upgrades, but all new
    # storage reads and writes use the shared game_storage row below.
    execute(connection, "ALTER TABLE user_inventories ADD COLUMN IF NOT EXISTS storage_body TEXT NOT NULL DEFAULT '[]'")
    execute(connection, """CREATE TABLE IF NOT EXISTS game_storage (
        storage_id TEXT PRIMARY KEY,
        body TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )""")
    execute(connection, "INSERT INTO game_storage (storage_id, body, updated_at) VALUES (%s, %s, %s) ON CONFLICT (storage_id) DO NOTHING",
            ("main", json.dumps([None] * STORAGE_CAPACITY), utc_now()))
    execute(connection, "CREATE TABLE IF NOT EXISTS game_migrations (name TEXT PRIMARY KEY)")
    execute(connection, """CREATE TABLE IF NOT EXISTS game_maps (
        map_id TEXT PRIMARY KEY,
        body TEXT NOT NULL,
        revision INTEGER NOT NULL,
        updated_at TEXT NOT NULL
    )""")
    execute(connection, """CREATE TABLE IF NOT EXISTS player_positions (
        room_id TEXT NOT NULL,
        user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
        x DOUBLE PRECISION NOT NULL,
        y DOUBLE PRECISION NOT NULL,
        facing TEXT NOT NULL DEFAULT 'down',
        updated_at TEXT NOT NULL,
        PRIMARY KEY (room_id, user_id)
    )""")
    execute(connection, "INSERT INTO game_maps (map_id, body, revision, updated_at) VALUES (%s, %s, 0, %s) ON CONFLICT (map_id) DO NOTHING",
            ("main", json.dumps(DEFAULT_MAP, ensure_ascii=False), utc_now()))

    migration = execute(connection, "INSERT INTO game_migrations (name) VALUES (%s) ON CONFLICT DO NOTHING RETURNING name", ("global-storage-v1",)).fetchone()
    if migration:
        storage_row = execute(connection, "SELECT body FROM game_storage WHERE storage_id = %s FOR UPDATE", ("main",)).fetchone()
        shared_storage = json.loads(storage_row["body"] or "[]")
        shared_storage = (shared_storage + [None] * STORAGE_CAPACITY)[:STORAGE_CAPACITY]
        legacy_rows = execute(connection, "SELECT storage_body FROM user_inventories WHERE storage_body IS NOT NULL AND storage_body <> '[]' ORDER BY user_id").fetchall()
        for legacy_row in legacy_rows:
            legacy_slots = json.loads(legacy_row["storage_body"] or "[]")
            for slot in legacy_slots:
                if slot and slot.get("quantity", 0) > 0:
                    shared_storage = change_item(shared_storage, slot["itemId"], slot["quantity"])
        execute(connection, "UPDATE game_storage SET body = %s, updated_at = %s WHERE storage_id = %s",
                (json.dumps(shared_storage), utc_now(), "main"))
    migration = execute(connection, "INSERT INTO game_migrations (name) VALUES (%s) ON CONFLICT DO NOTHING RETURNING name", ("crate-storage-v1",)).fetchone()
    if migration:
        map_row = execute(connection, "SELECT body FROM game_maps WHERE map_id = %s", ("main",)).fetchone()
        crates = [obj for obj in json.loads(map_row["body"]).get("objects", []) if obj.get("type") == "crate"]
        if crates:
            first_crate_id = crates[0]["id"]
            execute(connection, "INSERT INTO game_storage (storage_id, body, updated_at) SELECT %s, body, %s FROM game_storage WHERE storage_id = %s ON CONFLICT (storage_id) DO NOTHING",
                    (first_crate_id, utc_now(), "main"))
    for name, upgrade in [
        ("starter-thresher-v1", with_starter_thresher),
        ("starter-stone-mill-v1", with_starter_stone_mill),
        ("starter-bakery-v1", with_starter_bakery),
    ]:
        migration = execute(connection, "INSERT INTO game_migrations (name) VALUES (%s) ON CONFLICT DO NOTHING RETURNING name", (name,)).fetchone()
        if migration:
            row = execute(connection, "SELECT body FROM game_maps WHERE map_id = %s FOR UPDATE", ("main",)).fetchone()
            document = json.loads(row["body"])
            upgraded = upgrade(document)
            if upgraded != document:
                execute(connection, "UPDATE game_maps SET body = %s, revision = revision + 1, updated_at = %s WHERE map_id = %s", (json.dumps(upgraded, ensure_ascii=False), utc_now(), "main"))


def initialize_database():
    worlds.bootstrap(initialize_world)


@app.on_event("startup")
async def startup():
    await asyncio.to_thread(initialize_database)


@app.on_event("shutdown")
async def shutdown():
    for runtime in list(worlds.running.values()):
        await stop_world(runtime)


async def stop_world(runtime):
    runtime.writer.stop.set()
    runtime.clock.stop.set()
    runtime.world_time_stop.set()
    watchers = list(runtime.room["machine_watchers"].values())
    for task in watchers:
        task.cancel()
    await asyncio.gather(*watchers, return_exceptions=True)
    await asyncio.gather(*runtime.tasks)
    with worlds.bind(runtime):
        await flush_world_time(runtime)
        await runtime.writer.flush()
        await runtime.clock.flush()
    worlds.running.pop(runtime.room_id)
    rooms.pop(runtime.room_id, None)


async def flush_world_time(runtime):
    async with runtime.settings_lock:
        elapsed_ns = runtime.room["world_time"].checkpoint()
        if elapsed_ns > runtime.saved_world_time_ns:
            await run_blocking(worlds.save_world_time, elapsed_ns)
            runtime.saved_world_time_ns = elapsed_ns


async def run_world_time_saves(runtime):
    while not runtime.world_time_stop.is_set():
        try:
            await asyncio.wait_for(runtime.world_time_stop.wait(), timeout=WORLD_TIME_SAVE_INTERVAL)
        except TimeoutError:
            try:
                await flush_world_time(runtime)
            except Exception:
                LOG.exception("World clock checkpoint failed for %s; will retry", runtime.room_id)


async def start_world(room_id):
    worlds.validate(room_id)
    async with worlds.lock:
        runtime = worlds.running.get(room_id)
        if runtime is None:
            schema, plots, settings, elapsed_ns = await run_blocking(worlds.load, room_id)
            room = get_room(room_id)
            room["plots"] = plots
            room["world_time"] = WorldTime(minute_ms=settings.get("world_minute_ms", DEFAULT_MINUTE_MS), elapsed_ns=elapsed_ns)
            runtime = worlds.Runtime(room_id, schema, room, settings=settings, saved_world_time_ns=elapsed_ns)
            worlds.running[room_id] = runtime
            with worlds.bind(runtime):
                runtime.tasks = [asyncio.create_task(runtime.writer.run(POSITION_SAVE_INTERVAL)),
                                 asyncio.create_task(runtime.clock.run(sync_inventory)),
                                 asyncio.create_task(run_world_time_saves(runtime))]
        runtime.busy += 1
        return runtime


async def world_request(room_id: str):
    runtime = await start_world(room_id)
    try:
        with worlds.bind(runtime):
            yield
    finally:
        runtime.busy -= 1


scoped = APIRouter(dependencies=[Depends(world_request)])


def game_settings():
    runtime = worlds.current.get(None)
    defaults = {"growth_seconds": GROWTH_SECONDS, "starvation_seconds": STARVATION_DEATH_SECONDS,
                "world_minute_ms": DEFAULT_MINUTE_MS,
                "online_satiety_per_minute": 1,
                **{f"{kind.replace('-', '_')}_seconds": RULES[kind]["durationMs"] // 1000 for kind in MACHINE_TYPES}}
    overrides = runtime.settings if runtime else {}
    return {**defaults, **overrides, "task_costs": {**dict.fromkeys(get_args(Task), 0), **overrides.get("task_costs", {})}}


@scoped.get("/api/admin/settings")
async def get_game_settings():
    return game_settings()


@scoped.put("/api/admin/settings")
async def update_game_settings(body: GameSettings):
    runtime = worlds.current.get()
    async with runtime.settings_lock:
        settings = body.model_dump()
        previous = game_settings()
        settings["task_costs"] = {**previous["task_costs"], **body.task_costs}
        if "world_minute_ms" not in body.model_fields_set:
            settings["world_minute_ms"] = previous["world_minute_ms"]
        clock = runtime.room["world_time"]
        elapsed_ns = clock.checkpoint()
        await run_blocking(save_room_settings, settings, elapsed_ns)
        runtime.saved_world_time_ns = elapsed_ns
        clock.set_minute_ms(settings["world_minute_ms"])
        runtime.settings = settings
        await broadcast(runtime.room_id, {"type": "settings", "settings": settings})
        return settings


def save_room_settings(settings, elapsed_ns):
    with db_session() as connection:
        write_overrides(connection, settings)
        worlds.write_world_time(connection, elapsed_ns)


@app.get("/api/admin/rooms")
async def list_worlds():
    records = await run_blocking(worlds.list_records)
    for record in records:
        room = rooms.get(record["room_id"], {})
        record["online"] = len(set(room.get("player_sockets", {})) | room.get("api_players", set()))
        record["observers"] = sum(map(len, room.get("observer_sockets", {}).values()))
    return records


class NewWorld(BaseModel):
    room_id: str


@app.post("/api/admin/rooms", status_code=201)
async def create_world(body: NewWorld):
    worlds.validate(body.room_id)
    async with worlds.lock:
        await run_blocking(worlds.create, body.room_id, initialize_world)
    return {"room_id": body.room_id}


@app.post("/api/admin/rooms/{room_id}/{action}")
async def manage_world(room_id: str, action: Literal["enable", "disable", "reset", "delete"]):
    worlds.validate(room_id)
    async with worlds.lock:
        runtime = worlds.running.get(room_id)
        if runtime and action != "enable":
            if action != "disable":
                raise HTTPException(409, "请先停用房间")
            runtime.room["closing"] = True
            for socket in tuple(runtime.room["sockets"]):
                try:
                    await reject_socket(socket, "Room disabled")
                except (RuntimeError, OSError, WebSocketDisconnect):
                    pass
            for _ in range(100):
                if not runtime.busy:
                    break
                await asyncio.sleep(.05)
            if runtime.busy:
                runtime.room["closing"] = False
                raise HTTPException(409, "连接正在退出，请重试")
            await stop_world(runtime)
        await run_blocking(worlds.manage, room_id, action, initialize_world)
    return {"ok": True}


def validate_user_id(user_id: str) -> str:
    if not USER_ID_PATTERN.fullmatch(user_id):
        raise HTTPException(400, "user_id must be 1-64 letters, digits, dots, underscores, or hyphens")
    return user_id


def ensure_user(user_id: str) -> dict[str, Any]:
    validate_user_id(user_id)
    now = utc_now()
    with db_session() as connection:
        execute(connection, "INSERT INTO users (user_id, display_name, active, created_at, last_seen) VALUES (%s, %s, TRUE, %s, %s) ON CONFLICT (user_id) DO UPDATE SET last_seen = EXCLUDED.last_seen", (user_id, f"Farmer {user_id[:8]}", now, now))
        return dict(execute(connection, "SELECT user_id, display_name, skin_id, active, created_at, last_seen FROM users WHERE user_id = %s", (user_id,)).fetchone())


def user_inventory(user_id: str, item_id: str | None = None, delta: int = 0, *, sort: bool = False, changes=None, preview: bool = False, required_item: str | None = None, plot_action: str | None = None, storage_id: str = "main", plot_update=None, satiety_cost: int = 0) -> dict[str, Any]:
    with db_session() as connection:
        # Serialize ownership checks, grants and mutations across tabs and server connections.
        execute(connection, "INSERT INTO user_inventories (user_id, body, updated_at, starter_tools_granted) VALUES (%s, %s, %s, TRUE) ON CONFLICT (user_id) DO NOTHING",
                (user_id, json.dumps(starter_slots()), utc_now()))
        row = execute(connection, "SELECT body, starter_tools_granted, satiety, starvation_seconds, dead, died_at FROM user_inventories WHERE user_id = %s FOR UPDATE", (user_id,)).fetchone()
        if row["dead"] and (item_id is not None or sort or changes is not None or required_item is not None):
            raise InventoryError("角色已死亡，请在控制台复活")
        slots = json.loads(row["body"])
        pending = []
        if not row["starter_tools_granted"]:
            slots, pending = grant_legacy_tools(slots)
        if required_item is not None:
            require_plot_item(slots, required_item, plot_action)
        if item_id is not None or sort or changes is not None:
            slots = change_items(slots, changes) if changes is not None else sort_slots(slots) if sort else change_item(slots, item_id, delta)
        if pending:
            slots, pending = grant_legacy_tools(slots)
        if not preview and (not row["starter_tools_granted"] or item_id is not None or sort or changes is not None):
            execute(connection, "UPDATE user_inventories SET body = %s, updated_at = %s, starter_tools_granted = %s WHERE user_id = %s",
                    (json.dumps(slots), utc_now(), not pending, user_id))
        if plot_update:
            cell, plot = plot_update
            execute(connection, "INSERT INTO game_plots VALUES (%s, %s) ON CONFLICT (cell) DO UPDATE SET body=EXCLUDED.body", (cell, Jsonb(plot)))
        if satiety_cost and not preview:
            row["satiety"] = max(0, row["satiety"] - satiety_cost)
            execute(connection, "UPDATE user_inventories SET satiety = %s WHERE user_id = %s", (row["satiety"], user_id))
        storage_row = execute(connection, "SELECT body FROM game_storage WHERE storage_id = %s", (storage_id,)).fetchone()
        if storage_row is None:
            storage_slots = [None] * STORAGE_CAPACITY
        else:
            storage_slots = json.loads(storage_row["body"] or "[]")
    if len(storage_slots) != STORAGE_CAPACITY:
        storage_slots = (storage_slots + [None] * STORAGE_CAPACITY)[:STORAGE_CAPACITY]
    return {**inventory_state(slots), "storage": storage_state(storage_slots), "pendingStarterItems": pending, "satiety": row["satiety"], **life_state(row, game_settings()["starvation_seconds"])}


def storage_transfer(user_id: str, action: str, item_id: str | None = None, slot_index=None, quantity=None, storage_id: str = "main") -> dict[str, Any]:
    if action not in {"deposit", "withdraw", "deposit_all"}:
        raise InventoryError("无效的箱子操作")
    if action != "deposit_all" and item_id not in ITEMS:
        raise InventoryError("无效的物品")
    with db_session() as connection:
        row = execute(connection, "SELECT body, starter_tools_granted, satiety, starvation_seconds, dead, died_at FROM user_inventories WHERE user_id = %s FOR UPDATE", (user_id,)).fetchone()
        if row is None:
            raise InventoryError("请先读取背包")
        if row["dead"]:
            raise InventoryError("角色已死亡，请在控制台复活")
        slots = json.loads(row["body"])
        execute(connection, "INSERT INTO game_storage (storage_id, body, updated_at) VALUES (%s, %s, %s) ON CONFLICT (storage_id) DO NOTHING",
                (storage_id, json.dumps([None] * STORAGE_CAPACITY), utc_now()))
        storage_row = execute(connection, "SELECT body FROM game_storage WHERE storage_id = %s FOR UPDATE", (storage_id,)).fetchone()
        storage = json.loads(storage_row["body"] or "[]")
        storage = (storage + [None] * STORAGE_CAPACITY)[:STORAGE_CAPACITY]
        if action == "deposit":
            slots, storage = transfer_stack(slots, storage, slot_index, item_id, quantity)
        elif action == "withdraw":
            storage, slots = transfer_stack(storage, slots, slot_index, item_id, quantity)
        else:
            # Explicit bulk action used by players and NPCs. Move fitting stacks
            # independently so one overflowing material cannot block every other one.
            moved = False
            for index, slot in enumerate(slots):
                if not slot or ITEMS.get(slot["itemId"], {}).get("category") not in {"crops", "materials"}:
                    continue
                try:
                    next_slots, next_storage = transfer_stack(slots, storage, index, slot["itemId"], slot["quantity"])
                except InventoryError:
                    continue
                slots, storage = next_slots, next_storage
                moved = True
            if not moved:
                raise InventoryError("没有可以移动的物品，或箱子空间不足")
        execute(connection, "UPDATE user_inventories SET body = %s, updated_at = %s WHERE user_id = %s",
                (json.dumps(slots), utc_now(), user_id))
        execute(connection, "UPDATE game_storage SET body = %s, updated_at = %s WHERE storage_id = %s",
                (json.dumps(storage), utc_now(), storage_id))
    return user_inventory(user_id, storage_id=storage_id)


def eat_food(user_id: str, item_id: str) -> dict[str, Any]:
    food = ITEMS.get(item_id, {})
    if not food.get("edible"):
        raise InventoryError("这个物品不能食用")
    with db_session() as connection:
        row = execute(connection, "SELECT body, satiety, starter_tools_granted, starvation_seconds, dead, died_at FROM user_inventories WHERE user_id = %s FOR UPDATE", (user_id,)).fetchone()
        if row is None:
            raise InventoryError("请先读取背包")
        if row["dead"]:
            raise InventoryError("角色已死亡，请在控制台复活")
        if row["satiety"] >= 95:
            raise InventoryError("现在还不饿，留着食物稍后再吃吧")
        slots = change_item(json.loads(row["body"]), item_id, -1)
        pending = []
        if not row["starter_tools_granted"]:
            slots, pending = grant_legacy_tools(slots)
        satiety = min(100, row["satiety"] + food["satietyRestore"])
        execute(connection, "UPDATE user_inventories SET body = %s, satiety = %s, starvation_seconds = 0, updated_at = %s, starter_tools_granted = %s WHERE user_id = %s",
                (json.dumps(slots), satiety, utc_now(), not pending, user_id))
    return {**inventory_state(slots), "pendingStarterItems": pending, "satiety": satiety, **life_state({**row, "starvation_seconds": 0}, game_settings()["starvation_seconds"])}


async def sync_inventory(user_id: str, message: str | None = None, *, storage_id: str = "main") -> None:
    inventory = await run_blocking(user_inventory, user_id, storage_id=storage_id)
    room_id, room = worlds.current.get().room_id, worlds.current.get().room
    player = room["players"].get(user_id)
    dead = inventory["lifeState"] == "dead"
    if player is not None and player.get("dead", False) != dead:
        player["dead"] = dead
        player["moving"] = False
        if dead:
            job = remove_machine_task(room, user_id)
            if job:
                await broadcast(room_id, machine_job_event(room, job, "cancelled", "角色已死亡，机器已释放"))
        await broadcast(room_id, public_state(room_id))
    active_sockets = set(room["player_sockets"].get(user_id, set())) | set(room["observer_sockets"].get(user_id, set()))
    for active_socket in active_sockets:
        try:
            await active_socket.send_json({"type": "inventory", "inventory": inventory, "storageId": storage_id, "message": message,
                                           "worldTime": room["world_time"].snapshot()})
        except (RuntimeError, WebSocketDisconnect, OSError):
            pass


def validate_skin(skin_id: str) -> str:
    if skin_id not in SKINS:
        raise HTTPException(400, "Unknown skin_id")
    return skin_id


class UserCreate(BaseModel):
    user_id: str = Field(min_length=1, max_length=64)
    display_name: str = Field(min_length=1, max_length=32)
    skin_id: str = "farmer-0"


class UserUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=32)
    active: bool | None = None
    skin_id: str | None = None


def get_room(room_id: str) -> dict[str, Any]:
    room = rooms.setdefault(room_id, {"players": {}, "player_sockets": {}, "observer_sockets": {},
                                      "plots": {}, "sockets": set(), "api_players": set(),
                                      "machine_jobs": {}, "machine_tasks": {}, "machine_watchers": {}})
    # machine_jobs is the actor lookup; machine_tasks is the authoritative task table.
    room.setdefault("machine_jobs", {})
    room.setdefault("machine_tasks", {})
    room.setdefault("machine_watchers", {})
    if "machine_lock" not in room:
        room["machine_lock"] = asyncio.Lock()
    room.setdefault("connecting_players", set())
    if "world_time" not in room:
        room["world_time"] = WorldTime()
    return room


def remove_machine_task(room: dict[str, Any], actor_id: str):
    job = room["machine_jobs"].pop(actor_id, None)
    if job:
        room["machine_tasks"].pop(job.job_id, None)
        watcher = room["machine_watchers"].pop(job.job_id, None)
        if watcher and watcher is not asyncio.current_task():
            watcher.cancel()
    return job


def machine_job_event(room: dict[str, Any], job, state="working", message=None):
    player = room["players"].get(job.actor_id, {})
    return job_event(job, state, message, player.get("name", job.actor_id))


def machine_state(room: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {job.machine_id: machine_job_event(room, job)
            for job in room["machine_tasks"].values()}


async def watch_machine_task(room_id: str, actor_id: str, job_id: str) -> None:
    timeout = RULES["holdTimeoutMs"] / 1000
    interval = min(.25, timeout / 2)
    try:
        while True:
            await asyncio.sleep(interval)
            room = get_room(room_id)
            job = room["machine_jobs"].get(actor_id)
            if job is None or job.job_id != job_id:
                return
            if time.monotonic() - job.last_hold > timeout:
                remove_machine_task(room, actor_id)
                await broadcast(room_id, machine_job_event(room, job, "cancelled", "工作信号中断，机器已释放"))
                return
    finally:
        room = get_room(room_id)
        if room["machine_watchers"].get(job_id) is asyncio.current_task():
            room["machine_watchers"].pop(job_id, None)


def public_state(room_id: str) -> dict[str, Any]:
    room = get_room(room_id)
    occupied_machines = {job.machine_id: job.job_id for job in room["machine_tasks"].values()}
    return {"type": "state", "roomId": room_id, "players": room["players"], "plots": room["plots"],
            "occupiedMachines": occupied_machines, "machineTasks": machine_state(room),
            "serverTime": int(time.time() * 1000), "worldTime": room["world_time"].snapshot()}


async def broadcast(room_id: str, message: dict[str, Any]) -> None:
    room = get_room(room_id)
    message = {**message, "worldTime": room["world_time"].snapshot()}
    payload = json.dumps(message)
    for socket in tuple(room["sockets"]):
        try:
            await socket.send_text(payload)
        except (RuntimeError, WebSocketDisconnect, OSError):
            room["sockets"].discard(socket)


async def disconnect_user(user_id: str, reason: str) -> None:
    removed_sockets = set()
    changed_rooms = []
    released_jobs = []
    # Revoke every connection before yielding; persistence must not delay revocation.
    room_id, room = worlds.current.get().room_id, worlds.current.get().room
    room["api_players"].discard(user_id)
    job = remove_machine_task(room, user_id)
    if job:
        released_jobs.append((room_id, job))
    removed = room["player_sockets"].pop(user_id, set()) | room["observer_sockets"].pop(user_id, set())
    for socket in removed:
        room["world_time"].disconnect(socket)
    removed_sockets.update(removed)
    room["sockets"].difference_update(removed)
    player = room["players"].pop(user_id, None)
    if player is not None:
        if reason != "User deleted":
            worlds.current.get().writer.queue(room_id, player)
        changed_rooms.append(room_id)
    for active_socket in removed_sockets:
        try:
            await active_socket.send_json({"type": "error", "message": reason, "worldTime": room["world_time"].snapshot()})
        except (RuntimeError, WebSocketDisconnect, OSError):
            pass
        try:
            await active_socket.close(code=1008, reason=reason)
        except (RuntimeError, WebSocketDisconnect, OSError):
            pass
    for room_id, job in released_jobs:
        await broadcast(room_id, machine_job_event(get_room(room_id), job, "cancelled", "玩家离开，机器已释放"))
    for room_id in changed_rooms:
        await broadcast(room_id, public_state(room_id))
    if reason != "User deleted":
        await flush_positions()


@app.get("/api/health")
def health() -> dict[str, str]:
    with registry_session() as connection:
        execute(connection, "SELECT 1")
    return {"status": "ok", "game": "little-acre", "database": "postgresql"}


@scoped.get("/api/world")
async def world(room_id: str) -> dict[str, Any]:
    return {**WORLD, "roomId": room_id}


def load_map() -> dict[str, Any]:
    with db_session() as connection:
        row = execute(connection, "SELECT body, revision, updated_at FROM game_maps WHERE map_id = %s", ("main",)).fetchone()
    return {"map": json.loads(row["body"]), "revision": row["revision"], "updatedAt": row["updated_at"]}


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, error: RequestValidationError):
    if request.url.path == "/api/admin/map":
        # Non-finite JSON inputs must still produce a JSON-serializable 422.
        return JSONResponse(status_code=422, content={"detail": [
            {"loc": item["loc"], "type": item["type"], "msg": item["msg"]}
            for item in error.errors()
        ]})
    return await request_validation_exception_handler(request, error)


@scoped.get("/api/map")
def read_map() -> dict[str, Any]:
    return load_map()


def save_map_record(document: dict[str, Any], expected_revision: int, now: str,
                    plots_snapshot: list[tuple[str, dict[str, Any]]]) -> tuple[set[str], dict[str, Any]]:
    with db_session() as connection:
        row = execute(connection, "SELECT body, revision FROM game_maps WHERE map_id = %s FOR UPDATE", ("main",)).fetchone()
        if row["revision"] != expected_revision:
            raise HTTPException(409, "地图已被其他编辑器更新，请先导出草稿备份，再重新载入最新地图。")
        changed = changed_terrain(json.loads(row["body"]), document)
        occupied = sorted({key for key, plot in plots_snapshot
                           if key in changed and plot.get("seed")})
        if occupied:
            raise HTTPException(409, "这些地块仍有作物，请先收获再修改地形：" + "；".join(occupied[:8]))
        execute(connection, "DELETE FROM game_plots WHERE cell = ANY(%s)", (list(changed),))
        result = execute(connection, "UPDATE game_maps SET body = %s, revision = revision + 1, updated_at = %s WHERE map_id = %s AND revision = %s",
                         (json.dumps(document, ensure_ascii=False), now, "main", expected_revision))
        if result.rowcount != 1:
            raise HTTPException(409, "地图已被其他编辑器更新，请先导出草稿备份，再重新载入最新地图。")
    return changed, {"map": document, "revision": expected_revision + 1, "updatedAt": now}


@scoped.put("/api/admin/map")
async def save_map(body: MapSave) -> dict[str, Any]:
    document = body.map.model_dump()
    now = utc_now()
    async with worlds.current.get().plot_lock:
        runtime = worlds.current.get()
        plots = runtime.room["plots"]
        changed, saved = await run_blocking(save_map_record, document, body.expectedRevision, now, list(plots.items()))
        for key in changed:
            plots.pop(key, None)
    await broadcast(runtime.room_id, {"type": "map", **saved})
    if changed:
        await broadcast(runtime.room_id, public_state(runtime.room_id))
    return saved


@scoped.get("/api/admin/users")
def list_users() -> list[dict[str, Any]]:
    online_ids = {user_id for user_id, sockets in worlds.current.get().room["player_sockets"].items() if sockets}
    with db_session() as connection:
        rows = execute(connection, """
            SELECT u.user_id, u.display_name, u.skin_id, u.active, u.created_at, u.last_seen,
                   COALESCE(i.dead, FALSE) AS dead, COALESCE(i.satiety, 100) AS satiety,
                   COALESCE(i.starvation_seconds, 0) AS starvation_seconds, i.died_at
            FROM users u LEFT JOIN user_inventories i ON i.user_id = u.user_id
            ORDER BY u.last_seen DESC, u.user_id
        """).fetchall()
    result = []
    for row in rows:
        user = dict(row)
        user["active"] = bool(user["active"])
        user["online"] = user["user_id"] in online_ids
        user.update(life_state(row, game_settings()["starvation_seconds"]))
        result.append(user)
    return result


@scoped.post("/api/admin/users", status_code=201)
def create_user(body: UserCreate) -> dict[str, Any]:
    validate_user_id(body.user_id)
    validate_skin(body.skin_id)
    display_name = body.display_name.strip()
    if not display_name:
        raise HTTPException(400, "display_name cannot be blank")
    now = utc_now()
    with db_session() as connection:
        try:
            execute(connection, "INSERT INTO users (user_id, display_name, skin_id, active, created_at, last_seen) VALUES (%s, %s, %s, TRUE, %s, %s)", (body.user_id, display_name, body.skin_id, now, now))
        except Exception as error:
            if "unique" in str(error).lower() or "duplicate" in str(error).lower():
                raise HTTPException(409, "user_id already exists") from error
            raise
        row = execute(connection, "SELECT user_id, display_name, skin_id, active, created_at, last_seen FROM users WHERE user_id = %s", (body.user_id,)).fetchone()
    return {**dict(row), "active": bool(row["active"]), "online": False}


def update_user_record(user_id: str, changes: dict[str, Any]):
    assignments = ", ".join(f"{field} = %s" for field in changes)
    with db_session() as connection:
        cursor = execute(connection, f"UPDATE users SET {assignments} WHERE user_id = %s", (*changes.values(), user_id))
        if cursor.rowcount == 0:
            raise HTTPException(404, "User not found")
        return execute(connection, "SELECT user_id, display_name, skin_id, active, created_at, last_seen FROM users WHERE user_id = %s", (user_id,)).fetchone()


@scoped.patch("/api/admin/users/{user_id}")
async def update_user(user_id: str, body: UserUpdate) -> dict[str, Any]:
    validate_user_id(user_id)
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(400, "No fields to update")
    if any(value is None for value in changes.values()):
        raise HTTPException(400, "Fields cannot be null")
    if "display_name" in changes:
        changes["display_name"] = changes["display_name"].strip()
        if not changes["display_name"]:
            raise HTTPException(400, "display_name cannot be blank")
    if "skin_id" in changes:
        validate_skin(changes["skin_id"])
    row = await run_blocking(update_user_record, user_id, changes)
    if changes.get("active") is False:
        await disconnect_user(user_id, "User disabled")
    room_id, room = worlds.current.get().room_id, worlds.current.get().room
    changed = False
    for player_id, player in tuple(room["players"].items()):
        if player["userId"] != user_id:
            continue
        if "display_name" in changes:
            player["name"] = changes["display_name"]
            changed = True
        if "skin_id" in changes:
            player["skinId"] = changes["skin_id"]
            changed = True
    if changed:
        await broadcast(room_id, public_state(room_id))
    online = bool(room["player_sockets"].get(user_id))
    return {**dict(row), "active": bool(row["active"]), "online": online}



def revive_user_record(user_id: str):
    with db_session() as connection:
        row = execute(connection, "SELECT dead FROM user_inventories WHERE user_id = %s FOR UPDATE", (user_id,)).fetchone()
        if row is None:
            if execute(connection, "SELECT user_id FROM users WHERE user_id = %s", (user_id,)).fetchone() is None:
                raise HTTPException(404, "User not found")
            raise HTTPException(409, "角色尚未死亡")
        if not row["dead"]:
            raise HTTPException(409, "角色尚未死亡")
        execute(connection, "UPDATE user_inventories SET dead = FALSE, died_at = NULL, satiety = 100, satiety_seconds = 0, starvation_seconds = 0, updated_at = %s WHERE user_id = %s", (utc_now(), user_id))


@scoped.post("/api/admin/users/{user_id}/revive")
async def revive_user(user_id: str):
    validate_user_id(user_id)
    # Drain elapsed time before resetting the life; old hunger must not spill into it.
    for changed_user in await worlds.current.get().clock.flush():
        await sync_inventory(changed_user)
    async with worlds.current.get().clock.lock:
        await run_blocking(revive_user_record, user_id)
        worlds.current.get().clock.pending.pop(user_id, None)
        if user_id in worlds.current.get().clock.sampled:
            worlds.current.get().clock.sampled[user_id] = worlds.current.get().clock.clock()
    await sync_inventory(user_id, "角色已复活，饱腹感已恢复")
    return {"inventory": await run_blocking(user_inventory, user_id)}


def delete_user_record(user_id: str) -> None:
    with db_session() as connection:
        cursor = execute(connection, "DELETE FROM users WHERE user_id = %s", (user_id,))
        if cursor.rowcount == 0:
            raise HTTPException(404, "User not found")


@scoped.delete("/api/admin/users/{user_id}")
async def delete_user(user_id: str) -> dict[str, bool]:
    validate_user_id(user_id)
    worlds.current.get().writer.forget(user_id)
    worlds.current.get().clock.forget(user_id)
    await run_blocking(delete_user_record, user_id)
    await disconnect_user(user_id, "User deleted")
    return {"ok": True}


async def reject_socket(socket: WebSocket, message: str) -> None:
    await socket.send_json({"type": "error", "message": message})
    await socket.close(code=1008, reason=message)


def move_player(player: dict[str, Any], message: dict[str, Any]) -> bool:
    try:
        x, y = float(message.get("x", player["x"])), float(message.get("y", player["y"]))
    except (TypeError, ValueError, OverflowError):
        return False
    facing = message.get("facing", player.get("facing", "down"))
    if not math.isfinite(x) or not math.isfinite(y) or not isinstance(facing, str) or facing not in FACINGS:
        return False
    player.update(
        x=round(max(MOVEMENT_MARGIN, min(WORLD["width"] * WORLD["tileSize"] - MOVEMENT_MARGIN, x)), 2),
        y=round(max(MOVEMENT_MARGIN, min(WORLD["height"] * WORLD["tileSize"] - MOVEMENT_MARGIN, y)), 2),
        facing=facing,
        moving=message.get("moving") is True,
    )
    return True





class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: str | None = Field(default=None, min_length=1, max_length=32)
    skin_id: str | None = None


class GameAction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["move", "plot", "machine", "inventory", "storage", "reset", "leave", "eat"]
    x: float | None = None
    y: float | None = None
    facing: str | None = None
    moving: bool = False
    action: str | None = None
    seed_id: str | None = None
    item_id: str | None = None
    storage_id: str | None = Field(default=None, min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    slot_index: int | None = Field(default=None, strict=True, ge=0, lt=STORAGE_CAPACITY)
    quantity: int | None = Field(default=None, strict=True, ge=1, le=99)
    machine_id: str | None = Field(default=None, min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    job_id: str | None = Field(default=None, min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")


async def request_user(request: Request) -> dict[str, Any]:
    user_id = request.headers.get("X-User-Id") or request.query_params.get("user_id", "")
    user = await run_blocking(ensure_user, user_id)
    if not user["active"]:
        raise HTTPException(403, "User disabled")
    return user


@app.get("/api/skins")
async def list_skins() -> list[dict[str, Any]]:
    return [{"skinId": skin_id, **skin} for skin_id, skin in SKINS.items()]


@scoped.get("/api/me")
async def me(request: Request) -> dict[str, Any]:
    user = await request_user(request)
    inventory = await run_blocking(user_inventory, user["user_id"])
    return {**user, **{key: inventory[key] for key in ("lifeState", "satiety", "starvationSeconds", "starvationLimitSeconds", "diedAt")}}


@scoped.patch("/api/me")
async def edit_me(request: Request, body: ProfileUpdate) -> dict[str, Any]:
    user = await request_user(request)
    return await update_user(user["user_id"], UserUpdate(**body.model_dump(exclude_unset=True)))


@scoped.get("/api/me/inventory")
async def my_inventory(request: Request) -> dict[str, Any]:
    user = await request_user(request)
    return await run_blocking(user_inventory, user["user_id"])


@scoped.get("/api/rooms/{room_id}")
async def room_state(room_id: str) -> dict[str, Any]:
    worlds.validate(room_id)
    return public_state(room_id)


def stored_position(room_id: str, user_id: str) -> dict[str, Any] | None:
    with db_session() as connection:
        row = execute(connection, "SELECT x, y, facing FROM player_positions WHERE room_id = %s AND user_id = %s",
                      (room_id, user_id)).fetchone()
    return dict(row) if row else None


async def flush_positions() -> None:
    try:
        await worlds.current.get().writer.flush()
    except Exception:
        # PositionWriter retains failed snapshots for its periodic retry.
        LOG.exception("Final position save failed; queued for background retry")


async def save_position(room_id: str, player: dict[str, Any]) -> None:
    worlds.current.get().writer.queue(room_id, player)
    await flush_positions()


async def make_room_actor(room_id: str, user: dict[str, Any]) -> dict[str, Any]:
    position = await run_blocking(stored_position, room_id, user["user_id"]) or {
        "x": WORLD["tileSize"] * 8, "y": WORLD["tileSize"] * 6, "facing": "down"}
    inventory = await run_blocking(user_inventory, user["user_id"])
    return {
        "dead": inventory.get("lifeState") == "dead",
        "id": user["user_id"], "userId": user["user_id"],
        "name": user["display_name"], "skinId": user["skin_id"],
        **position, "moving": False,
    }


async def room_actor(room_id: str, user: dict[str, Any]) -> dict[str, Any]:
    room = get_room(room_id)
    player = room["players"].get(user["user_id"])
    if player is None:
        player = await make_room_actor(room_id, user)
        room["players"][user["user_id"]] = player
    return player


async def apply_machine_action(room_id, player, message, source):
    """Serialize machine state transitions within a room.

    Starting a job performs asynchronous map and inventory checks before the
    job is inserted into the room tables. Without a room lock, two players can
    both pass the occupancy check during those awaits and occupy one machine.
    """
    room = get_room(room_id)
    async with room["machine_lock"]:
        return await _apply_machine_action_locked(room_id, player, message, source)


async def _apply_machine_action_locked(room_id, player, message, source):
    room = get_room(room_id)
    user_id = player["userId"]
    job = room["machine_jobs"].get(user_id)
    job_id, machine_id = message.get("job_id"), message.get("machine_id")
    action = message.get("action")
    inventory = None
    now = time.monotonic()
    try:
        if not job_id or not machine_id or action not in {"start", "hold", "cancel"}:
            raise MachineError("无效的机器操作")
        if action == "start":
            if job is not None:
                if (job.job_id, job.machine_id, job.source) == (job_id, machine_id, source):
                    return machine_job_event(room, job)
                raise MachineError("角色正在操作其他机器")
            if job_id in room["machine_tasks"]:
                raise MachineError("任务 ID 已在使用")
            if any(active.machine_id == machine_id for active in room["machine_tasks"].values()):
                raise HTTPException(409, "这台机器正被其他玩家使用")
            map_data = await run_blocking(load_map)
            candidate = start_job(map_data["map"], player, machine_id, job_id, source, now)
            runtime = worlds.current.get(None)
            override = runtime.settings.get(f"{candidate.machine_type.replace('-', '_')}_seconds") if runtime else None
            if override is not None:
                candidate.duration_ms = override * 1000
            candidate.satiety_cost = game_settings()["task_costs"][candidate.machine_type]
            await run_blocking(user_inventory, user_id, changes=candidate.recipe, preview=True)
            candidate.last_progress_broadcast = now
            room["machine_jobs"][user_id] = candidate
            room["machine_tasks"][job_id] = candidate
            room["machine_watchers"][job_id] = asyncio.create_task(
                watch_machine_task(room_id, user_id, job_id))
            event = machine_job_event(room, candidate)
        else:
            if job is None or (job.job_id, job.machine_id, job.source) != (job_id, machine_id, source):
                raise MachineError("这次操作已结束，请重新按住交互")
            if action == "cancel":
                remove_machine_task(room, user_id)
                event = machine_job_event(room, job, "cancelled")
            elif advance_job(job, (await run_blocking(load_map))["map"], player, now):
                cost = {"satiety_cost": job.satiety_cost} if job.satiety_cost else {}
                inventory = await run_blocking(user_inventory, user_id, changes=job.recipe, **cost)
                remove_machine_task(room, user_id)
                definition = machine_rules(job.machine_type)
                outputs = "、".join(f"{ITEMS[item]['name']} ×{amount}" for item, amount in definition["output"].items())
                event = machine_job_event(room, job, "complete", f"{definition['name']}完成：{outputs} 已放入背包")
            else:
                event = machine_job_event(room, job)
    except HTTPException:
        raise
    except (MachineError, InventoryError) as error:
        if job is not None and (job.job_id, job.source) == (job_id, source):
            remove_machine_task(room, user_id)
        event = {"type": "machine", "actorId": player["id"], "machineId": machine_id,
                 "jobId": job_id, "state": "error", "message": str(error)}

    should_broadcast = (action != "hold" or event.get("state") != "working"
                        or now - job.last_progress_broadcast >= .5)
    if should_broadcast:
        if event.get("state") == "working" and action == "hold":
            job.last_progress_broadcast = now
        await broadcast(room_id, event)
    if inventory is not None:
        await sync_inventory(user_id)
        return {**event, "inventory": inventory}
    return event


async def apply_storage_action(room_id, player, message):
    document = await run_blocking(load_map)
    storage_id = message.get("storage_id")
    near_box = next((obj for obj in document["map"]["objects"] if obj["type"] == "crate" and (storage_id is None or obj["id"] == storage_id)
                     and math.hypot(player["x"] - obj["x"] * WORLD["tileSize"],
                                    player["y"] - obj["y"] * WORLD["tileSize"]) <= RULES["rangePixels"]), None)
    if near_box is None:
        raise HTTPException(409, "请靠近箱子再操作")
    action = message.get("action")
    if action not in {"open", "deposit", "withdraw", "deposit_all"}:
        raise HTTPException(400, "Unknown storage action")
    # Requests from the current client carry the crate ID. Keep old clients
    # on the legacy shared row so existing integrations remain compatible.
    storage_id = near_box["id"] if message.get("storage_id") else "main"
    if action == "open":
        return {"storageId": storage_id, "inventory": await run_blocking(user_inventory, player["userId"], storage_id=storage_id)}
    try:
        inventory = await run_blocking(storage_transfer, player["userId"], action, message.get("item_id"),
                                       message.get("slot_index"), message.get("quantity"), storage_id)
    except InventoryError as error:
        # Refresh stale shared slots even when a concurrent transfer was rejected.
        await sync_inventory(player["userId"], storage_id=storage_id)
        raise HTTPException(409, str(error)) from error
    await sync_inventory(player["userId"], storage_id=storage_id)
    await broadcast(room_id, {"type": "storage", "storageId": storage_id, "storage": inventory["storage"]})
    return {"storageId": near_box["id"], "inventory": inventory, "movedItems": inventory.get("movedItems", [])}

async def apply_action(room_id: str, player: dict[str, Any], message: dict[str, Any], source: str | None = None, *, read_only: bool = False) -> dict[str, Any]:
    if read_only:
        raise HTTPException(403, "Observer is read-only")
    room = get_room(room_id)
    kind = message["type"]
    if kind != "leave" and player.get("dead"):
        raise HTTPException(409, "角色已死亡，请在控制台复活")
    if kind == "machine":
        return await apply_machine_action(room_id, player, message, source)
    if kind == "storage":
        return await apply_storage_action(room_id, player, message)
    if kind == "move":
        if not move_player(player, message):
            raise HTTPException(400, "Invalid movement")
        job = room["machine_jobs"].get(player["userId"])
        if job and (player["moving"] or (player["x"], player["y"]) != (job.x, job.y)):
            remove_machine_task(room, player["userId"])
            await broadcast(room_id, machine_job_event(
                room, job, "cancelled",
                f"已中断{machine_rules(job.machine_type)['name']}操作，材料没有消耗"))
        worlds.current.get().writer.queue(room_id, player)
        await broadcast(room_id, {"type": "player", "player": player, "sourceConnectionId": source})
        return {"player": player}
    job = room["machine_jobs"].get(player["userId"])
    if job:
        remove_machine_task(room, player["userId"])
        await broadcast(room_id, machine_job_event(
            room, job, "cancelled",
            f"已中断{machine_rules(job.machine_type)['name']}操作，材料没有消耗"))
    if kind == "eat":
        item_id = message.get("item_id")
        if not isinstance(item_id, str):
            raise HTTPException(400, "Invalid food")
        for changed_user in await worlds.current.get().clock.flush():
            await sync_inventory(changed_user)
        try:
            inventory = await run_blocking(eat_food, player["userId"], item_id)
        except InventoryError as error:
            raise HTTPException(409, str(error)) from error
        await sync_inventory(player["userId"], f"吃下了{ITEMS[item_id]['name']}，感觉舒服多了")
        return {"inventory": inventory}
    if kind == "inventory":
        if message.get("action") != "sort":
            raise HTTPException(400, "Unknown inventory action")
        inventory = await run_blocking(user_inventory, player["userId"], sort=True)
        await sync_inventory(player["userId"])
        return {"inventory": inventory}
    if kind == "reset":
        async with worlds.current.get().plot_lock:
            await run_blocking(worlds.clear_plots)
            room["plots"].clear()
        await broadcast(room_id, public_state(room_id))
        return {"plots": {}}
    if kind == "leave":
        await save_position(room_id, player)
        room["api_players"].discard(player["id"])
        if not room["player_sockets"].get(player["id"]):
            room["players"].pop(player["id"], None)
            await broadcast(room_id, public_state(room_id))
        return {"ok": True}
    if kind != "plot":
        raise HTTPException(400, "Unknown action")
    async with worlds.current.get().plot_lock:
        try:
            raw_x, raw_y = message.get("x", -1), message.get("y", -1)
            x, y = int(raw_x), int(raw_y)
            if x != raw_x or y != raw_y:
                raise ValueError("Non-integral tile")
        except (TypeError, ValueError, OverflowError) as error:
            raise HTTPException(400, "Invalid plot coordinates") from error
        if WORLD["borderTiles"] <= x < WORLD["width"] - WORLD["borderTiles"] and WORLD["borderTiles"] <= y < WORLD["height"] - WORLD["borderTiles"]:
            key = f"{x},{y}"
            action = message.get("action")
            if not isinstance(action, str) or action not in ACTIONS:
                raise HTTPException(400, "Unknown plot action")
            document = (await run_blocking(load_map))["map"]
            occupied_machine = next((obj for obj in document["objects"] if obj["type"] in MACHINE_TYPES
                                     and obj["x"] - .5 <= x + .5 < obj["x"] + .5
                                     and obj["y"] - 1 <= y + .5 < obj["y"]), None)
            if occupied_machine:
                name = machine_rules(occupied_machine["type"])["name"]
                raise HTTPException(409, f"{name}占用了这块土地，请靠近后按住空格操作")
            terrain = terrain_at(document, x, y)
            try:
                # Older clients may omit item_id; they still need the corresponding backpack item.
                held_id = message.get("item_id") or ({"hoe": "hoe", "water": "water", "harvest": "scythe"}.get(action) if action != "seed" else message.get("seed_id") or "turnip_seed")
                transition = interact(terrain, room["plots"].get(key, {"x": x, "y": y}), action,
                                      now_ms=int(time.time() * 1000), growth_ms=game_settings()["growth_seconds"] * 1000,
                                      seed_id=held_id if action == "seed" else "turnip_seed")
                # The plan has no side effects. Failed inventory checks leave the plot untouched.
                satiety_cost = game_settings()["task_costs"][action]
                cost = {"satiety_cost": satiety_cost} if satiety_cost else {}
                inventory = await run_blocking(user_inventory, player["userId"], transition.item, transition.delta, required_item=held_id, plot_action=action, plot_update=(key, transition.plot), **cost)
                if transition.item is None and not satiety_cost:
                    inventory = None
            except (PlotError, InventoryError) as error:
                raise HTTPException(409, str(error)) from error
            plot, feedback = transition.plot, transition.message
            # Commit while holding the lock, before yielding to broadcasts.
            room["plots"][key] = plot
            await broadcast(room_id, {"type": "plot", "plot": plot, "actorId": player["id"], "message": feedback})
            if inventory is not None:
                await sync_inventory(player["userId"])
            return {"plot": plot, "inventory": inventory, "message": feedback}
    # Preserve ignored out-of-bounds actions without using an uninitialized plot.
    return {}


@scoped.post("/api/me/actions")
async def my_action(request: Request, body: GameAction, room_id: str) -> dict[str, Any]:
    worlds.validate(room_id)
    user = await request_user(request)
    room = get_room(room_id)
    new_actor = user["user_id"] not in room["players"]
    player = await room_actor(room_id, user)
    room["api_players"].add(user["user_id"])
    if new_actor:
        await broadcast(room_id, public_state(room_id))
    return await apply_action(room_id, player, body.model_dump(exclude_none=True))


app.include_router(scoped)


@app.websocket("/ws/{room_id}")
async def enter_socket(socket: WebSocket, room_id: str):
    try:
        runtime = await start_world(room_id)
    except HTTPException as error:
        await socket.accept()
        await reject_socket(socket, error.detail)
        return
    try:
        with worlds.bind(runtime):
            await room_socket(socket, room_id)
    finally:
        runtime.busy -= 1


async def room_socket(socket: WebSocket, room_id: str) -> None:
    import uuid
    from pydantic import ValidationError

    await socket.accept()
    user_id = socket.headers.get("X-User-Id") or socket.query_params.get("user_id", "")
    if not USER_ID_PATTERN.fullmatch(user_id) or not USER_ID_PATTERN.fullmatch(room_id):
        await reject_socket(socket, "Invalid user_id")
        return
    room = get_room(room_id)
    observer = socket.query_params.get("mode") == "observer"
    pending_players = room["connecting_players"]
    if not observer:
        if room["player_sockets"].get(user_id) or user_id in pending_players:
            await reject_socket(socket, "User already connected")
            return
        # Reserve synchronously before any database await so concurrent reconnects
        # cannot both pass the player connection check.
        pending_players.add(user_id)
    try:
        user = await run_blocking(ensure_user, user_id)
        inventory = await run_blocking(user_inventory, user_id) if user["active"] else None
    except Exception:
        pending_players.discard(user_id)
        await socket.send_json({"type": "error", "message": "Unable to load user"})
        await socket.close(code=1011, reason="Unable to load user")
        return
    if not user["active"]:
        pending_players.discard(user_id)
        await reject_socket(socket, "User disabled")
        return
    try:
        player = (room["players"].get(user_id) or await make_room_actor(room_id, user)) if observer else await room_actor(room_id, user)
        map_data = await run_blocking(load_map)
    except Exception:
        pending_players.discard(user_id)
        LOG.exception("Unable to prepare websocket welcome for user %s", user_id)
        await socket.close(code=1011, reason="Unable to prepare welcome")
        return
    player["dead"] = inventory.get("lifeState") == "dead" if inventory else False
    if player["dead"]:
        player["moving"] = False
    connection_id = uuid.uuid4().hex
    try:
        await socket.send_json({
            "type": "welcome", "roomId": room_id, "mode": "observer" if observer else "player",
            "playerId": user_id, "userId": user_id,
            "connectionId": connection_id, "displayName": user["display_name"],
            "inventory": inventory, "world": WORLD, "player": player, "settings": game_settings(),
            "worldTime": room["world_time"].snapshot(), **map_data,
        })
        if room.get("closing"):
            await reject_socket(socket, "Room disabled")
            return
        if observer:
            room["observer_sockets"].setdefault(user_id, set()).add(socket)
        else:
            pending_players.discard(user_id)
            room["player_sockets"].setdefault(user_id, set()).add(socket)
            worlds.current.get().clock.connect(user_id, connection_id)
            room["world_time"].heartbeat(socket)
        room["sockets"].add(socket)
        await broadcast(room_id, public_state(room_id))
        while True:
            try:
                raw = await socket.receive_json()
                if not isinstance(raw, dict):
                    continue
                sockets = room["observer_sockets"] if observer else room["player_sockets"]
                if socket not in sockets.get(user_id, set()):
                    break
                if raw.get("type") == "heartbeat":
                    clock = room["world_time"]
                    if not observer:
                        clock.heartbeat(socket)
                    await socket.send_json({"type": "heartbeat", "worldTime": clock.snapshot()})
                    continue
                message = GameAction.model_validate(raw).model_dump(exclude_none=True)
            except (ValueError, TypeError, ValidationError):
                continue
            try:
                result = await apply_action(room_id, player, message, connection_id, read_only=observer)
                if message.get("type") == "storage" and message.get("action") == "open" and result.get("inventory") is not None:
                    await socket.send_json({"type": "inventory", "inventory": result["inventory"], "storageId": result.get("storageId"),
                                            "worldTime": room["world_time"].snapshot()})
            except HTTPException as error:
                if error.status_code in (403, 409):
                    await socket.send_json({"type": "action_result", "status": error.status_code, "message": error.detail, "machineId": message.get("machine_id"), "jobId": message.get("job_id"), "worldTime": room["world_time"].snapshot()})
    except (WebSocketDisconnect, OSError, RuntimeError):
        pending_players.discard(user_id)
    finally:
        pending_players.discard(user_id)
        room["sockets"].discard(socket)
        if observer:
            observers = room["observer_sockets"].get(user_id, set())
            observers.discard(socket)
            if not observers:
                room["observer_sockets"].pop(user_id, None)
        else:
            room["world_time"].disconnect(socket)
            worlds.current.get().clock.disconnect(user_id, connection_id)
            # Release control before awaiting persistence so a reconnect is not
            # rejected while the previous connection saves its final state.
            connections = room["player_sockets"].get(user_id, set())
            was_controller = socket in connections
            connections.discard(socket)
            if not connections:
                room["player_sockets"].pop(user_id, None)
            job = room["machine_jobs"].get(user_id)
            if job and job.source == connection_id:
                remove_machine_task(room, user_id)
                await broadcast(room_id, machine_job_event(room, job, "cancelled", "玩家断开连接，机器已释放"))
            try:
                for changed_user in await worlds.current.get().clock.flush():
                    await sync_inventory(changed_user)
            except Exception:
                LOG.exception("Final satiety save failed; online time queued for retry")
            if not connections:
                player = room["players"].get(user_id)
                if was_controller and player is not None:
                    # Keep the latest in-memory actor available while the final save runs.
                    await save_position(room_id, player)
                if not room["player_sockets"].get(user_id) and user_id not in room["api_players"]:
                    room["players"].pop(user_id, None)
        await broadcast(room_id, public_state(room_id))


if frontend_dist.exists():
    app.mount("/assets", StaticFiles(directory=frontend_dist / "assets"), name="assets")

    @app.get("/{path:path}")
    async def frontend(path: str):
        if path in ("admin", "editor"):
            return FileResponse(frontend_dist / f"{path}.html")
        candidate = frontend_dist / path
        if path and candidate.is_file() and frontend_dist in candidate.resolve().parents:
            return FileResponse(candidate)
        if path.startswith(("api/", "ws/")):
            return JSONResponse({"detail": "Not found"}, status_code=404)
        return FileResponse(frontend_dist / "index.html")

from __future__ import annotations

import json
import math
import os
import re
import sqlite3
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from map_data import DEFAULT_MAP, MapSave
from inventory import GROWTH_SECONDS, InventoryError, change_item, inventory_state, sort_slots, starter_slots

app = FastAPI(title="Little Acre", version="0.1.0")
WORLD = {"width": 72, "height": 48, "tileSize": 32, "borderTiles": 1}
MOVEMENT_MARGIN = WORLD["borderTiles"] * WORLD["tileSize"] + WORLD["tileSize"] / 2
rooms: dict[str, dict[str, Any]] = {}
webui_dir = Path(__file__).parent
frontend_dist = webui_dir / "frontend" / "dist"
sqlite_path = Path(os.environ.get("SQLITE_PATH", str(webui_dir / "data" / "users.sqlite3")))
USER_ID_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
NPC_CHARACTERS = ("xinghe", "xiling", "shuoye", "xingtai", "lisui", "chengyu", "feixian", "lingsha", "yuejian", "feiyu", "youbai", "canglin")
FACINGS = {"up", "down", "left", "right"}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def db_session() -> Iterator[Any]:
    if os.environ.get("POSTGRES_HOST"):
        import psycopg
        from psycopg.rows import dict_row

        with psycopg.connect(
            host=os.environ["POSTGRES_HOST"],
            port=os.environ.get("POSTGRES_PORT", "5432"),
            user=os.environ["POSTGRES_USER"],
            password=os.environ["POSTGRES_PASSWORD"],
            dbname=os.environ.get("POSTGRES_DB", "aaagora"),
            row_factory=dict_row,
        ) as connection:
            yield connection
    else:
        sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(sqlite_path)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()


def execute(connection: Any, query: str, params: tuple[Any, ...] = ()) -> Any:
    if isinstance(connection, sqlite3.Connection):
        query = query.replace("%s", "?")
    return connection.execute(query, params)


def initialize_database() -> None:
    with db_session() as connection:
        execute(connection, """CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            active BOOLEAN NOT NULL DEFAULT TRUE,
            created_at TEXT NOT NULL,
            last_seen TEXT NOT NULL
        )""")
        execute(connection, """CREATE TABLE IF NOT EXISTS user_inventories (
            user_id TEXT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
            body TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )""")
        execute(connection, """CREATE TABLE IF NOT EXISTS game_maps (
            map_id TEXT PRIMARY KEY,
            body TEXT NOT NULL,
            revision INTEGER NOT NULL,
            updated_at TEXT NOT NULL
        )""")
        execute(connection, "INSERT INTO game_maps (map_id, body, revision, updated_at) VALUES (%s, %s, 0, %s) ON CONFLICT (map_id) DO NOTHING",
                ("main", json.dumps(DEFAULT_MAP, ensure_ascii=False), utc_now()))


@app.on_event("startup")
async def startup() -> None:
    initialize_database()


def validate_user_id(user_id: str) -> str:
    if not USER_ID_PATTERN.fullmatch(user_id):
        raise HTTPException(400, "user_id must be 1-64 letters, digits, dots, underscores, or hyphens")
    return user_id


def ensure_user(user_id: str) -> dict[str, Any]:
    validate_user_id(user_id)
    now = utc_now()
    with db_session() as connection:
        execute(connection, "INSERT INTO users (user_id, display_name, active, created_at, last_seen) VALUES (%s, %s, TRUE, %s, %s) ON CONFLICT (user_id) DO UPDATE SET last_seen = EXCLUDED.last_seen", (user_id, f"Farmer {user_id[:8]}", now, now))
        return dict(execute(connection, "SELECT user_id, display_name, active, created_at, last_seen FROM users WHERE user_id = %s", (user_id,)).fetchone())


def user_inventory(user_id: str, item_id: str | None = None, delta: int = 0, *, sort: bool = False) -> dict[str, Any]:
    with db_session() as connection:
        # Serialize read/modify/write across tabs and server connections.
        if isinstance(connection, sqlite3.Connection):
            execute(connection, "BEGIN IMMEDIATE")
        execute(connection, "INSERT INTO user_inventories (user_id, body, updated_at) VALUES (%s, %s, %s) ON CONFLICT (user_id) DO NOTHING",
                (user_id, json.dumps(starter_slots()), utc_now()))
        lock = "" if isinstance(connection, sqlite3.Connection) else " FOR UPDATE"
        row = execute(connection, "SELECT body FROM user_inventories WHERE user_id = %s" + lock, (user_id,)).fetchone()
        slots = json.loads(row["body"])
        if item_id is not None or sort:
            slots = sort_slots(slots) if sort else change_item(slots, item_id, delta)
            execute(connection, "UPDATE user_inventories SET body = %s, updated_at = %s WHERE user_id = %s",
                    (json.dumps(slots), utc_now(), user_id))
    return inventory_state(slots)


async def sync_inventory(user_id: str) -> None:
    # Inventory belongs to the identity, including tabs in different farm rooms.
    for room in tuple(rooms.values()):
        for actor_id, actor in tuple(room["players"].items()):
            if actor["userId"] == user_id:
                active_socket = room["player_sockets"].get(actor_id)
                if active_socket:
                    try:
                        await active_socket.send_json({"type": "inventory", "inventory": user_inventory(user_id)})
                    except (RuntimeError, WebSocketDisconnect, OSError):
                        pass


class UserCreate(BaseModel):
    user_id: str = Field(min_length=1, max_length=64)
    display_name: str = Field(min_length=1, max_length=32)


class UserUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=32)
    active: bool | None = None


def get_room(room_id: str) -> dict[str, Any]:
    return rooms.setdefault(room_id, {"players": {}, "player_sockets": {}, "plots": {}, "sockets": set()})


def public_state(room_id: str) -> dict[str, Any]:
    room = get_room(room_id)
    return {"type": "state", "players": room["players"], "plots": room["plots"], "serverTime": int(time.time() * 1000)}


async def broadcast(room_id: str, message: dict[str, Any]) -> None:
    room = get_room(room_id)
    payload = json.dumps(message)
    for socket in tuple(room["sockets"]):
        try:
            await socket.send_text(payload)
        except (RuntimeError, WebSocketDisconnect, OSError):
            room["sockets"].discard(socket)


async def disconnect_user(user_id: str, reason: str) -> None:
    for room_id, room in tuple(rooms.items()):
        removed = []
        for player_id, player in tuple(room["players"].items()):
            if player["userId"] == user_id:
                active_socket = room["player_sockets"].pop(player_id, None)
                room["players"].pop(player_id, None)
                if active_socket:
                    room["sockets"].discard(active_socket)
                    removed.append(active_socket)
        for active_socket in removed:
            try:
                await active_socket.send_json({"type": "error", "message": reason})
                await active_socket.close(code=1008, reason=reason)
            except (RuntimeError, WebSocketDisconnect, OSError):
                pass
        if removed:
            await broadcast(room_id, public_state(room_id))


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "game": "little-acre"}


@app.get("/api/world")
async def world() -> dict[str, Any]:
    return {**WORLD, "roomId": "meadow"}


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


@app.get("/api/map")
async def read_map() -> dict[str, Any]:
    return load_map()


@app.put("/api/admin/map")
async def save_map(body: MapSave) -> dict[str, Any]:
    document = body.map.model_dump()
    now = utc_now()
    with db_session() as connection:
        result = execute(connection, "UPDATE game_maps SET body = %s, revision = revision + 1, updated_at = %s WHERE map_id = %s AND revision = %s",
                         (json.dumps(document, ensure_ascii=False), now, "main", body.expectedRevision))
        if result.rowcount != 1:
            raise HTTPException(409, "地图已被其他编辑器更新，请先导出草稿备份，再重新载入最新地图。")
    saved = {"map": document, "revision": body.expectedRevision + 1, "updatedAt": now}
    for room_id in tuple(rooms):
        await broadcast(room_id, {"type": "map", **saved})
    return saved


@app.get("/api/admin/users")
async def list_users() -> list[dict[str, Any]]:
    online_ids = {player["userId"] for room in rooms.values() for player in room["players"].values()}
    with db_session() as connection:
        rows = execute(connection, "SELECT user_id, display_name, active, created_at, last_seen FROM users ORDER BY last_seen DESC, user_id").fetchall()
    result = []
    for row in rows:
        user = dict(row)
        user["active"] = bool(user["active"])
        user["online"] = user["user_id"] in online_ids
        result.append(user)
    return result


@app.post("/api/admin/users", status_code=201)
async def create_user(body: UserCreate) -> dict[str, Any]:
    validate_user_id(body.user_id)
    display_name = body.display_name.strip()
    if not display_name:
        raise HTTPException(400, "display_name cannot be blank")
    now = utc_now()
    with db_session() as connection:
        try:
            execute(connection, "INSERT INTO users (user_id, display_name, active, created_at, last_seen) VALUES (%s, %s, TRUE, %s, %s)", (body.user_id, display_name, now, now))
        except Exception as error:
            if "unique" in str(error).lower() or "duplicate" in str(error).lower():
                raise HTTPException(409, "user_id already exists") from error
            raise
        row = execute(connection, "SELECT user_id, display_name, active, created_at, last_seen FROM users WHERE user_id = %s", (body.user_id,)).fetchone()
    return {**dict(row), "active": bool(row["active"]), "online": False}


@app.patch("/api/admin/users/{user_id}")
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
    assignments = ", ".join(f"{field} = %s" for field in changes)
    with db_session() as connection:
        cursor = execute(connection, f"UPDATE users SET {assignments} WHERE user_id = %s", (*changes.values(), user_id))
        if cursor.rowcount == 0:
            raise HTTPException(404, "User not found")
        row = execute(connection, "SELECT user_id, display_name, active, created_at, last_seen FROM users WHERE user_id = %s", (user_id,)).fetchone()
    if changes.get("active") is False:
        await disconnect_user(user_id, "User disabled")
    for room_id, room in tuple(rooms.items()):
        changed = False
        for player_id, player in tuple(room["players"].items()):
            if player["userId"] != user_id:
                continue
            if "display_name" in changes:
                player["name"] = changes["display_name"]
                changed = True
        if changed:
            await broadcast(room_id, public_state(room_id))
    online = any(player["userId"] == user_id for room in rooms.values() for player in room["players"].values())
    return {**dict(row), "active": bool(row["active"]), "online": online}


@app.delete("/api/admin/users/{user_id}")
async def delete_user(user_id: str) -> dict[str, bool]:
    validate_user_id(user_id)
    with db_session() as connection:
        execute(connection, "DELETE FROM user_inventories WHERE user_id = %s", (user_id,))
        cursor = execute(connection, "DELETE FROM users WHERE user_id = %s", (user_id,))
        if cursor.rowcount == 0:
            raise HTTPException(404, "User not found")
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


async def serve_actor(socket: WebSocket, room_id: str, player: dict[str, Any]) -> None:
    room = get_room(room_id)
    player_id = player["id"]
    room["player_sockets"][player_id] = socket
    room["players"][player_id] = player
    try:
        inventory = user_inventory(player["userId"]) if player["kind"] == "player" else None
        await socket.send_json({
            "inventory": inventory,
            "type": "welcome", "playerId": player_id, "userId": player["userId"],
            "displayName": player["name"], "world": WORLD, "player": player, **load_map(),
        })
        # Subscribe only after welcome, even when several controllers join together.
        room["sockets"].add(socket)
        await broadcast(room_id, public_state(room_id))
        while True:
            try:
                message = await socket.receive_json()
            except (ValueError, TypeError):
                continue
            if room["player_sockets"].get(player_id) is not socket:
                break
            if not isinstance(message, dict):
                continue
            kind = message.get("type")
            if kind == "move":
                if move_player(player, message):
                    await broadcast(room_id, {"type": "player", "player": player})
            elif player["kind"] == "npc":
                # NPC controllers may move their own actor; farming stays with users.
                continue
            elif kind == "inventory":
                if message.get("action") == "sort":
                    user_inventory(player["userId"], sort=True)
                    await sync_inventory(player["userId"])
            elif kind == "plot":
                try:
                    x, y = int(message.get("x", -1)), int(message.get("y", -1))
                except (TypeError, ValueError, OverflowError):
                    continue
                if WORLD["borderTiles"] <= x < WORLD["width"] - WORLD["borderTiles"] and WORLD["borderTiles"] <= y < WORLD["height"] - WORLD["borderTiles"]:
                    key = f"{x},{y}"
                    action = message.get("action")
                    plot = dict(room["plots"].get(key, {"x": x, "y": y}))
                    inventory = None
                    feedback = ""
                    try:
                        if action == "hoe":
                            if plot.get("seed"):
                                raise InventoryError("这里已经种下作物，请成熟后用收获工具采收")
                            plot["tilled"] = not plot.get("tilled", False)
                            if not plot["tilled"]:
                                plot.pop("watered", None)
                            feedback = "开垦了一块土地" if plot["tilled"] else "土地恢复原样"
                        elif action in ("water", "seed", "harvest"):
                            if not plot.get("tilled"):
                                raise InventoryError("先用锄头开垦土地")
                            if action == "water":
                                plot["watered"] = True
                                if plot.get("seed") and not plot.get("maturesAt"):
                                    plot["maturesAt"] = int((time.time() + GROWTH_SECONDS) * 1000)
                                feedback = "作物喝饱水啦"
                            elif action == "seed":
                                if plot.get("seed"):
                                    raise InventoryError("这块土地已经播种了")
                                inventory = user_inventory(player["userId"], "turnip_seed", -1)
                                plot["seed"] = "turnip"
                                if plot.get("watered"):
                                    plot["maturesAt"] = int((time.time() + GROWTH_SECONDS) * 1000)
                                feedback = "播下了 1 颗芜菁种子"
                            else:
                                if not plot.get("seed"):
                                    raise InventoryError("这里没有可以收获的作物")
                                if not plot.get("maturesAt"):
                                    raise InventoryError("先给作物浇水，它才能长大")
                                if time.time() * 1000 < plot["maturesAt"]:
                                    raise InventoryError("作物还没成熟，请稍等片刻")
                                inventory = user_inventory(player["userId"], "turnip", 1)
                                for field in ("seed", "watered", "maturesAt"):
                                    plot.pop(field, None)
                                feedback = "收获了 1 个芜菁，已放入背包"
                        else:
                            continue
                    except InventoryError as error:
                        await socket.send_json({"type": "action_result", "message": str(error)})
                        continue
                    # Commit the plot before yielding, so another tab cannot harvest twice.
                    room["plots"][key] = plot
                    await broadcast(room_id, {"type": "plot", "plot": plot, "actorId": player_id, "message": feedback})
                    if inventory is not None:
                        await sync_inventory(player["userId"])
            elif kind == "reset":
                room["plots"].clear()
                await broadcast(room_id, public_state(room_id))
    except (WebSocketDisconnect, OSError):
        pass
    finally:
        room["sockets"].discard(socket)
        # An old connection must never remove a replacement controller.
        if room["player_sockets"].get(player_id) is socket:
            room["player_sockets"].pop(player_id, None)
            room["players"].pop(player_id, None)
            await broadcast(room_id, public_state(room_id))


@app.websocket("/ws/{room_id}")
async def room_socket(socket: WebSocket, room_id: str) -> None:
    await socket.accept()
    user_id = socket.query_params.get("user_id", "")
    if not USER_ID_PATTERN.fullmatch(user_id):
        await reject_socket(socket, "Invalid user_id")
        return
    try:
        user = ensure_user(user_id)
    except Exception:
        await socket.send_json({"type": "error", "message": "Unable to load user"})
        await socket.close(code=1011, reason="Unable to load user")
        return
    if not user["active"]:
        await reject_socket(socket, "User disabled")
        return
    human_count = sum(p["kind"] == "player" for p in get_room(room_id)["players"].values())
    await serve_actor(socket, room_id, {
        "id": uuid.uuid4().hex[:8], "userId": user_id, "kind": "player",
        "name": user["display_name"], "x": WORLD["tileSize"] * 8, "y": WORLD["tileSize"] * 6,
        "color": ["#f28c6b", "#71a8d8", "#d8b34e", "#9b80c9"][human_count % 4],
        "facing": "down", "moving": False,
    })


@app.websocket("/ws/npc/{room_id}")
async def npc_socket(socket: WebSocket, room_id: str) -> None:
    await socket.accept()
    npc_id = socket.query_params.get("npc_id", "")
    name = socket.query_params.get("name", "").strip()
    character = socket.query_params.get("character", "")
    if not USER_ID_PATTERN.fullmatch(npc_id) or not 1 <= len(name) <= 32 or character not in NPC_CHARACTERS:
        await reject_socket(socket, "Invalid NPC identity")
        return
    player_id = f"npc:{npc_id}"
    if player_id in get_room(room_id)["players"]:
        await reject_socket(socket, "NPC already controlled")
        return
    index = NPC_CHARACTERS.index(character)
    # Spread residents along the two meadow paths on arrival.
    await serve_actor(socket, room_id, {
        "id": player_id, "userId": None, "kind": "npc", "character": character,
        "name": name, "x": (3 + index % 4 * 3) * WORLD["tileSize"],
        "y": (5 + index // 4) * WORLD["tileSize"],
        "color": "#d8b34e", "facing": "down", "moving": False,
    })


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

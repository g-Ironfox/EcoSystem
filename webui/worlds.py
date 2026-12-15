"""World registry. A game transaction sees exactly one server-generated schema."""
import asyncio
import os
import re
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field

from fastapi import HTTPException
from psycopg import sql

from database import db_session, world_schema, registry_session
from nutrition import OnlineSatiety
from positions import PositionWriter
from game_settings import read_overrides


@dataclass
class Runtime:
    room_id: str
    schema: str
    room: dict
    writer: PositionWriter = field(default_factory=PositionWriter)
    clock: OnlineSatiety = field(default_factory=OnlineSatiety)
    plot_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    tasks: list = field(default_factory=list)
    busy: int = 0
    settings: dict = field(default_factory=dict)
    settings_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    world_time_stop: asyncio.Event = field(default_factory=asyncio.Event)
    saved_world_time_ns: int = 0


running: dict[str, Runtime] = {}
current = ContextVar('current_world')
lock = asyncio.Lock()


@contextmanager
def bind(runtime):
    token = current.set(runtime)
    schema_token = world_schema.set(runtime.schema)
    try:
        yield
    finally:
        world_schema.reset(schema_token)
        current.reset(token)


def validate(room_id):
    if not re.fullmatch(r'[A-Za-z0-9_.-]{1,64}', room_id) or room_id in ('.', '..'):
        raise HTTPException(400, 'Invalid room_id')


def select_schema(conn, schema):
    conn.execute(sql.SQL('SET LOCAL search_path TO {}').format(sql.Identifier(schema)))


def allocate(conn, room_id, initialize, legacy=False):
    schema = 'acre_' + uuid.uuid4().hex
    conn.execute('INSERT INTO game_worlds(room_id, namespace) VALUES (%s,%s)', (room_id, schema))
    target = sql.Identifier(schema)
    conn.execute(sql.SQL('CREATE SCHEMA {}').format(target))
    if legacy:
        for table in ('users', 'user_inventories', 'game_storage', 'game_maps', 'game_migrations', 'player_positions'):
            if conn.execute('SELECT to_regclass(%s) AS name', (table,)).fetchone()['name']:
                conn.execute(sql.SQL('ALTER TABLE {} SET SCHEMA {}').format(sql.Identifier(table), target))
    select_schema(conn, schema)
    initialize(conn)
    select_schema(conn, os.environ.get('POSTGRES_SCHEMA', 'public'))
    return target


def bootstrap(initialize):
    with registry_session() as conn:
        conn.execute('SELECT pg_advisory_xact_lock(7261207)')
        base = os.environ.get('POSTGRES_SCHEMA', 'public')
        conn.execute(sql.SQL('CREATE SCHEMA IF NOT EXISTS {}').format(sql.Identifier(base)))
        first = not conn.execute("SELECT to_regclass('game_worlds') AS name").fetchone()['name']
        conn.execute('''CREATE TABLE IF NOT EXISTS game_worlds (
            room_id TEXT PRIMARY KEY, namespace TEXT UNIQUE NOT NULL,
            active BOOLEAN NOT NULL DEFAULT TRUE, created_at TIMESTAMPTZ NOT NULL DEFAULT now())''')
        if first:
            old = allocate(conn, 'meadow', initialize, legacy=True)
            ids = conn.execute(sql.SQL("SELECT DISTINCT room_id FROM {}.player_positions WHERE room_id <> 'meadow'").format(old)).fetchall()
            for row in ids:
                rid = row['room_id']
                target = allocate(conn, rid, initialize)
                conn.execute(sql.SQL('''INSERT INTO {}.users(user_id,display_name,skin_id,active,created_at,last_seen)
                    SELECT u.user_id,u.display_name,u.skin_id,u.active,u.created_at,u.last_seen FROM {}.users u
                    JOIN {}.player_positions p USING(user_id) WHERE p.room_id=%s ON CONFLICT DO NOTHING''').format(target,old,old), (rid,))
                conn.execute(sql.SQL('INSERT INTO {}.player_positions SELECT * FROM {}.player_positions WHERE room_id=%s').format(target,old), (rid,))
                conn.execute(sql.SQL('DELETE FROM {}.player_positions WHERE room_id=%s').format(old), (rid,))
        else:
            for row in conn.execute('SELECT namespace FROM game_worlds').fetchall():
                select_schema(conn, row['namespace'])
                initialize(conn)


def create(room_id, initialize):
    with registry_session() as conn:
        if conn.execute('SELECT 1 FROM game_worlds WHERE room_id=%s', (room_id,)).fetchone():
            raise HTTPException(409, '房间已存在')
        allocate(conn, room_id, initialize)


def list_records():
    with registry_session() as conn:
        return conn.execute('SELECT room_id, active, created_at FROM game_worlds ORDER BY created_at, room_id').fetchall()


def record(conn, room_id):
    row = conn.execute('SELECT namespace, active FROM game_worlds WHERE room_id=%s', (room_id,)).fetchone()
    if not row:
        raise HTTPException(404, 'Room not found')
    if not re.fullmatch('acre_[a-f0-9]{32}', row['namespace']):
        raise RuntimeError('Invalid world namespace')
    return row


def load(room_id):
    with registry_session() as conn:
        row = record(conn, room_id)
        if not row['active']:
            raise HTTPException(403, 'Room disabled')
        select_schema(conn, row['namespace'])
        checkpoint = conn.execute('SELECT elapsed_ns FROM game_world_time WHERE singleton').fetchone()
        return (row['namespace'], {p['cell']: p['body'] for p in conn.execute('SELECT * FROM game_plots')},
                read_overrides(conn), checkpoint['elapsed_ns'] if checkpoint else 0)


def write_world_time(connection, elapsed_ns):
    connection.execute('''INSERT INTO game_world_time (singleton, elapsed_ns) VALUES (TRUE, %s)
        ON CONFLICT (singleton) DO UPDATE SET elapsed_ns = GREATEST(game_world_time.elapsed_ns, EXCLUDED.elapsed_ns)''',
        (elapsed_ns,))


def save_world_time(elapsed_ns):
    with db_session() as connection:
        write_world_time(connection, elapsed_ns)


def manage(room_id, action, initialize):
    with registry_session() as conn:
        row = record(conn, room_id)
        if action in ('enable','disable'):
            conn.execute('UPDATE game_worlds SET active=%s WHERE room_id=%s', (action == 'enable',room_id))
            return
        if row['active'] or action not in ('delete','reset'):
            raise HTTPException(409, '请先停用房间')
        target = sql.Identifier(row['namespace'])
        conn.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(target))
        if action == 'delete':
            conn.execute('DELETE FROM game_worlds WHERE room_id=%s', (room_id,))
        else:
            conn.execute(sql.SQL('CREATE SCHEMA {}').format(target))
            select_schema(conn, row['namespace'])
            initialize(conn)


def clear_plots():
    with db_session() as conn:
        conn.execute('DELETE FROM game_plots')

"""One supervised process per resident. Only the parent consumes commands."""
import asyncio
import json
import logging
import multiprocessing as mp
import os
import signal
import threading
import time
from dataclasses import dataclass, replace

from redis import Redis, RedisError

from .activity import Activity
from .behavior import RESIDENTS
from .control import COMMANDS, Config, client, connection_options, snapshot
from .service import LOG, NpcController, Settings, health_server


def run_worker(slot, settings, version, stop):
    logging.basicConfig(level=logging.INFO)
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    resident = RESIDENTS[slot]
    controller = NpcController(resident, settings, stop, slot, len(RESIDENTS))
    controller.activity = Activity(resident.id, settings.room)
    with Redis(**connection_options()) as db:
        controller.start()
        try:
            while controller.is_alive() and not stop.is_set():
                state = dict(controller.status(), pid=os.getpid(), version=version, room=settings.room)
                try:
                    db.set(f'npc:status:{resident.id}', json.dumps(state), ex=5)
                    controller.activity.flush(db)
                except RedisError:
                    LOG.warning('Cannot publish %s status or activity', resident.id)
                stop.wait(1)
        finally:
            stop.set()
            controller.join()
            try:
                controller.activity.flush(db)
            except RedisError:
                LOG.warning('Final activity flush failed for %s', resident.id)


@dataclass
class Worker:
    process: mp.Process
    stop: object
    version: int
    config: Config

    async def close(self):
        self.stop.set()
        await asyncio.to_thread(self.process.join, 8)
        if self.process.is_alive():
            self.process.kill()
            await asyncio.to_thread(self.process.join)
        self.process.close()


class Supervisor:
    def __init__(self, settings):
        self.settings = settings
        self.context = mp.get_context('spawn')
        self.workers = {}
        self.shutdown = asyncio.Event()
        self.health = {'status': 'starting'}
        self.updated = 0

    def status(self):
        if time.monotonic() - self.updated > 6:
            return {'status': 'starting'}
        return self.health

    async def initialize(self, db):
        s = self.settings
        async with db.pipeline() as pipe:
            for i, resident in enumerate(RESIDENTS):
                config = Config(enabled=i < s.count, room=s.room, speed=s.speed, tick_hz=s.tick_hz, seed=s.seed)
                pipe.hsetnx(f'npc:config:{resident.id}', 'body', config.model_dump_json())
            await pipe.execute()

    async def reconcile(self, db):
        rows = await snapshot(db)
        if any(row['config'] is None for row in rows):
            await self.initialize(db)
            rows = await snapshot(db)
        retiring = []
        for row in rows:
            worker = self.workers.get(row['id'])
            if worker and (row['iteration'] or not worker.process.is_alive() or worker.version != row['version']
                           or worker.config != row['config']):
                retiring.append(self.workers.pop(row['id']).close())
        await asyncio.gather(*retiring)
        states = []
        for slot, row in enumerate(rows):
            key, config = row['id'], row['config']
            if row['iteration']:
                # Acknowledge only after the worker has exited and flushed its activity.
                if row['phase'] == 'stopping':
                    await db.delete(f'npc:status:{key}')
                    await db.set(f'npc:offline:{key}', row['iteration'], ex=30)
                continue
            if not config.enabled or self.shutdown.is_set():
                continue
            if key not in self.workers:
                settings = replace(self.settings, **config.model_dump(exclude={'enabled'}))
                stop = self.context.Event()
                process = self.context.Process(target=run_worker, name=key,
                                               args=(slot, settings, row['version'], stop))
                process.start()
                self.workers[key] = Worker(process, stop, row['version'], config)
            state = row['status']
            if not state or state['pid'] != self.workers[key].process.pid or state['version'] != row['version']:
                state = dict(id=key, room=config.room, connected=False, phase='starting')
            states.append(state)
        connected = sum(s['connected'] for s in states)
        rooms = {s['room'] for s in states}
        self.health = dict(status='ok' if connected == len(states) else 'starting',
                           connected=connected, expected=len(states), npcs=states,
                           room=next(iter(rooms)) if len(rooms) == 1 else None)
        self.updated = time.monotonic()

    async def run(self):
        # Commands are wake-ups, not authoritative state. Timeout also repairs
        # missed events and detects exited children, even with no UI running.
        async with client() as db:
            while not self.shutdown.is_set():
                try:
                    await self.reconcile(db)
                    await db.blpop(COMMANDS, timeout=1)
                except RedisError as exc:
                    LOG.warning('Redis unavailable: %s', exc)
                    await asyncio.sleep(1)


async def serve():
    supervisor = Supervisor(Settings.from_env())
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: loop.call_soon_threadsafe(supervisor.shutdown.set))
    server = health_server(supervisor)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    task = asyncio.create_task(supervisor.run())
    task.add_done_callback(lambda _: supervisor.shutdown.set())
    try:
        await supervisor.shutdown.wait()
        # Let any in-flight retirements finish before closing remaining workers.
        await asyncio.wait_for(task, timeout=10)
    finally:
        await asyncio.gather(*(worker.close() for worker in supervisor.workers.values()))
        server.shutdown()
        server.server_close()


def main():
    logging.basicConfig(level=logging.INFO)
    asyncio.run(serve())

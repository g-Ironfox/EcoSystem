from __future__ import annotations

import json
import logging
import os
import random
import signal
import threading
import time
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import quote, urlencode, urlsplit

from websockets.sync.client import connect

from .behavior import RESIDENTS, Resident
from .action_runtime import ActionRuntime

LOG = logging.getLogger("little-acre.npc")


@dataclass(frozen=True)
class Settings:
    game_url: str = "ws://127.0.0.1:8000"
    room: str = "meadow"
    count: int = len(RESIDENTS)
    speed: float = 40.0
    tick_hz: float = 10.0
    seed: int = 0
    algorithm: str = ''
    health_port: int = 9000

    def __post_init__(self) -> None:
        url = urlsplit(self.game_url)
        if url.scheme not in ("ws", "wss") or not url.netloc or url.path not in ("", "/") or url.query or url.fragment:
            raise ValueError("GAME_WS_URL must be a ws:// or wss:// server origin")
        if not self.room or len(self.room) > 64 or not all(c.isascii() and (c.isalnum() or c in "_.-") for c in self.room):
            raise ValueError("NPC_ROOM must be 1-64 letters, digits, dots, underscores, or hyphens")
        if not 0 <= self.count <= len(RESIDENTS):
            raise ValueError(f"NPC_COUNT must be between 0 and {len(RESIDENTS)}")
        if not 0 < self.speed <= 200 or not 1 <= self.tick_hz <= 30:
            raise ValueError("NPC_SPEED must be in (0, 200]; NPC_TICK_HZ must be in [1, 30]")
        if not 0 <= self.health_port <= 65535:
            raise ValueError("NPC_HEALTH_PORT must be in [0, 65535]")

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            game_url=os.environ.get("GAME_WS_URL", "ws://127.0.0.1:8000").rstrip("/"),
            room=os.environ.get("NPC_ROOM", "meadow"),
            count=int(os.environ.get("NPC_COUNT", str(len(RESIDENTS)))),
            speed=float(os.environ.get("NPC_SPEED", "40")),
            tick_hz=float(os.environ.get("NPC_TICK_HZ", "10")),
            seed=int(os.environ.get("NPC_RANDOM_SEED", "0")),
            health_port=int(os.environ.get("NPC_HEALTH_PORT", "9000")),
        )


class NpcController(threading.Thread):
    def __init__(self, resident: Resident, settings: Settings, stop_event: threading.Event,
                 slot: int = 0, residents: int = 1):
        super().__init__(name=f"npc-{resident.id}")
        self.resident, self.settings, self.stop_event = resident, settings, stop_event
        self.slot, self.residents = slot, residents
        self.rng = random.Random(f"{settings.seed}:{resident.id}")
        self.activity = None
        self._lock = threading.Lock()
        self._status: dict[str, Any] = {
            "id": resident.id, "name": resident.name, "thread": self.name,
            "connected": False, "phase": "connecting", "connections": 0,
            "x": None, "y": None, "last_error": None,
        }

    def _update(self, **values: Any) -> None:
        with self._lock:
            self._status.update(values)

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {**self._status, "alive": self.is_alive()}

    @property
    def url(self) -> str:
        query = urlencode({"user_id": self.resident.id})
        return f"{self.settings.game_url.rstrip('/')}/ws/{quote(self.settings.room, safe='')}?{query}"

    def _control(self, socket: Any, welcome: dict[str, Any]) -> None:
        with ActionRuntime(welcome, self.slot, self.residents, self.settings.speed, self.settings.algorithm) as farmer:
            farmer.trace = self._log if self.activity else None
            self._execute(socket, farmer)

    def _log(self, kind, detail):
        if self.activity is not None:
            self.activity.record(kind, detail)

    def _execute(self, socket: Any, farmer: ActionRuntime) -> None:
        self._update(connected=True, phase=farmer.phase, x=farmer.x, y=farmer.y, last_error=None,
                     connections=self.status()["connections"] + 1)
        LOG.info("%s joined room %s on %s", self.resident.name, self.settings.room, self.name)
        # Executor ticks drive movement and holds independently of AgLang decisions.
        period = min(1 / self.settings.tick_hz, farmer.HEARTBEAT_SECONDS)
        previous = time.monotonic()
        deadline = heartbeat_at = previous
        while not self.stop_event.is_set():
            now = time.monotonic()
            if now >= heartbeat_at:
                socket.send(json.dumps({"type": "heartbeat"}))
                heartbeat_at = now + 1
            tick_due = now >= deadline
            decision_at = farmer.decision_at()
            if tick_due or (decision_at is not None and now >= decision_at):
                payloads = farmer.step(now, now - previous, tick=tick_due)
                if tick_due:
                    previous, deadline = now, now + period
                for payload in payloads:
                    socket.send(json.dumps(payload))
                    self._log("request", payload)
                self._update(phase=farmer.phase, x=farmer.x, y=farmer.y,
                             field=farmer.field, batches=farmer.batches, last_error=farmer.last_error)
            decision_at = farmer.decision_at()
            next_wake = deadline if decision_at is None else min(deadline, decision_at)
            try:
                incoming = json.loads(socket.recv(timeout=max(0.001, min(next_wake - time.monotonic(), 0.2))))
            except TimeoutError:
                continue
            self._log("event", incoming)
            if incoming.get("type") == "error":
                raise RuntimeError(incoming.get("message", "Game rejected controller"))
            if incoming.get("type") != "heartbeat":
                farmer.receive(incoming, time.monotonic())

    def run(self) -> None:
        delay = 0.5
        while not self.stop_event.is_set():
            connected_at = None
            try:
                self._update(phase="connecting")
                with connect(self.url, open_timeout=3, close_timeout=1, ping_interval=20,
                             ping_timeout=20, compression=None, proxy=None) as socket:
                    welcome = json.loads(socket.recv(timeout=3))
                    self._log("event", welcome)
                    if welcome.get("type") != "welcome" or welcome.get("userId") != self.resident.id:
                        raise RuntimeError(welcome.get("message", "Missing user welcome"))
                    connected_at = time.monotonic()
                    self._control(socket, welcome)
            except Exception as error:
                self._update(last_error=f"{type(error).__name__}: {error}")
                if not self.stop_event.is_set():
                    LOG.warning("%s disconnected: %s; retrying in %.1fs", self.resident.id, error, delay)
            finally:
                self._update(connected=False, phase="stopped" if self.stop_event.is_set() else "reconnecting")
            if connected_at is not None and time.monotonic() - connected_at >= 5:
                delay = 0.5
            if self.stop_event.wait(delay + self.rng.uniform(0, delay * 0.2)):
                break
            delay = min(delay * 2, 15)
        self._update(connected=False, phase="stopped")


class NpcService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.stop_event = threading.Event()
        self.controllers = [NpcController(resident, settings, self.stop_event, slot, len(RESIDENTS))
                            for slot, resident in enumerate(RESIDENTS[:settings.count])]

    def start(self) -> None:
        for controller in self.controllers:
            controller.start()

    def status(self) -> dict[str, Any]:
        residents = [controller.status() for controller in self.controllers]
        healthy = not self.stop_event.is_set() and all(n["connected"] and n["alive"] for n in residents)
        return {"status": "ok" if healthy else "starting", "room": self.settings.room,
                "expected": len(residents), "connected": sum(n["connected"] for n in residents), "npcs": residents}

    def stop(self) -> None:
        self.stop_event.set()
        deadline = time.monotonic() + 8
        for controller in self.controllers:
            if controller.ident is not None:
                controller.join(timeout=max(0, deadline - time.monotonic()))
        alive = [controller.name for controller in self.controllers if controller.is_alive()]
        if alive:
            raise RuntimeError(f"Controllers did not stop: {alive}")


def health_server(service: NpcService) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path not in ("/health", "/health/"):
                self.send_error(404)
                return
            status = service.status()
            body = json.dumps(status, ensure_ascii=False).encode("utf-8")
            self.send_response(200 if status["status"] == "ok" else 503)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: Any) -> None:
            pass

    return ThreadingHTTPServer(("0.0.0.0", service.settings.health_port), Handler)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    service = NpcService(Settings.from_env())
    server = health_server(service)
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: service.stop_event.set())
    health_thread = threading.Thread(target=server.serve_forever, name="npc-health", daemon=True)
    health_thread.start()
    LOG.info("Starting %d NPC controller threads", len(service.controllers))
    try:
        service.start()
        service.stop_event.wait()
    finally:
        service.stop()
        server.shutdown()
        server.server_close()
        health_thread.join(timeout=2)
        LOG.info("NPC service stopped")


if __name__ == "__main__":
    main()

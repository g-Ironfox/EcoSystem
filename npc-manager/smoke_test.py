"""Run against disposable manager + NPC containers with two enabled residents.

The mock game listens on loopback:8079. Run in their shared test network
namespace, with GAME_HTTP_URL and GAME_WS_URL pointed at that port.
"""
import json
import threading
import time
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

app = FastAPI()


@app.get('/api/admin/rooms')
def rooms():
    return [dict(room_id=r, active=r != 'closed') for r in ('meadow', 'lake', 'closed')]


@app.websocket('/ws/{room}')
async def join(ws: WebSocket, room: str, user_id: str):
    await ws.accept()
    await ws.send_json(dict(type='welcome', userId=user_id, player=dict(id=user_id, x=96, y=96),
                            world=dict(width=18, height=12, tileSize=32), map=dict(terrain=[], objects=[])))
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        pass


def api(path, body=None):
    request = Request('http://127.0.0.1:8000/api/'+path)
    if body is not None:
        request.method = 'PUT'
        request.add_header('Content-Type', 'application/json')
        request.data = json.dumps(body).encode()
    with urlopen(request, timeout=5) as response:
        return json.load(response)


def wait_for(predicate):
    for _ in range(120):
        rows = api('npcs')
        if predicate(rows):
            return rows
        time.sleep(.25)
    raise AssertionError(rows[:2])


def online(row):
    s = row['status']
    return s and s['connected'] and s['version'] == row['version']


class ControlTest(unittest.TestCase):
    def test_control(self):
        threading.Thread(target=uvicorn.run, args=(app,), kwargs={'port':8079}, daemon=True).start()
        first, second, *_ = wait_for(lambda rows: all(map(online, rows[:2])))
        path = f"npcs/{first['id']}?version={first['version']}"
        config = first['config']
        for patch in [dict(room='closed'), dict(room='..'), dict(speed=0), dict(tick_hz=31)]:
            with self.assertRaises(HTTPError) as error:
                api(path, config | patch)
            self.assertEqual(error.exception.code, 422)
        target = 'lake' if config['room'] == 'meadow' else 'meadow'
        api(path, config | dict(room=target, speed=51))
        with self.assertRaises(HTTPError) as error:
            api(path, config)
        self.assertEqual(error.exception.code, 409)
        moved, other, *_ = wait_for(lambda rows: online(rows[0]) and rows[0]['status']['room'] == target)
        self.assertNotEqual(first['status']['pid'], moved['status']['pid'])
        self.assertEqual(second['status']['pid'], other['status']['pid'])
        api(f"npcs/{first['id']}?version={moved['version']}", config | dict(enabled=False))
        stopped = wait_for(lambda rows: not rows[0]['status'])[0]
        api(f"npcs/{first['id']}?version={stopped['version']}", config)
        restored = wait_for(lambda rows: online(rows[0]))
        self.assertEqual(second['status']['pid'], restored[1]['status']['pid'])


if __name__ == '__main__':
    unittest.main()

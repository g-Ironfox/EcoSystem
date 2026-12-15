"""One AgLang decision per action. Python owns the wire protocol, not the policy."""
from collections import deque
from functools import lru_cache
from pathlib import Path
import uuid

from .farm_world import FarmWorld
from .vendor import aglang
from .vendor.aglang.arena import Arena

WAIT, MOVE, TILL, PLANT, WATER, HARVEST, MACHINE, EAT, DEPOSIT = range(9)
CONTINUE, INTERRUPT = 9, 10
SUCCESS, REJECTED, TIMEOUT, INTERRUPTED = range(4)
PLOTS = {TILL: ('hoe', 'hoe', 'tilling'), PLANT: ('seed', 'wheat_seed', 'sowing'),
         WATER: ('water', 'water', 'watering'), HARVEST: ('harvest', 'scythe', 'harvesting')}
OBJECTS = {'thresher': 1, 'stone-mill': 2, 'prep-board': 3, 'oven': 4, 'crate': 5}
EVENTS = {'state': 1, 'map': 3, 'inventory': 4, 'plot': 5, 'machine': 6}
ACTION_NAMES = {WAIT: 'wait', MOVE: 'move', TILL: 'till', PLANT: 'plant', WATER: 'water',
                HARVEST: 'harvest', MACHINE: 'machine', EAT: 'eat', DEPOSIT: 'deposit',
                CONTINUE: 'continue', INTERRUPT: 'interrupt'}


@lru_cache(maxsize=32)
def program(source=''):
    if not source:
        source = Path(__file__).with_name('farm_policy.ag').read_text(encoding='utf-8')
    return aglang.compile(source)


class ActionRuntime(FarmWorld):
    def __init__(self, welcome, slot, residents, speed=40, algorithm=''):
        super().__init__(welcome, slot, residents, speed)
        self.connection = welcome.get('connectionId')
        self.trace = None
        self.vm = program(algorithm).create_vm(memory_limit=250_000)
        self.memory = self.vm.alloc('struct Memory')
        self.decide = self.vm.function('decide', returns=aglang.AgType.struct('Action'))
        # Observations are bounded; the terminal event is never evicted by broadcasts.
        self.events = deque()
        self.next_decision = 0.0
        self.wake = None
        self.active = WAIT
        self.cancelling = False
        self.target_changed = False
        self.target = 0
        self.deadline = 0.0
        self.awaiting_inventory = False
        self._map()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.vm.close()

    def _map(self):
        self.soil = {(c['x'], c['y']) for c in self.document.get('terrain', []) if c['type'] == 'soil'}
        self.objects = [o for o in self.document.get('objects', []) if o['type'] in OBJECTS]
        self.indices = {o['id']: i for i, o in enumerate(self.objects)}
        self.field_indices = {cell: i for i, cell in enumerate(self.fields)}

    def _finish(self, outcome, error=None):
        if self.trace:
            self.trace('result', dict(action=ACTION_NAMES.get(self.active, str(self.active)), target=self.target,
                                      outcome=('success', 'rejected', 'timeout', 'interrupted')[outcome], message=error))
        self._queue(dict(kind=2, action=self.active, target=self.target, outcome=outcome))
        self.last_error = error
        self.active = WAIT
        self.cancelling = False
        self.job = None
        self.awaiting_inventory = False
        self.wake = None
        self.phase = 'blocked' if error else 'waiting_field'

    def _queue(self, event):
        if len(self.events) >= 256:
            # Only one action can finish between decisions. Preserve its result
            # even if the room floods the queue with newer observations.
            oldest = 1 if self.events[0]['kind'] == 2 else 0
            del self.events[oldest]
        self.events.append(event)

    def decision_at(self):
        if not self.ready or self.cancelling:
            return None
        if self.events:
            return self.next_decision
        if self.active:
            return None
        return None if self.wake is None else max(self.wake, self.next_decision)

    def receive(self, event, now):
        kind = event.get('type')
        if kind == 'player':
            player = event['player']
            if (self.active == MOVE and player['id'] == self.actor_id and not player['moving']
                    and event.get('sourceConnectionId') == self.connection
                    and (player['x'], player['y']) == self.stop_position):
                if self.cancelling:
                    self._finish(INTERRUPTED, 'Interrupted')
                else:
                    self._finish(SUCCESS)
            return
        if kind == 'action_result':
            if self.active and (not event.get('jobId') or self.job and event['jobId'] == self.job['job_id']):
                self._finish(REJECTED, event.get('message', 'Action rejected'))
            return
        if kind not in EVENTS:
            return
        index = -1
        if kind == 'state':
            self.ready = True
            self.plots = dict(event.get('plots', {}))
            self.occupied_machines = dict(event.get('occupiedMachines', {}))
            if 'serverTime' in event:
                self.clock_offset = event['serverTime'] / 1000 - now
        elif kind == 'map':
            self.document = event['map']
            self.fields = self._fields()
            self._map()
            if self.active == MOVE or self.job and self.job_object not in self.objects:
                self.target_changed = True
        elif kind == 'inventory':
            self.inventory = event['inventory']
            self.satiety = self.inventory.get('satiety', 100)
            self.starvation_seconds = self.inventory.get('starvationSeconds', 0)
            self.starvation_limit = self.inventory.get('starvationLimitSeconds', 600)
            self.last_inventory_at = now
            if self.inventory.get('lifeState') == 'dead' and self.active:
                self._finish(INTERRUPTED, 'Dead')
            elif (self.awaiting_inventory or self.active == EAT and self.quantity('bread') < self.before
                  or self.active == DEPOSIT and event.get('storageId') == self.storage_id
                  and self.inventory.get('slots') != self.before):
                self._finish(SUCCESS)
        elif kind == 'plot':
            plot = event['plot']
            cell = plot['x'], plot['y']
            self.plots[f'{cell[0]},{cell[1]}'] = plot
            index = self.field_indices.get(cell, -1)
            if self.active in PLOTS and self.field == cell and event.get('actorId') == self.actor_id:
                if self.active in (PLANT, HARVEST):
                    self.awaiting_inventory = True
                else:
                    self._finish(SUCCESS)
            elif self.active == MOVE and index >= 0 and index == self.target:
                self.target_changed = True
        elif kind == 'machine':
            mid, jid, state = event['machineId'], event.get('jobId'), event['state']
            index = self.indices.get(mid, -1)
            if state == 'working':
                if self.occupied_machines.get(mid) == jid:
                    return
                self.occupied_machines[mid] = jid
            elif self.occupied_machines.get(mid) == jid:
                self.occupied_machines.pop(mid, None)
            if (self.job and self.job['job_id'] == jid and self.job['machine_id'] == mid
                    and event.get('actorId') == self.actor_id):
                if state == 'complete':
                    self.batches += 1
                    self.job = None
                    self.awaiting_inventory = True
                    self.deadline = now + self.ACK_TIMEOUT
                elif state in ('error', 'cancelled'):
                    outcome = INTERRUPTED if self.cancelling and state == 'cancelled' else REJECTED
                    self._finish(outcome, event.get('message') or state)
        if kind != 'plot' or index >= 0:
            self._queue(dict(kind=EVENTS[kind], action=0, target=index, outcome=0))

    def _position(self, target):
        if target >= 0:
            x, y = self.fields[target]
            return (x + .5) * self.tile, (y + .5) * self.tile
        obj = self.objects[-target - 1]
        x, y = obj['x'] * self.tile, obj['y'] * self.tile
        return (max(self.bounds[0], min(x, self.bounds[2])),
                max(self.bounds[1], min(y, self.bounds[3])))

    def _choose(self, now):
        satiety = self._estimated_satiety(now)
        slots = self.inventory.get('slots', [])
        view = dict(now=now, server_time=now + self.clock_offset, x=self.x, y=self.y,
                    speed=self.speed, satiety=satiety,
                    survival=self.starvation_limit - self._estimated_starvation(now, satiety),
                    ready=int(self.ready), dead=int(self.inventory.get('lifeState') == 'dead'),
                    active=self.active, target=self.target, target_changed=int(self.target_changed),
                    can_interrupt=int(self.active == MOVE or self.job is not None),
                    hoe=self.quantity('hoe'), seeds=self.quantity('wheat_seed'), water=self.quantity('water'),
                    scythe=self.quantity('scythe'), wheat=self.quantity('wheat'), flour=self.quantity('flour'),
                    dough=self.quantity('dough'), bread=self.quantity('bread'), used=sum(bool(s) for s in slots),
                    surplus=sum(1 for s in slots if s and s['itemId'] not in
                                ('hoe', 'water', 'scythe', 'bread', 'turnip_seed', 'wheat_seed')))
        fields = []
        for i, cell in enumerate(self.fields):
            x, y = self._position(i)
            plot = self.plots.get(f'{cell[0]},{cell[1]}', {})
            crop = plot.get('seed')
            maturity = plot.get('maturesAt')
            fields.append(dict(x=x, y=y, soil=int(bool(plot.get('tilled') or cell in self.soil)),
                               crop=1 if crop == 'wheat' else 2 if crop else 0,
                               matures=maturity / 1000 if maturity is not None else -1.0))
        objects = []
        for i, obj in enumerate(self.objects):
            x, y = self._position(-i - 1)
            objects.append(dict(x=x, y=y, kind=OBJECTS[obj['type']], busy=int(obj['id'] in self.occupied_machines)))
        events = list(self.events)
        self.events.clear()
        if self.wake is not None and now >= self.wake:
            events.append(dict(kind=7, action=0, target=-1, outcome=0))
        self.wake = None
        with Arena(self.vm) as arena:
            def array(name, rows):
                return arena.array('struct ' + name, rows) if rows else arena.alloc('struct ' + name)
            result = self.decide(array('Event', events), len(events), view,
                                 array('Field', fields), len(fields), array('Object', objects), len(objects), self.memory)
        return result['kind'], result['target'], result['wake_at']

    def step(self, now, dt, *, tick=True):
        if not self.ready:
            return []
        if self.last_inventory_at is None:
            self.last_inventory_at = now
        if self.cancelling:
            if now >= self.deadline:
                raise TimeoutError('Cancellation was not acknowledged')
            return []
        if self.active and now >= self.deadline:
            messages = []
            if self.job:
                messages.append(dict(self.job, action='cancel'))
            elif self.active == MOVE:
                messages.append(self._move((self.x, self.y), 0))
            self._finish(TIMEOUT, 'Timeout')
            return messages
        due = self.decision_at()
        if due is not None and now + 1e-9 >= due:
            was_active = bool(self.active)
            self.next_decision = now + .1
            try:
                kind, index, wake_at = self._choose(now)
                if self.trace:
                    self.trace('action', dict(action=ACTION_NAMES.get(kind, str(kind)), target=index, wake_at=wake_at))
                if self.active:
                    if kind == INTERRUPT:
                        if self.job or self.active == MOVE:
                            return self._interrupt(now)
                        raise ValueError('Action cannot be interrupted')
                    if kind != CONTINUE:
                        raise ValueError('Active action requires CONTINUE or INTERRUPT')
                else:
                    if kind in (CONTINUE, INTERRUPT):
                        raise ValueError('No active action')
                    self.target_changed = False
                    self.active, self.target = kind, index
                    self.deadline = now + self.ACK_TIMEOUT
                    return self._start(kind, index, now, wake_at)
            except (aglang.AgError, IndexError, ValueError) as exc:
                if was_active:
                    self.last_error = f'AgLang: {exc}'
                else:
                    self._finish(REJECTED, f'AgLang: {exc}')
                    self.wake = self.next_decision = now + 2
                    return []
        if not tick:
            return []
        if self.active == MOVE and self.stop_position is None:
            message = self._move(self.destination, dt)
            if not message['moving']:
                self.stop_position = message['x'], message['y']
                self.deadline = now + self.ACK_TIMEOUT
            return [message]
        if self.job and now - self.sent >= self.HEARTBEAT_SECONDS - 1e-9:
            self.sent = now
            return [dict(self.job, action='hold')]
        return []

    def _interrupt(self, now):
        self.cancelling = True
        self.deadline = now + self.ACK_TIMEOUT
        if self.job:
            return [dict(self.job, action='cancel')]
        message = self._move((self.x, self.y), 0)
        self.stop_position = message['x'], message['y']
        return [message]

    def _start(self, kind, index, now, wake_at):
        if kind == WAIT:
            self.phase = 'blocked' if self.last_error else 'growing'
            if self.inventory.get('lifeState') == 'dead':
                self.phase = 'dead'
            self.wake = max(now + .1, wake_at) if wake_at > 0 else None
            return []
        if kind == MOVE:
            self.destination = self._position(index)
            self.stop_position = None
            dx, dy = self.destination[0] - self.x, self.destination[1] - self.y
            self.deadline += 2 * (abs(dx) + abs(dy)) / self.speed
            if index >= 0:
                self.field = self.fields[index]
                self.phase = 'walking_to_field'
            else:
                self.phase = 'walking_to_storage' if self.objects[-index-1]['type'] == 'crate' else 'walking_to_machine'
            return []
        if kind == EAT:
            self.phase, self.before = 'eating', self.quantity('bread')
            return [dict(type='eat', item_id='bread')]
        if index < 0 or kind not in (*PLOTS, MACHINE, DEPOSIT):
            raise ValueError('Invalid action')
        position = self._position(index if kind in PLOTS else -index-1)
        if abs(position[0] - self.x) + abs(position[1] - self.y) > .1:
            raise ValueError('Target not reached')
        if kind in PLOTS:
            self.field = x, y = self.fields[index]
            action, item, self.phase = PLOTS[kind]
            return [dict(type='plot', x=x, y=y, action=action, item_id=item)]
        obj = self.objects[index]
        if (obj['type'] == 'crate') != (kind == DEPOSIT):
            raise ValueError('Invalid object')
        if kind == DEPOSIT:
            self.phase, self.storage_id = 'storing', obj['id']
            self.before = self.inventory.get('slots')
            return [dict(type='storage', action='deposit_all', storage_id=self.storage_id)]
        self.phase = 'threshing' if obj['type'] == 'thresher' else 'working_' + obj['type']
        self.job_object, self.sent, self.deadline = obj, now, now + 30
        self.job = dict(type='machine', machine_id=obj['id'], job_id=uuid.uuid4().hex)
        return [dict(self.job, action='start')]

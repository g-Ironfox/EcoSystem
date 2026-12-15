"""Offline AgLang checks. Only synthetic observations, never a game socket."""
import json
import sys

from npc.action_runtime import ActionRuntime, WAIT, MOVE, CONTINUE, INTERRUPT
from npc.control import validate_algorithm


def check(source):
    if not source.strip():
        raise ValueError('Empty policy')
    validate_algorithm(source)
    cases = [
        ('hungry', ['bread'], {}, 'eat'),
        ('plant', ['wheat_seed'], {}, 'seed'),
        ('water', ['water'], dict(seed='wheat'), 'water'),
        ('harvest', ['scythe'], dict(seed='wheat', maturesAt=100), 'harvest'),
        ('dead', ['bread'], {}, 'wait'),
        ('moving', [], {}, 'continue'),
        ('target changed', [], {}, 'interrupt'),
    ]
    failures = []
    for name, items, plot, expected in cases:
        welcome = dict(player=dict(id='test', x=80, y=80), world=dict(width=5, height=5, tileSize=32),
                       map=dict(terrain=[dict(x=2, y=2, type='soil')]),
                       inventory=dict(slots=[dict(itemId=i, quantity=1) for i in items], satiety=10,
                                      lifeState='dead' if name == 'dead' else 'alive'))
        with ActionRuntime(welcome, 0, 1, algorithm=source) as runtime:
            runtime.receive(dict(type='state', serverTime=1000, plots={'2,2': plot}), 1)
            if expected in ('continue', 'interrupt'):
                runtime.active = MOVE
                runtime.target_changed = expected == 'interrupt'
            kind, target, wake = runtime._choose(1)
            if kind in (CONTINUE, INTERRUPT, WAIT):
                actual = {CONTINUE:'continue', INTERRUPT:'interrupt', WAIT:'wait'}[kind]
            else:
                requests = runtime._start(kind, target, 1, wake)
                actual = requests[0].get('action', requests[0]['type']) if requests else 'move'
            if actual != expected:
                failures.append(f'{name}: expected {expected}, got {actual}')
    return dict(ok=not failures, report='; '.join(failures) or f'{len(cases)}/{len(cases)} scenarios passed')


if __name__ == '__main__':
    try:
        result = check(sys.stdin.buffer.read().decode('utf-8'))
    except Exception as exc:
        result = dict(ok=False, report=str(exc)[:800])
    print(json.dumps(result))

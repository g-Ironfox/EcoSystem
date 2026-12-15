"""Exercise the production AgLang entry point with real plot and machine rules."""
import unittest
from unittest.mock import Mock

from npc.action_runtime import ActionRuntime, MOVE, TIMEOUT, REJECTED, INTERRUPTED, WAIT
from npc.tests.test_farming import FarmGame, WORLD
from webui.inventory import inventory_state


class ActionTests(unittest.TestCase):
    def setUp(self):
        game = self.game = FarmGame()
        game.player['x'] = 240
        game.document['terrain'] = [{'x': 7, 'y': 7, 'type': 'soil'}]
        welcome = dict(player=game.player, world=WORLD, map=game.document,
                       inventory=inventory_state(game.slots), connectionId='session')
        self.agent = game.farmer = ActionRuntime(welcome, 0, 12, 160)
        self.addCleanup(self.agent.vm.close)
        self.agent.receive(dict(type='state', serverTime=game.now * 1000), game.now)
        self.agent.decide = Mock(wraps=self.agent.decide)

    def test_move_ack_then_plant_and_timeout(self):
        a = self.agent
        a.x = 48
        self.assertEqual(a.step(0, .1), [])
        self.assertEqual(a.active, MOVE)
        for i in range(1, 100):
            move, = a.step(i / 10, .1)
            if not move['moving']:
                break
        self.assertEqual(a.decide.call_count, 1)
        player = dict(move, id=a.actor_id)
        a.receive(dict(type='player', player=player, sourceConnectionId='other'), 10)
        self.assertEqual(a.active, MOVE)
        a.receive(dict(type='player', player=player, sourceConnectionId='session'), 10)
        plot, = a.step(10, .1)
        self.assertEqual(plot['action'], 'seed')
        self.assertEqual(a.step(13.1, .1), [])
        self.assertEqual(a.events[-1]['outcome'], TIMEOUT)
        self.assertEqual(a.step(13.2, .1), [])
        self.assertEqual(a.active, WAIT)

    def test_activity_captures_decision_and_terminal_event(self):
        records = []
        self.agent.trace = lambda kind, detail: records.append((kind, detail))
        self.agent.step(0, .1)
        self.agent.receive(dict(type='action_result', status=409, message='occupied'), .01)
        self.assertEqual([(kind, detail['action']) for kind, detail in records],
                         [('action', 'plant'), ('result', 'plant')])
        self.assertEqual(records[-1][1]['outcome'], 'rejected')

    def test_rejection_and_minimum_interval(self):
        a = self.agent
        self.assertEqual(a.step(0, .1)[0]['action'], 'seed')
        a.receive(dict(type='action_result', status=409, message='occupied'), .01)
        self.assertEqual(a.events[-1]['outcome'], REJECTED)
        self.assertEqual(a.step(.099, .1), [])
        self.assertEqual(a.decide.call_count, 1)
        self.assertEqual(a.step(.1, .1), [])
        self.assertEqual(a.decide.call_count, 2)
        self.assertEqual(a.last_error, 'occupied')

    def test_full_wheat_cycle(self):
        game = self.game
        actions = set()
        for _ in range(1600):
            game.now += .1
            messages = self.agent.step(game.now, .1)
            self.assertLessEqual(len(messages), 1)
            for msg in messages:
                actions.add(msg.get('action', msg['type']))
                game.apply(msg)
                if msg['type'] == 'move':
                    self.agent.receive(dict(type='player', player=game.player,
                                            sourceConnectionId='session'), game.now)
            if self.agent.batches:
                break
        self.assertTrue({'seed', 'water', 'harvest', 'start', 'hold'} <= actions, actions)
        self.assertEqual(self.agent.batches, 1, self.agent.last_error)
        self.assertEqual(self.agent.quantity('straw'), 1)

    def test_death_interrupts_move(self):
        a = self.agent
        a.x = 48
        a.step(0, .1)
        a.receive(dict(type='inventory', inventory={'lifeState':'dead'}), .05)
        self.assertEqual(a.step(.1, .1), [])
        self.assertEqual(a.phase, 'dead')

    def test_food_chain_and_storage(self):
        a = self.agent
        for i, (machine, item) in enumerate([('stone-mill', 'wheat_seed'), ('prep-board', 'flour'), ('oven', 'dough')]):
            a.receive(dict(type='map', map={'objects':[dict(type=machine, x=7.5, y=7.5, id='obj')]}), i)
            a.receive(dict(type='inventory', inventory=dict(satiety=30, slots=[dict(itemId=item, quantity=5)])), i)
            start, = a.step(i, .1)
            self.assertEqual(start['action'], 'start')
            a.receive(dict(type='machine', machineId='obj', jobId=start['job_id'], actorId=a.actor_id, state='complete'), i)
            a.receive(dict(type='inventory', inventory={}), i)
        a.receive(dict(type='inventory', inventory=dict(satiety=30, slots=[dict(itemId='bread', quantity=1)])), 3)
        self.assertEqual(a.step(3, .1), [dict(type='eat', item_id='bread')])
        a.receive(dict(type='inventory', inventory=dict(slots=[dict(itemId='straw', quantity=1)]*18)), 4)
        a.receive(dict(type='map', map={'objects':[dict(type='crate', x=7.5, y=7.5, id='box')]}), 4)
        self.assertEqual(a.step(4, .1)[0]['action'], 'deposit_all')

    def test_machine_heartbeat_and_map_interruption(self):
        a = self.agent
        a.receive(dict(type='map', map={'objects':[dict(type='oven', x=7.5, y=7.5, id='oven')]}), 0)
        a.receive(dict(type='inventory', inventory=dict(satiety=30, slots=[dict(itemId='dough', quantity=1)])), 0)
        start, = a.step(0, .1)
        self.assertEqual(a.step(.1, .1), [])
        self.assertEqual(a.step(.2, .1), [dict(start, action='hold')])
        a.receive(dict(type='map', map={'objects':[]}), .25)
        self.assertEqual(a.step(.3, .1), [dict(start, action='cancel')])
        self.assertEqual(a.decide.call_count, 2)
        self.assertTrue(a.cancelling)
        self.assertEqual(a.step(.5, .1), [])
        self.assertEqual(a.decide.call_count, 2)
        a.receive(dict(type='machine', machineId='oven', jobId=start['job_id'], actorId=a.actor_id,
                       state='cancelled'), .51)
        self.assertEqual(a.active, WAIT)
        self.assertEqual(a.events[-2]['outcome'], INTERRUPTED)
        a.step(.51, .1)
        self.assertEqual(a.decide.call_count, 3)

    def test_moving_reconsiders_after_cooldown_and_keeps_walking(self):
        a = self.agent
        a.x = 48
        a.step(0, .1)
        a.receive(dict(type='inventory', inventory=inventory_state(self.game.slots)), .02)
        a.step(.05, .05)
        self.assertEqual(a.decide.call_count, 1)
        self.assertEqual(a.step(.1, .05, tick=False), [])
        self.assertEqual(a.decide.call_count, 2)
        self.assertEqual(a.active, MOVE)
        self.assertTrue(a.step(.15, .1)[0]['moving'])
        self.assertEqual(a.decide.call_count, 2)

    def test_movement_cancel_waits_for_stop_echo(self):
        a = self.agent
        a.x = 48
        a.step(0, .1)
        a.receive(dict(type='map', map=self.game.document), .02)
        a.step(.05, .05)
        stop, = a.step(.1, .05, tick=False)
        self.assertFalse(stop['moving'])
        self.assertEqual(a.step(.2, .1), [])
        self.assertEqual(a.decide.call_count, 2)
        a.receive(dict(type='player', player=dict(stop, id=a.actor_id), sourceConnectionId='session'), .21)
        self.assertEqual(a.events[-1]['outcome'], INTERRUPTED)
        a.step(.21, .01, tick=False)
        self.assertEqual(a.decide.call_count, 3)

    def test_script_error_does_not_send_or_fall_back(self):
        from npc.vendor.aglang import AgError
        self.agent.decide.side_effect = AgError('execution limit exceeded')
        self.assertEqual(self.agent.step(0, .1), [])
        self.assertIn('execution limit', self.agent.last_error)
        self.assertEqual(self.agent.step(.2, .1), [])
        self.assertEqual(self.agent.decide.call_count, 1)

    def test_idle_events_batch_in_order_until_cooldown_expires(self):
        a = self.agent
        a.receive(dict(type='inventory', inventory={}), 0)
        seen = []
        decide = a.decide

        def record(events, count, *args):
            seen.append([events[i]['kind'] for i in range(count)])
            return decide(events, count, *args)

        a.decide = record
        self.assertEqual(a.step(0, .1), [])
        self.assertIsNone(a.decision_at())
        a.receive(dict(type='inventory', inventory={}), .02)
        a.receive(dict(type='map', map=self.game.document), .03)
        self.assertEqual(a.decision_at(), .1)
        self.assertEqual(a.step(.09, .1), [])
        self.assertEqual(seen, [[1, 4]])
        self.assertEqual(a.step(.1, .1), [])
        self.assertEqual(seen, [[1, 4], [4, 3]])
        self.assertEqual(a.step(100, .1), [])
        self.assertEqual(len(seen), 2)
        a.receive(dict(type='inventory', inventory={}), 101)
        self.assertLessEqual(a.decision_at(), 101)
        a.step(101, .1)
        self.assertEqual(seen[-1], [4])

    def test_maturity_timer_does_not_need_a_server_event(self):
        a = self.agent
        a.receive(dict(type='inventory', inventory=dict(slots=[dict(itemId='scythe', quantity=1)])), 0)
        a.receive(dict(type='state', serverTime=1000000, plots={
            '7,7': dict(x=7, y=7, seed='wheat', tilled=True, maturesAt=1005000),
        }), 0)
        self.assertEqual(a.step(0, .1), [])
        self.assertEqual(a.decision_at(), 5)
        self.assertEqual(a.step(4.99, .1), [])
        self.assertEqual(a.decide.call_count, 1)
        self.assertEqual(a.step(5, .1)[0]['action'], 'harvest')

import json
import unittest
from unittest.mock import MagicMock

from npc.activity import Activity
from webui.world_time import WorldTime


class ActivityTests(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.log = Activity('alice', 'meadow', lambda: self.now / 1_000_000_000)
        self.world = WorldTime(lambda: self.now)
        self.world.heartbeat('alice')
        self.db = MagicMock()
        self.pipe = self.db.pipeline.return_value.__enter__.return_value

    def entries(self):
        return [json.loads(call.args[1]['entry']) for call in self.pipe.xadd.call_args_list]

    def test_rate_change(self):
        self.log.record('event', dict(type='state', worldTime=self.world.snapshot()))
        self.now += 250_000_000
        self.log.record('action', dict(action='wait'))
        self.world.set_minute_ms(1000)
        self.log.record('event', dict(type='settings', worldTime=self.world.snapshot()))
        self.now += 500_000_000
        self.log.record('request', dict(type='move'))
        self.log.flush(self.db)
        self.assertEqual([e['game_ms'] for e in self.entries()], [0, 150000, 150000, 180000])
        self.assertEqual([e['estimated'] for e in self.entries()], [False, True, False, True])
        self.pipe.xtrim.assert_called_once_with('npc:activity:alice', maxlen=5000, approximate=False)

    def test_retry_in_order(self):
        self.log.record('action', dict(action='plant'))
        self.pipe.execute.side_effect = OSError('offline')
        with self.assertRaises(OSError):
            self.log.flush(self.db)
        self.pipe.reset_mock(side_effect=True)
        self.log.record('event', dict(type='action_result', status=409))
        self.log.record('result', dict(outcome='rejected'))
        self.log.flush(self.db)
        self.assertEqual([e['kind'] for e in self.entries()], ['action', 'event', 'result'])
        self.assertTrue(all(e['room'] == 'meadow' for e in self.entries()))

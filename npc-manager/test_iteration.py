"""Requires a disposable Redis instance on a dedicated port and project root on PYTHONPATH."""
import asyncio
import json
import os
import unittest
from unittest.mock import patch, AsyncMock, Mock

from redis.asyncio import Redis
from fastapi import HTTPException
from iteration import Iterations, DEFAULT, GUIDE, RESIDENTS, generate
from policy_scope import check_scope
from npc.supervisor import Supervisor, Settings


class PolicyPromptTest(unittest.TestCase):
    def test_guide_and_scope_in_request(self):
        with patch.dict(os.environ, NPC_LLM_URL='https://example.org', NPC_LLM_MODEL='test'), patch('iteration.urlopen') as request:
            request.return_value.__enter__.return_value.read.return_value = json.dumps(
                {'choices': [{'message': {'content': 'candidate'}}]}).encode()
            self.assertEqual(generate('source', {}, 'retry'), 'candidate')
            messages = json.loads(request.call_args.args[0].data)['messages']
            self.assertIn(GUIDE.read_text(encoding='utf-8'), messages[0]['content'])
            self.assertIn('preceding struct Memory', messages[0]['content'])
            self.assertNotIn('thinking', json.loads(request.call_args.args[0].data))

    def test_deepseek_thinking(self):
        with patch.dict(os.environ, NPC_LLM_URL='https://api.deepseek.com', NPC_LLM_MODEL='deepseek-flash'), patch('iteration.urlopen') as request:
            request.return_value.__enter__.return_value.read.return_value = json.dumps(
                {'choices': [{'message': {'reasoning_content': 'mock reasoning', 'content': 'candidate'}}]}).encode()
            self.assertEqual(generate('source', {}, ''), 'candidate')
            self.assertEqual(json.loads(request.call_args.args[0].data)['thinking'], {'type': 'enabled'})

    def test_scope(self):
        original = DEFAULT.read_text(encoding='utf-8')
        check_scope(original, original.replace('double retry_at;', 'double retry_at; int failures;'))
        check_scope(original, original.replace('65.0', '66.0'))
        for candidate in (
            original.replace('int count,', 'int n,'),
            original.replace('double satiety;', 'float satiety;'),
            original.replace('WAIT, MOVE_TO', 'WAIT = 8, MOVE_TO'),
            original.replace('a < 0.0', 'a < 1.0'),
            original + '\nint helper() { return 0; }',
            original + '\n// comment only',
        ):
            with self.subTest(candidate=candidate[:100]), self.assertRaises(ValueError):
                check_scope(original, candidate)


@unittest.skipUnless(os.getenv('ITERATION_TEST_PORT'), 'set ITERATION_TEST_PORT to a disposable Redis port')
class SessionTest(unittest.IsolatedAsyncioTestCase):
    async def test_review(self):
        db = Redis(host='127.0.0.1', port=int(os.environ['ITERATION_TEST_PORT']), decode_responses=True)
        self.addAsyncCleanup(db.aclose)
        self.assertEqual(await db.dbsize(), 0)
        session = Iterations(db)
        self.addAsyncCleanup(session.close)
        supervisor = Supervisor(Settings(count=1))
        await supervisor.initialize(db)
        npc = RESIDENTS[0].id
        worker = Mock(version=0, close=AsyncMock())
        supervisor.workers[npc] = worker
        key = 'npc:config:' + npc
        legacy = json.loads(await db.hget(key, 'body'))
        legacy.pop('algorithm', None)
        original = json.dumps(legacy)
        await db.hset(key, 'body', original)
        source = DEFAULT.read_text(encoding='utf-8').replace('65.0', '66.0')
        forbidden = source.replace('double satiety;', 'float satiety;')
        with patch.dict(os.environ, NPC_LLM_URL='mock', NPC_LLM_MODEL='mock'), patch('iteration.generate', side_effect=[forbidden, source]) as generate:
            state = await session.command(npc, 'start', 0, '')
            token = state['token']
            task = session.tasks[token]
            await asyncio.sleep(.3)
            generate.assert_not_called()
            with self.assertRaises(HTTPException):
                await session.command(npc, 'start', 0, '')
            await supervisor.reconcile(db)
            worker.close.assert_awaited_once()
            await task
            review = await session.read(npc)
            self.assertEqual(review['phase'], 'review', review)
            self.assertEqual([step['phase'] for step in review['steps']],
                             ['stopping', 'preparing', 'editing', 'testing', 'editing', 'testing', 'review'])
            self.assertEqual([step['status'] for step in review['steps']],
                             ['done', 'done', 'done', 'rejected', 'done', 'passed', 'running'])
            self.assertEqual(review['steps'][3]['detail'], review['reports'][0])
            self.assertEqual(generate.call_args_list[0].args[0], DEFAULT.read_text(encoding='utf-8'))
            self.assertEqual(generate.call_args.args[0], DEFAULT.read_text(encoding='utf-8'))
            self.assertIn('Only the decide function body', review['reports'][0])
            self.assertEqual(generate.call_args.args[-1], review['reports'][0])
            self.assertEqual(await db.hget(key, 'body'), original)
            approved = await session.command(npc, 'approve', 0, token)
            self.assertEqual(approved['steps'][-1]['status'], 'done')
            self.assertNotIn('token', approved)
            self.assertNotIn('candidate', approved)
            self.assertEqual(json.loads(await db.hget(key, 'body'))['algorithm'], source)
            self.assertEqual(await db.hget(key, 'version'), '1')
            state = await session.command(npc, 'start', 1, '')
            await session.command(npc, 'cancel', 1, state['token'])
            self.assertEqual((await session.read(npc))['phase'], 'cancelled')
            self.assertEqual(await db.hget(key, 'version'), '1')
            generate.side_effect = ['invalid'] * 3
            state = await session.command(npc, 'start', 1, '')
            task = session.tasks[state['token']]
            await supervisor.reconcile(db)
            await task
            failed = await session.read(npc)
            self.assertEqual(failed['phase'], 'failed')
            self.assertNotIn('token', failed)
            self.assertEqual(len(failed['reports']), 3)
            self.assertEqual(failed['steps'][-1]['status'], 'rejected')
            self.assertEqual(await db.hget(key, 'version'), '1')
            self.assertTrue(json.loads(await db.hget(key, 'body'))['enabled'])


if __name__ == '__main__':
    unittest.main()

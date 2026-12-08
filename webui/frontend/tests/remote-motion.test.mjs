import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from 'typescript';

const source = await readFile(new URL('../src/remote-motion.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext } }).outputText;
const { RemoteMotion } = await import('data:text/javascript;base64,' + Buffer.from(js).toString('base64'));

// An irregular network cadence should still produce intermediate positions every frame.
test('remote movement interpolates between irregular snapshots without drifting after stop', () => {
  const motion = new RemoteMotion();
  motion.push({ x: 0, y: 20, facing: 'right', moving: true }, 0);
  motion.push({ x: 4, y: 20, facing: 'right', moving: true }, 100);
  motion.push({ x: 8, y: 20, facing: 'right', moving: false }, 210);
  assert.equal(motion.sample(170).x, 2);
  assert.ok(motion.sample(275).x > 4 && motion.sample(275).x < 8);
  assert.equal(motion.sample(329).moving, true);
  assert.equal(motion.sample(330).x, 8);
  assert.equal(motion.sample(330).moving, false);
  assert.equal(motion.sample(10000).x, 8);
});

test('unrelated broadcasts do not restart an actor interpolation or cause a snap', () => {
  const motion = new RemoteMotion();
  motion.push({ x: 0, y: 0 }, 0);
  motion.push({ x: 10, y: 0 }, 100);
  for (let t = 110; t <= 200; t += 10) motion.push({ x: 10, y: 0 }, t);
  assert.equal(motion.sample(170).x, 5);
  motion.push({ x: 500, y: 600, moving: false }, 300, true);
  assert.equal(motion.sample(300).x, 500);
});

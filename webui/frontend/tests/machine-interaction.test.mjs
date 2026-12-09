import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from 'typescript';
const source = (await readFile(new URL('../src/machine-interaction.ts', import.meta.url), 'utf8'))
  .replace("import rules from './assets/thresher-rules.json';", `const rules = ${await readFile(new URL('../src/assets/thresher-rules.json', import.meta.url), 'utf8')};`);
const compiled = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext } });
const { MachineInteraction, nearestThresher, thresherAtPoint, machineDefinitions } = await import(`data:text/javascript;base64,${Buffer.from(compiled.outputText).toString('base64')}`);
const machine = { id: 'mill', type: 'thresher', x: 10.5, y: 8 };
function client() {
  const sent = [], messages = [];
  return { sent, messages, interaction: new MachineInteraction(message => sent.push(message), message => messages.push(message)) };
}

test('a full local progress bar cannot produce results before the server confirms', () => {
  const { interaction, sent } = client();
  interaction.start(machine, 'keyboard', 0, 'job');
  assert.equal(interaction.progress(10000), 0);
  interaction.receive({ machineId: 'mill', jobId: 'job', state: 'working', elapsedMs: 9950, durationMs: 10000 }, 10000);
  assert.ok(interaction.progress(10500) < 1);
  assert.equal(sent.length, 1);
  interaction.receive({ machineId: 'mill', jobId: 'job', state: 'complete' }, 10500);
  assert.equal(interaction.progress(10500), 1);
  assert.equal(interaction.job, undefined);
  interaction.tick(12000);
  assert.equal(interaction.progress(12000), 0);
});

test('holding sends heartbeats, release cancels, and late replies cannot resume a cancelled hold', () => {
  const { interaction, sent } = client();
  interaction.start(machine, 'pointer', 0, 'job');
  interaction.tick(199);
  assert.equal(sent.length, 1);
  interaction.tick(200);
  assert.equal(sent[1].action, 'hold');
  interaction.cancel('keyboard');
  assert.ok(interaction.job);
  interaction.cancel('pointer');
  assert.equal(sent[2].action, 'cancel');
  interaction.receive({ machineId: 'mill', jobId: 'job', state: 'working', elapsedMs: 9000 }, 500);
  assert.equal(interaction.job, undefined);
  interaction.tick(800);
  assert.equal(sent.length, 3);
});

test('connection loss stops a hold and restarting uses a new batch', () => {
  const { interaction, sent, messages } = client();
  interaction.start(machine, 'keyboard', 0, 'old');
  interaction.tick(2001);
  assert.equal(interaction.job, undefined);
  assert.equal(sent.at(-1).action, 'cancel');
  assert.equal(messages.length, 1);
  interaction.start(machine, 'keyboard', 2100, 'new');
  interaction.receive({ machineId: 'mill', jobId: 'old', state: 'complete' }, 2200);
  assert.equal(interaction.job.id, 'new');
  assert.equal(interaction.progress(2200), 0);
});

test('machine hit testing and reach follow the same bottom-centre map anchor', () => {
  const map = { objects: [machine] };
  assert.equal(nearestThresher(map, 336, 272), machine);
  assert.equal(nearestThresher(map, 336, 305), undefined);
  assert.equal(thresherAtPoint(map, 336, 240), machine);
  assert.equal(thresherAtPoint(map, 336, 256), undefined);
});

for (const type of ['prep-board', 'oven']) {
  test(`${type} uses its recipe duration and waits for server completion`, () => {
    const { interaction } = client();
    const station = { ...machine, type };
    const definition = machineDefinitions[type];
    interaction.start(station, 'keyboard', 0, 'bakery');
    assert.equal(interaction.job.duration, definition.durationMs);
    interaction.receive({ machineId: station.id, jobId: 'bakery', state: 'working', elapsedMs: definition.durationMs - 50 }, 200);
    assert.ok(interaction.progress(500) < 1);
    interaction.receive({ machineId: station.id, jobId: 'bakery', state: 'complete' }, 500);
    assert.equal(interaction.progress(500), 1);
    assert.equal(interaction.completion.machine.type, type);
  });
}

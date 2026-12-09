import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from 'typescript';
const source = await readFile(new URL('../src/hotbar-model.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext } }).outputText;
const { HotbarModel, plotActionFor, machineInputError, itemQuantity } = await import('data:text/javascript;base64,' + Buffer.from(js).toString('base64'));

test('shortcuts follow item identity through sorting, depletion and replenishment', () => {
  const model = new HotbarModel();
  model.select(4);
  assert.equal(model.selection.id, 'wheat_seed');
  const before = { slots: [{ itemId: 'wood', quantity: 3 }, { itemId: 'wheat_seed', quantity: 2 }, { itemId: 'wheat_seed', quantity: 99 }], items: {} };
  assert.equal(itemQuantity(before, model.selection.id), 101);
  assert.equal(itemQuantity({ ...before, slots: [...before.slots].reverse() }, model.selection.id), 101);
  assert.equal(itemQuantity({ ...before, slots: [] }, model.selection.id), 0);
  assert.equal(itemQuantity(before, model.selection.id), 101);
  assert.equal(model.selection.id, 'wheat_seed');
});

test('reassigning an existing item swaps positions and never duplicates a binding', () => {
  const model = new HotbarModel();
  model.assign('wheat_seed', 2);
  assert.equal(model.slots[2].id, 'wheat_seed');
  assert.equal(model.slots[4].id, 'turnip_seed');
  model.assign('flour', 4);
  assert.equal(model.selection.id, 'flour');
  assert.equal(model.slots.filter(slot => slot?.id === 'flour').length, 1);
  model.assign('wood', 0);
  assert.equal(model.slots[0].id, 'hoe', 'tools remain accessible');
});

test('automatic placement selects existing shortcuts, fills empty slots and preserves tool slots', () => {
  const model = new HotbarModel();
  model.assign('wheat_seed');
  assert.equal(model.selectedIndex, 4);
  model.assign('flour'); model.assign('dough');
  assert.deepEqual(model.savedItems, ['turnip_seed', 'wheat_seed', 'flour', 'dough', null]);
  model.select(0);
  model.assign('bread');
  assert.equal(model.slots[7].id, 'bread');
  assert.equal(model.slots[0].id, 'hoe');
});

test('malformed saved settings recover and empty slots are truly empty hands', () => {
  for (const value of [null, {}, 'bad', [], [1, 2]]) assert.equal(new HotbarModel(value).slots[2].id, 'turnip_seed');
  const model = new HotbarModel(['wheat', 'wheat', {}, null, '../bad']);
  assert.deepEqual(model.savedItems, ['wheat', null, null, null, null]);
  model.select(4);
  assert.equal(model.selection, null);
  assert.equal(plotActionFor(model.selection), undefined);
  model.select(NaN); model.select(10); model.select(-1); model.select(1.5);
  assert.equal(model.selectedIndex, 4);
});

test('tools, seeds and materials resolve to distinct actions', () => {
  assert.equal(plotActionFor({ kind: 'tool', id: 'water' }), 'water');
  assert.equal(plotActionFor({ kind: 'item', id: 'turnip_seed' }), 'seed');
  assert.equal(plotActionFor({ kind: 'item', id: 'wheat_seed' }), 'seed');
  for (const id of ['wood', 'bread', 'unknown_seed']) assert.equal(plotActionFor({ kind: 'item', id }), undefined);
});

test('machine input checks the selected material and complete quantity across stacks', () => {
  const inventory = { slots: [{ itemId: 'wheat_seed', quantity: 1 }, { itemId: 'wheat_seed', quantity: 1 }], items: { wheat_seed: { name: '小麦种子' } } };
  assert.match(machineInputError({ kind: 'tool', id: 'hoe' }, inventory, { wheat_seed: 2 }), /选中小麦种子/);
  assert.equal(machineInputError({ kind: 'item', id: 'wheat_seed' }, inventory, { wheat_seed: 2 }), undefined);
  assert.match(machineInputError({ kind: 'item', id: 'wheat_seed' }, inventory, { wheat_seed: 3 }), /不足/);
});

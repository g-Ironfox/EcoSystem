import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from 'typescript';
const source = await readFile(new URL('../src/hotbar-model.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext } }).outputText;
const { HotbarModel, plotActionFor, machineInputError, itemQuantity } = await import('data:text/javascript;base64,' + Buffer.from(js).toString('base64'));

const inventory = { items: Object.fromEntries(Object.entries({ hoe: 'hoe', water: 'water', scythe: 'harvest', turnip_seed: 'seed', wheat_seed: 'seed' }).map(([id, plotAction]) => [id, { plotAction }])) };

test('inventory reconciliation keeps remaining stacks and clears exhausted items into persistent empty hands', () => {
  const model = new HotbarModel([null, null, 'dough', null, 'wheat_seed', null, null, null]);
  model.select(2);
  const stocked = { slots: [{ itemId: 'dough', quantity: 1 }, { itemId: 'wheat_seed', quantity: 1 }, { itemId: 'wheat_seed', quantity: 99 }], items: {} };
  assert.equal(model.reconcile(stocked), false);
  assert.equal(itemQuantity(stocked, 'wheat_seed'), 100);
  const remaining = { ...stocked, slots: [{ itemId: 'wheat_seed', quantity: 1 }] };
  assert.equal(model.reconcile(remaining), true);
  assert.equal(model.selectedIndex, 2);
  assert.equal(model.selection, null);
  assert.deepEqual(model.slots[4], { id: 'wheat_seed' });
  assert.equal(model.reconcile(remaining), false);
  const reloaded = new HotbarModel(model.savedItems);
  assert.equal(reloaded.slots[2], null);
  assert.equal(reloaded.reconcile(stocked), false, 'restocking does not resurrect cleared shortcuts');
  reloaded.assign('dough', 2);
  assert.deepEqual(reloaded.slots[2], { id: 'dough' });
});

test('initial inventory snapshot clears obsolete zero-count bindings and handles every item equally', () => {
  const model = new HotbarModel(['hoe', 'water', 'scythe', 'turnip_seed', 'bread', null, null, null]);
  assert.equal(model.reconcile({ slots: [], items: {} }), true);
  assert.deepEqual(model.savedItems, Array(8).fill(null));
});

test('all eight slots support items, including swapping and removing farming equipment', () => {
  const model = new HotbarModel();
  model.assign('wheat_seed', 0);
  assert.deepEqual(model.slots[0], { id: 'wheat_seed' });
  assert.deepEqual(model.slots[4], { id: 'hoe' });
  model.assign('water', 7);
  assert.equal(model.slots[1], null);
  assert.deepEqual(model.slots[7], { id: 'water' });
  model.assign('scythe', 1);
  assert.equal(model.slots[3], null);
  assert.equal(model.slots.filter(slot => slot?.id === 'scythe').length, 1);
  for (const index of [0, 1, 4, 7]) { model.clear(index); assert.equal(model.slots[index], null); }
  assert.equal(model.slots.some(slot => ['hoe', 'water', 'scythe'].includes(slot?.id)), false);
});

test('automatic placement selects existing bindings, fills empty slots and replaces the selected slot when full', () => {
  const model = new HotbarModel();
  model.assign('wheat_seed'); assert.equal(model.selectedIndex, 4);
  model.assign('flour'); model.assign('dough'); model.assign('bread');
  model.select(0); model.assign('wood');
  assert.equal(model.slots[0].id, 'wood');
  model.assign('water'); assert.equal(model.selectedIndex, 1);
});

test('saved eight-slot layouts restore cleared equipment slots and migrate legacy bindings', () => {
  const old = new HotbarModel(['wheat', null, 'bread', 'wood', 'flour']);
  assert.deepEqual(old.savedItems, ['hoe', 'water', 'wheat', 'scythe', null, 'bread', 'wood', 'flour']);
  old.clear(0); old.clear(1); old.clear(3);
  assert.deepEqual(new HotbarModel(old.savedItems).savedItems, old.savedItems);
  assert.equal(new HotbarModel(old.savedItems).selection, null);
});

test('malformed settings recover, bindings deduplicate and empty slots stay empty', () => {
  for (const value of [null, {}, 'bad', [], [1, 2]]) assert.equal(new HotbarModel(value).slots[2].id, 'turnip_seed');
  const model = new HotbarModel(['wheat', 'wheat', {}, null, '../bad', null, null, null]);
  assert.deepEqual(model.savedItems, ['wheat', null, null, null, null, null, null, null]);
  model.select(1); assert.equal(model.selection, null);
  assert.equal(plotActionFor(model.selection, inventory), undefined);
  model.select(NaN); model.select(10); model.select(-1); model.select(1.5);
  assert.equal(model.selectedIndex, 1);
});

test('every plot action is resolved from the held item definition', () => {
  for (const [id, action] of Object.entries({ hoe: 'hoe', water: 'water', scythe: 'harvest', turnip_seed: 'seed', wheat_seed: 'seed' })) {
    assert.equal(plotActionFor({ id }, inventory), action);
  }
  for (const id of ['wood', 'bread', 'unknown_seed']) assert.equal(plotActionFor({ id }, inventory), undefined);
  assert.equal(plotActionFor({ id: 'hoe' }, undefined), undefined);
});

test('machine input checks the selected material and complete quantity across stacks', () => {
  const state = { slots: [{ itemId: 'wheat_seed', quantity: 1 }, { itemId: 'wheat_seed', quantity: 1 }], items: { wheat_seed: { name: '小麦种子' } } };
  assert.match(machineInputError({ id: 'hoe' }, state, { wheat_seed: 2 }), /选中小麦种子/);
  assert.equal(machineInputError({ id: 'wheat_seed' }, state, { wheat_seed: 2 }), undefined);
  assert.match(machineInputError({ id: 'wheat_seed' }, state, { wheat_seed: 3 }), /不足/);
});

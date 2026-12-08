import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from 'typescript';

async function loadTs(file, replacements = []) {
  let source = await readFile(new URL(file, import.meta.url), 'utf8');
  for (const [old, value] of replacements) source = source.replace(old, value);
  const { outputText } = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext } });
  return import(`data:text/javascript;base64,${Buffer.from(outputText).toString('base64')}`);
}
const catalog = await readFile(new URL('../src/assets/map-catalog.json', import.meta.url), 'utf8');
const defaultMap = await readFile(new URL('../src/assets/default-map.json', import.meta.url), 'utf8');
const { validateMap } = await loadTs('../src/map-model.ts', [
  ["import catalog from './assets/map-catalog.json';", `const catalog = ${catalog};`],
  ["import defaultMap from './assets/default-map.json';", `const defaultMap = ${defaultMap};`],
]);
const ruleSource = await readFile(new URL('../src/assets/plot-rules.json', import.meta.url), 'utf8');
const { plotAt, mapWithPlots, plotState, interactionError } = await loadTs('../src/plot-model.ts', [["import rules from './assets/plot-rules.json';", `const rules = ${ruleSource};`]]);
const base = { ...JSON.parse(defaultMap), terrain: [{ x: 8, y: 7, type: 'soil' }], objects: [] };

test('soil imports and exports as terrain without changing old maps', () => {
  assert.deepEqual(validateMap(JSON.parse(defaultMap)), JSON.parse(defaultMap));
  assert.deepEqual(validateMap(base), base);
  assert.deepEqual(validateMap(JSON.parse(JSON.stringify(base))), base);
  for (const cell of [{ x: 0, y: 7, type: 'soil' }, { x: 8.5, y: 7, type: 'soil' }, { x: 8, y: 7, type: 'unknown' }]) {
    assert.throws(() => validateMap({ ...base, terrain: [cell] }));
  }
  assert.throws(() => validateMap({ ...base, terrain: [...base.terrain, ...base.terrain] }));
});

test('saved soil is cultivated before any runtime action and keeps crops and water', () => {
  const plots = new Map();
  assert.equal(plotAt(base, plots, 8, 7).tilled, true);
  assert.equal(plotAt(base, plots, 9, 7).tilled, undefined);
  plots.set('8,7', { x: 8, y: 7, tilled: false, watered: true, seed: 'turnip' });
  assert.deepEqual(plotAt(base, plots, 8, 7), { x: 8, y: 7, tilled: true, watered: true, seed: 'turnip' });
  assert.equal(plots.get('8,7').tilled, false, 'lookup must not mutate runtime state');
});

test('saved and runtime soil share the terrain layer and hoe undo restores the original terrain', () => {
  const map = { ...base, terrain: [...base.terrain, { x: 10, y: 7, type: 'water' }] };
  const plots = new Map([['9,7', { x: 9, y: 7, tilled: true }]]);
  assert.deepEqual(mapWithPlots(map, plots).terrain, [
    { x: 8, y: 7, type: 'soil' }, { x: 10, y: 7, type: 'water' }, { x: 9, y: 7, type: 'soil' },
  ]);
  plots.set('9,7', { x: 9, y: 7, tilled: false });
  assert.deepEqual(mapWithPlots(map, plots).terrain, map.terrain);
  assert.deepEqual(mapWithPlots(map, new Map()).terrain, map.terrain, 'reset keeps saved soil');
  assert.equal(map.terrain[1].type, 'water', 'rendering must not mutate the saved map');
  assert.equal(plotAt({ ...base, terrain: [] }, new Map(), 8, 7).tilled, undefined, 'erasing saved soil removes cultivation');
});

test('every soil autotile and editor palette entry use existing assets', async () => {
  const atlas = JSON.parse(await readFile(new URL('../src/assets/farm-atlas.json', import.meta.url), 'utf8'));
  for (let mask = 0; mask < 16; mask++) assert.ok(atlas.frames[`soil-${mask}`]);
  const html = await readFile(new URL('../editor.html', import.meta.url), 'utf8');
  assert.match(html, /data-terrain="soil"[\s\S]*?data-frame="soil-15"/);
});


test('shared state guards block paths and water even with stale runtime crops', () => {
  for (const type of ['path', 'water']) {
    const map = { ...base, terrain: [{ x: 8, y: 7, type }] };
    const plots = new Map([['8,7', { x: 8, y: 7, tilled: true, seed: 'turnip', maturesAt: 1 }]]);
    assert.equal(plotState(map, plots, 8, 7, 100), 'blocked');
    for (const action of ['hoe', 'seed', 'water', 'harvest']) assert.ok(interactionError(map, plots, 8, 7, action, 100));
    assert.deepEqual(mapWithPlots(map, plots).terrain, map.terrain);
    assert.deepEqual(plotAt(map, plots, 8, 7), { x: 8, y: 7 });
  }
});

test('state derives maturity at the boundary and guards harvesting before water and growth', () => {
  const plots = new Map();
  assert.equal(plotState(base, plots, 8, 7, 100), 'empty');
  assert.equal(plotState(base, plots, 9, 7, 100), 'untilled');
  assert.ok(interactionError(base, plots, 9, 7, 'seed', 100));
  plots.set('8,7', { x: 8, y: 7, seed: 'turnip' });
  assert.match(interactionError(base, plots, 8, 7, 'harvest', 100), /浇水/);
  plots.set('8,7', { x: 8, y: 7, seed: 'turnip', watered: true, maturesAt: 200 });
  assert.equal(plotState(base, plots, 8, 7, 199), 'planted');
  assert.ok(interactionError(base, plots, 8, 7, 'harvest', 199));
  assert.equal(plotState(base, plots, 8, 7, 200), 'mature');
  assert.equal(interactionError(base, plots, 8, 7, 'harvest', 200), undefined);
  assert.ok(interactionError(base, plots, 8, 7, 'hoe', 200));
});

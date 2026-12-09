import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from 'typescript';

const source = await readFile(new URL('../src/object-grid.ts', import.meta.url), 'utf8');
const geometrySource = source.replace("import assemblies from './assets/assemblies.json';", `const assemblies = ${await readFile(new URL('../src/assets/assemblies.json', import.meta.url), 'utf8')};`);
const result = ts.transpileModule(geometrySource, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext } });
const grid = await import(`data:text/javascript;base64,${Buffer.from(result.outputText).toString('base64')}`);
const catalog = JSON.parse(await readFile(new URL('../src/assets/map-catalog.json', import.meta.url)));
const atlas = JSON.parse(await readFile(new URL('../src/assets/farm-atlas.json', import.meta.url)));
const standalone = {};
for (const kind of ['thresher', 'stone-mill', 'prep-board', 'oven']) {
  const png = await readFile(new URL(`../src/assets/${kind}.png`, import.meta.url));
  standalone[kind] = { width: png.readUInt32BE(16), height: png.readUInt32BE(20) };
}
const assemblies = JSON.parse(await readFile(new URL('../src/assets/assemblies.json', import.meta.url)));

test('every palette item uses its real visual size and lands exactly on grid lines', () => {
  for (const kind of Object.keys(catalog)) {
    const geometry = grid.objectGeometry(kind);
    const size = assemblies[kind] ?? standalone[kind] ?? { width: atlas.frames[kind].sourceSize.w, height: atlas.frames[kind].sourceSize.h };
    assert.equal(geometry.width, size.width, kind);
    assert.equal(geometry.height, size.height, kind);
    for (const [x, y] of [[1, 1], [23, 17], [50, 30]]) {
      const anchor = grid.objectAtGrid(kind, x, y);
      assert.deepEqual(grid.objectGridPosition({ type: kind, ...anchor }), { x, y }, kind);
      assert.equal(anchor.x * 32 - geometry.offsetX, x * 32, kind);
      assert.equal(anchor.y * 32 - geometry.offsetY, y * 32, kind);
    }
  }
});

test('assembly baseline compensation and prop/water anchors do not produce half-cell offsets', () => {
  assert.deepEqual(grid.objectAtGrid('cottage', 10, 12), { x: 12, y: 15.75 });
  assert.deepEqual(grid.objectAtGrid('tree-oak', 10, 12), { x: 11, y: 14.75 });
  assert.deepEqual(grid.objectAtGrid('crate', 10, 12), { x: 10.5, y: 13 });
  assert.deepEqual(grid.objectAtGrid('lily', 10, 12), { x: 10.5, y: 12.5 });
});

test('dragging and duplication snap whole footprints and keep them inside the wall', () => {
  for (const kind of Object.keys(catalog)) {
    const g = grid.objectGeometry(kind);
    for (const [x, y] of [[-10.25, 0], [200, 100], [40.6, 20.4]]) {
      const target = grid.clampGridPosition(kind, x, y);
      assert.ok(grid.gridPositionFits(kind, target.x, target.y), kind);
      assert.ok(target.x + g.columns <= 71 && target.y + g.rows <= 47, kind);
      assert.deepEqual(grid.objectGridPosition({ type: kind, ...grid.objectAtGrid(kind, target.x, target.y) }), target);
    }
  }
  assert.deepEqual(grid.clampGridPosition('cottage', 70, 46), { x: 67, y: 43 });
  assert.equal(grid.gridPositionFits('cottage', 68, 43), false);
  assert.equal(grid.gridPositionFits('cottage', 67, 44), false);
  assert.equal(grid.gridPositionFits('cottage', 10.5, 10), false);
});

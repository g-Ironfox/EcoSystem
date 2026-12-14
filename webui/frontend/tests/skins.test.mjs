import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const skins = JSON.parse(await readFile(new URL('../src/assets/skins.json', import.meta.url)));
const atlas = JSON.parse(await readFile(new URL('../src/assets/farm-atlas.json', import.meta.url)));
const residents = JSON.parse(await readFile(new URL('../../residents.json', import.meta.url)));

test('every shared skin has valid walk frames and label anchors in the existing atlas', () => {
  assert.deepEqual(
    Object.keys(skins).filter(id => id.startsWith('resident-')).sort(),
    residents.map(resident => resident.skin_id).sort(),
  );
  assert.equal(skins['resident-mainoha'].fixedFacing, null);
  for (const [id, skin] of Object.entries(skins)) {
    for (const direction of skin.fixedFacing ? [skin.fixedFacing] : ['up', 'down', 'left', 'right']) {
      for (const frame of [0, 1, 2, 3]) {
        const name = `${skin.framePrefix}-${direction}-${frame}`;
        assert.ok(atlas.frames[name], `${id}: ${name}`);
        assert.equal(skin.labelOffsetY, -atlas.frames[name].sourceSize.h - 4, id);
      }
    }
  }
});

test('Sayo plays her front-facing yawn and resets after interruption', async () => {
  const { default: ts } = await import('typescript');
  const src = await readFile(new URL('../src/sayo-idle.ts', import.meta.url), 'utf8');
  const js = ts.transpileModule(src, {compilerOptions: {target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext}}).outputText;
  const { sayoYawn } = await import('data:text/javascript;base64,' + Buffer.from(js).toString('base64'));
  const actor = {}, skin = skins['resident-sayo'];
  assert.equal(skin.fixedFacing, null);
  const times = [0, 1400, 1620, 1740, 1880, 2720, 2880, 3020];
  times.forEach((time, i) => {
    assert.equal(sayoYawn(actor, true, time), i);
    assert.ok(atlas.frames[`${skin.framePrefix}-yawn-${i}`]);
  });
  assert.equal(sayoYawn(actor, true, 3360), undefined);
  assert.equal(sayoYawn(actor, true, 19880), 4);
  assert.equal(sayoYawn(actor, false, 19890), undefined);
  assert.equal(sayoYawn(actor, true, 19900), 0);
});

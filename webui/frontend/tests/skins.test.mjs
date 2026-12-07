import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const skins = JSON.parse(await readFile(new URL('../src/assets/skins.json', import.meta.url)));
const atlas = JSON.parse(await readFile(new URL('../src/assets/farm-atlas.json', import.meta.url)));

test('every shared skin has valid walk frames and label anchors in the existing atlas', () => {
  assert.equal(Object.keys(skins).length, 16);
  for (const [id, skin] of Object.entries(skins)) {
    for (const direction of skin.fixedFacing ? [skin.fixedFacing] : ['up', 'down', 'left', 'right']) {
      for (const frame of [0, 1, 3]) {
        const name = `${skin.framePrefix}-${direction}-${frame}`;
        assert.ok(atlas.frames[name], `${id}: ${name}`);
        assert.equal(skin.labelOffsetY, -atlas.frames[name].sourceSize.h - 4, id);
      }
    }
  }
});

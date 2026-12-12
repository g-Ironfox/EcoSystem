import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from 'typescript';
const source = (await readFile(new URL('../src/storage.ts', import.meta.url), 'utf8')).replace(/^import .*;$/gm, '');
const js = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext } }).outputText.replace('export class', 'class');

function ui() {
  class Element {
    children = []; handlers = {}; attributes = {}; disabled = false; open = false;
    classList = { add() {} };
    addEventListener(name, handler) { this.handlers[name] = handler; }
    append(...children) { this.children.push(...children); }
    replaceChildren(...children) { this.children = children; }
    setAttribute(key, value) { this.attributes[key] = value; }
    click() { if (!this.disabled) this.handlers.click?.({ target: this }); }
    close() { this.open = false; }
    showModal() { this.open = true; }
  }
  const elements = new Map();
  const document = { querySelector(selector) { if (!elements.has(selector)) elements.set(selector, new Element()); return elements.get(selector); }, createElement() { return new Element(); } };
  const StorageUI = new Function('document', 'ITEM_ICONS', js + '\nreturn StorageUI;')(document, { wheat: 'wheat.png' });
  const calls = [];
  const storage = new StorageUI((...args) => calls.push(args));
  const wheat = n => ({ itemId: 'wheat', quantity: n });
  const items = { wheat: { name: '小麦', category: 'crops' } };
  storage.update({ capacity: 24, slots: [wheat(99), null, wheat(17)], items, storage: { capacity: 192, slots: [wheat(99), null, wheat(8)], items } });
  return { storage, elements, calls, wheat, items };
}

test('clicking duplicate item stacks sends the exact source slot and stack size', () => {
  const c = ui();
  c.elements.get('#storage-inventory-grid').children[2].click();
  c.elements.get('#storage-grid').children[2].click();
  assert.deepEqual(c.calls, [
    ['deposit', { item_id: 'wheat', slot_index: 2, quantity: 17 }],
    ['withdraw', { item_id: 'wheat', slot_index: 2, quantity: 8 }],
  ]);
  c.elements.get('#storage-grid').children[1].click();
  assert.equal(c.calls.length, 2, 'empty slots cannot transfer');
});

test('shared chest refresh replaces slot callbacks without changing private inventory', () => {
  const c = ui();
  c.storage.updateStorage({ capacity: 192, slots: [null, c.wheat(6)], items: c.items });
  c.elements.get('#storage-grid').children[1].click();
  assert.deepEqual(c.calls[0], ['withdraw', { item_id: 'wheat', slot_index: 1, quantity: 6 }]);
  c.elements.get('#storage-inventory-grid').children[2].click();
  assert.deepEqual(c.calls[1], ['deposit', { item_id: 'wheat', slot_index: 2, quantity: 17 }]);
});

test('a refresh for another box does not overwrite the currently open box', () => {
  const c = ui();
  c.storage.open('second-chest');
  c.storage.updateStorage({ capacity: 192, slots: [null, c.wheat(6)], items: c.items }, 'second-chest');
  c.storage.update({ capacity: 24, slots: [c.wheat(17)], items: c.items,
    storage: { capacity: 192, slots: [c.wheat(99)], items: c.items } }, 'main');
  c.elements.get('#storage-grid').children[1].click();
  assert.deepEqual(c.calls[0], ['withdraw', { item_id: 'wheat', slot_index: 1, quantity: 6 }]);
});

test('switching boxes clears the previous contents while the new box loads', () => {
  const c = ui();
  c.storage.open('second-chest');
  assert.equal(c.elements.get('#storage-grid').children.length, 0);
  assert.equal(c.elements.get('#storage-status').textContent, '正在读取箱子…');
  assert.equal(c.elements.get('#deposit-all').disabled, true);

  c.storage.update({ capacity: 24, slots: [c.wheat(17)], items: c.items,
    storage: { capacity: 192, slots: [null, c.wheat(6)], items: c.items } }, 'second-chest');
  assert.equal(c.elements.get('#storage-grid').children.length, 2);
  assert.equal(c.elements.get('#storage-grid').children[1].children.length, 2);
});

test('bulk deposit stays explicit and read only controls send no transfers', () => {
  const c = ui();
  c.elements.get('#deposit-all').click();
  assert.deepEqual(c.calls, [['deposit_all']]);
  c.storage.setReadOnly(true);
  c.elements.get('#deposit-all').click();
  c.elements.get('#storage-grid').children[0].click();
  assert.equal(c.calls.length, 1);
});

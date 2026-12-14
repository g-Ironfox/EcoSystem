import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from 'typescript';

const compile = source => ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext } }).outputText;
const motionJs = compile(await readFile(new URL('../src/remote-motion.ts', import.meta.url), 'utf8'));
const { RemoteMotion } = await import('data:text/javascript;base64,' + Buffer.from(motionJs).toString('base64'));
const idleJs = compile(await readFile(new URL('../src/sayo-idle.ts', import.meta.url), 'utf8'));
const { sayoYawn } = await import('data:text/javascript;base64,' + Buffer.from(idleJs).toString('base64'));
const plotRules = await readFile(new URL('../src/assets/plot-rules.json', import.meta.url), 'utf8');
const plotSource = (await readFile(new URL('../src/plot-model.ts', import.meta.url), 'utf8'))
  .replace("import rules from './assets/plot-rules.json';", `const rules = ${plotRules};`);
const plotModel = await import('data:text/javascript;base64,' + Buffer.from(compile(plotSource)).toString('base64'));
const machineSource = (await readFile(new URL('../src/machine-interaction.ts', import.meta.url), 'utf8')).replace("import rules from './assets/thresher-rules.json';", `const rules = ${await readFile(new URL('../src/assets/thresher-rules.json', import.meta.url), 'utf8')};`);
const machineModel = await import('data:text/javascript;base64,' + Buffer.from(compile(machineSource)).toString('base64'));
const handModel = await import('data:text/javascript;base64,' + Buffer.from(compile(await readFile(new URL('../src/hotbar-model.ts', import.meta.url), 'utf8'))).toString('base64'));
const source = await readFile(new URL('../src/main.ts', import.meta.url), 'utf8');
const itemDefinitions = Object.fromEntries(Object.entries({ hoe: 'hoe', water: 'water', scythe: 'harvest', turnip_seed: 'seed', wheat_seed: 'seed' }).map(([id, plotAction]) => [id, { name: id, plotAction }]));
const mainJs = compile(source.replace(/^import .*;$/gm, ''));

function client(mode = 'observer', room = 'world-test') {
  const elements = new Map();
  const element = selector => {
    if (!elements.has(selector)) elements.set(selector, {
      textContent: '', dataset: {}, querySelector: nested => element(selector + ' ' + nested), addEventListener() {}, setAttribute() {},
      classList: { toggle() {}, add() {}, remove() {} },
    });
    return elements.get(selector);
  };
  const document = { querySelector: element, querySelectorAll: () => [], body: element('body') };
  const location = new URL('http://localhost/?user_id=target&mode=' + mode + (room ? '&room_id=' + room : ''));
  class Socket {
    static OPEN = 1;
    static latest;
    readyState = 1; sent = []; handlers = new Map();
    constructor(url) { this.url = url; Socket.latest = this; }
    addEventListener(kind, callback) { this.handlers.set(kind, callback); }
    message(data) { this.handlers.get('message')({ data: JSON.stringify(data) }); }
    send(data) { this.sent.push(JSON.parse(data)); }
    close() { this.readyState = 3; this.handlers.get('close')?.({ code: 1000 }); }
  }
  class Inventory { isOpen = false; update() {} setReadOnly() {} }
  class Storage { isOpen = false; update() {} setReadOnly() {} open() { this.isOpen = true; } }
  class Hotbar {
    model = new handModel.HotbarModel();
    state = { items: itemDefinitions, slots: ['hoe', 'water', 'scythe'].map(itemId => ({ itemId, quantity: 1 })) };
    get selection() { return this.model.selection; }
    setReadOnly() {} setUser() {}
    update(state) { this.state = { ...state, items: { ...itemDefinitions, ...state.items } }; }
    select(index) { this.model.select(index); }
  }
  const phaser = { Scene: class {}, Game: class {}, AUTO: 0,
    Scale: { RESIZE: 0, CENTER_BOTH: 0 }, Math: { Clamp: (n, min, max) => Math.min(max, Math.max(min, n)) } };
  const window = { addEventListener() {}, clearTimeout() {}, setTimeout() {} };
  const app = new Function('Phaser', 'InventoryUI', 'StorageUI', 'skins', 'sayoYawn', 'RemoteMotion', 'DEFAULT_MAP', 'location', 'document', 'window', 'WebSocket', 'history', 'interactionError', 'nearestMachine', 'machineAtPoint', 'Hotbar', 'plotActionFor', 'machineInputError', 'itemQuantity', 'isMachineType', 'machineDefinitions',
    "const satietyFull='full', satietyOkay='okay', satietyLow='low', satietyHungry='hungry';\n" + mainJs + '\nreturn { FarmScene, send, hotbar, storageUI, setMap: map => currentMap = map };')(phaser, Inventory, Storage, { 'farmer-0': { framePrefix: 'farmer', labelOffsetY: -32 } }, sayoYawn, RemoteMotion,
    { terrain: [] }, location, document, window, Socket, {}, plotModel.interactionError, machineModel.nearestMachine, machineModel.machineAtPoint, Hotbar, handModel.plotActionFor, handModel.machineInputError, handModel.itemQuantity, machineModel.isMachineType, machineModel.machineDefinitions);
  const scene = new app.FarmScene();
  const visual = { setTexture() {}, setPosition() {}, setFillStyle() {}, setY() { return this; }, setText() { return this; } };
  scene.player = { x: 256, y: 192, setPosition(x, y) { this.x = x; this.y = y; },
    setDepth() {}, getData: () => 'farmer-0', setData() {}, getByName: () => visual };
  scene.playerBody = visual;
  scene.highlight = visual;
  scene.time = { now: 1000 };
  scene.cursors = Object.fromEntries(['left', 'right', 'up', 'down'].map(k => [k, { isDown: k === 'right' }]));
  scene.keys = Object.fromEntries(['W', 'A', 'S', 'D'].map(k => [k, { isDown: k === 'D' }]));
  const welcome = role => Socket.latest.message({ type: 'welcome', mode: role, playerId: 'target', connectionId: 'test', displayName: 'Target' });
  return { ...app, scene, socket: Socket.latest, welcome, elements };
}

test('observer ignores held movement keys, tool input and direct sends after handshake', () => {
  const c = client();
  c.welcome('observer');
  c.scene.syncLocalPosition({ x: 256, y: 192, skinId: 'farmer-0', facing: 'down', moving: false }, true);
  for (let frame = 0; frame < 60; frame++) c.scene.update(frame * 16, 16);
  c.scene.useHeldItem({ x: 20, y: 20 });
  for (const type of ['move', 'plot', 'inventory', 'reset', 'leave']) c.send({ type });
  assert.equal(c.scene.player.x, 256);
  assert.equal(c.scene.player.y, 192);
  assert.equal(c.socket.sent.length, 0);
  c.scene.syncScene(false);
});

test('control input requires a completed control handshake', () => {
  const c = client('player');
  c.scene.update(0, 16);
  c.send({ type: 'move' });
  assert.equal(c.scene.player.x, 256);
  assert.equal(c.socket.sent.length, 0);
  c.welcome('player');
  c.scene.update(16, 16);
  assert.ok(c.scene.player.x > 256);
  assert.equal(c.socket.sent[0].type, 'move');
});

test('an observation URL fails closed if the server grants a control session', () => {
  const c = client();
  c.welcome('player');
  c.scene.update(0, 16);
  c.send({ type: 'move' });
  assert.equal(c.socket.readyState, 3);
  assert.equal(c.socket.sent.length, 0);
  assert.equal(c.scene.player.x, 256);
});


test('tool input uses terrain guards before sending and accepts saved soil directly', () => {
  const c = client('player');
  c.welcome('player');
  for (const type of ['path', 'water']) {
    c.setMap({ terrain: [{ x: 20, y: 20, type }] });
    c.scene.useHeldItem({ x: 20, y: 20 });
  }
  assert.equal(c.socket.sent.length, 0);
  c.setMap({ terrain: [{ x: 20, y: 20, type: 'soil' }] });
  c.scene.useHeldItem({ x: 20, y: 20 });
  assert.deepEqual(c.socket.sent, [{ type: 'plot', item_id: 'hoe', x: 20, y: 20, action: 'hoe' }]);
});


// Exercise the real panel renderer against the selectors present in the shipped HTML.
const gameHtml = await readFile(new URL('../index.html', import.meta.url), 'utf8');
function machinePanelRoot() {
  const markup = gameHtml.match(/<section[^>]+id="machine-panel"[^>]*>([\s\S]*?)<\/section>/)[1];
  const elements = new Map();
  return {
    hidden: true,
    classList: { toggle() {} },
    querySelector(selector) {
      const attribute = selector.startsWith('[') ? selector.slice(1, -1) : null;
      const present = attribute ? new RegExp(`\\b${attribute}(?:[\\s=>])`).test(markup)
        : selector.startsWith('.') ? new RegExp(`class="[^"]*\\b${selector.slice(1)}\\b`).test(markup)
        : markup.includes(`<${selector} `);
      if (!present) return null;
      if (!elements.has(selector)) elements.set(selector, { textContent: '', value: 0, src: '' });
      return elements.get(selector);
    },
  };
}

for (const type of Object.keys(machineModel.machineDefinitions)) {
  test(`${type} panel allows continued movement and leaving machine range`, () => {
    const c = client('player');
    c.welcome('player');
    const machine = { id: 'machine', type, x: 8, y: 8 };
    c.setMap({ terrain: [], objects: [machine] });
    const root = machinePanelRoot();
    c.scene.machineInteraction = new machineModel.MachineInteraction(c.send, () => {});
    c.scene.machinePanel = new machineModel.MachinePanel(root, Object.fromEntries(Object.keys(machineModel.machineDefinitions).map(type => [type, type + '.png'])));
    for (let frame = 0; frame < 10; frame++) c.scene.update(frame * 16, 16);
    assert.equal(root.hidden, false);
    assert.ok(c.scene.player.x > 256);
    assert.match(root.querySelector('[data-machine-recipe]').textContent, ({ thresher: /麦秆/, 'stone-mill': /面粉/, 'prep-board': /面团/, oven: /面包/ })[type]);
    for (let frame = 10; frame < 70; frame++) c.scene.update(frame * 16, 16);
    assert.equal(root.hidden, true);
    assert.ok(c.scene.player.x > 350);
    assert.ok(c.socket.sent.some(message => message.type === 'move'));
  });

  test(`${type} processing cancels when the player moves away`, () => {
    const c = client('player');
    c.welcome('player');
    const machine = { id: 'machine', type, x: 8, y: 8 };
    c.setMap({ terrain: [], objects: [machine] });
    const interaction = new machineModel.MachineInteraction(c.send, () => {});
    c.scene.machineInteraction = interaction;
    c.scene.machinePanel = new machineModel.MachinePanel(machinePanelRoot(), Object.fromEntries(Object.keys(machineModel.machineDefinitions).map(type => [type, type + '.png'])));
    interaction.start(machine, 'keyboard', performance.now(), 'moving-job');
    c.scene.update(0, 16);
    assert.equal(interaction.job, undefined);
    assert.ok(c.scene.player.x > 256);
    assert.ok(c.socket.sent.some(message => message.type === 'machine' && message.action === 'cancel'));
  });
}


test('selected seed type drives plot messages and exhausted seeds cannot send', () => {
  const c = client('player');
  c.welcome('player');
  c.setMap({ terrain: [{ x: 20, y: 20, type: 'soil' }], objects: [] });
  c.hotbar.update({ slots: [{ itemId: 'wheat_seed', quantity: 2 }], items: {} });
  c.hotbar.select(4);
  c.scene.useHeldItem({ x: 20, y: 20 });
  assert.deepEqual(c.socket.sent, [{ type: 'plot', item_id: 'wheat_seed', action: 'seed', x: 20, y: 20, seed_id: 'wheat_seed' }]);
  c.hotbar.update({ slots: [], items: {} });
  c.scene.useHeldItem({ x: 20, y: 20 });
  assert.equal(c.socket.sent.length, 1);
});

test('materials and empty slots never fall back to hoeing a plot', () => {
  const c = client('player');
  c.welcome('player');
  c.setMap({ terrain: [], objects: [] });
  for (const index of [5, 6]) {
    c.hotbar.select(index);
    c.scene.useHeldItem({ x: 20, y: 20 });
  }
  assert.equal(c.socket.sent.length, 0);
});

test('machine input requires the held material and checks the full recipe count', () => {
  const c = client('player');
  c.welcome('player');
  const machine = { id: 'mill', type: 'stone-mill', x: 8, y: 6 };
  c.setMap({ terrain: [], objects: [machine] });
  const interaction = new machineModel.MachineInteraction(c.send, () => {});
  c.scene.machineInteraction = interaction;
  c.hotbar.update({ slots: [{ itemId: 'wheat_seed', quantity: 2 }], items: { wheat_seed: { name: '小麦种子' } } });
  c.scene.beginMachine(machine, 'keyboard');
  assert.equal(c.socket.sent.length, 0, 'a tool cannot implicitly take items from the backpack');
  c.hotbar.select(4);
  c.hotbar.update({ slots: [{ itemId: 'wheat_seed', quantity: 1 }], items: {} });
  c.scene.beginMachine(machine, 'keyboard');
  assert.equal(c.socket.sent.length, 0, 'the mill needs two seeds');
  c.hotbar.update({ slots: [{ itemId: 'wheat_seed', quantity: 2 }], items: {} });
  c.scene.beginMachine(machine, 'keyboard');
  assert.equal(c.socket.sent.at(-1).action, 'start');
  assert.equal(c.socket.sent.at(-1).machine_id, 'mill');
});


test('the scythe harvests mature crops and refuses empty or growing plots', () => {
  const c = client('player');
  c.welcome('player');
  c.setMap({ terrain: [{ x: 20, y: 20, type: 'soil' }], objects: [] });
  c.hotbar.select(3);
  assert.deepEqual(c.hotbar.selection, { id: 'scythe' });
  c.scene.useHeldItem({ x: 20, y: 20 });
  assert.equal(c.socket.sent.length, 0, 'empty soil cannot be harvested');
  for (const seed of ['turnip', 'wheat']) {
    c.socket.message({ type: 'state', players: {}, serverTime: Date.now(), plots: {
      '20,20': { x: 20, y: 20, tilled: true, watered: true, seed, maturesAt: Date.now() + 60000 },
    } });
    const before = c.socket.sent.length;
    c.scene.useHeldItem({ x: 20, y: 20 });
    assert.equal(c.socket.sent.length, before, 'growing crops cannot be harvested');
    c.socket.message({ type: 'state', players: {}, serverTime: Date.now(), plots: {
      '20,20': { x: 20, y: 20, tilled: true, watered: true, seed, maturesAt: Date.now() - 1000 },
    } });
    c.scene.useHeldItem({ x: 20, y: 20 });
    assert.deepEqual(c.socket.sent.at(-1), { type: 'plot', item_id: 'scythe', x: 20, y: 20, action: 'harvest' });
    assert.equal(c.socket.sent.length, before + 1);
  }
});


test('equipment can move to any slot and cannot act without backpack ownership', () => {
  const c = client('player'); c.welcome('player');
  c.setMap({ terrain: [], objects: [] });
  c.hotbar.model.assign('hoe', 7);
  c.scene.useHeldItem({ x: 20, y: 20 });
  assert.equal(c.socket.sent.at(-1).item_id, 'hoe');
  c.hotbar.update({ slots: [], items: itemDefinitions });
  c.scene.useHeldItem({ x: 21, y: 20 });
  assert.equal(c.socket.sent.length, 1);
  c.hotbar.model.clear(7);
  c.scene.useHeldItem({ x: 21, y: 20 });
  assert.equal(c.socket.sent.length, 1);
});


test('death stops control and revival restores it on the existing connection', () => {
  const c = client('player');
  c.welcome('player');
  const inventory = { slots: [{ itemId: 'hoe', quantity: 1 }], items: itemDefinitions, satiety: 0, lifeState: 'dead', starvationSeconds: 600, starvationLimitSeconds: 600 };
  c.socket.message({ type: 'inventory', inventory });
  const before = c.scene.player.x;
  c.scene.update(0, 16);
  c.send({ type: 'eat', item_id: 'bread' });
  assert.equal(c.scene.player.x, before);
  assert.equal(c.socket.sent.length, 0);
  assert.equal(c.elements.get('#satiety-indicator span').textContent, '已死亡');
  assert.match(c.elements.get('#life-status-text').textContent, /控制台复活/);
  c.socket.message({ type: 'inventory', inventory: { ...inventory, satiety: 100, lifeState: 'alive', starvationSeconds: 0 } });
  c.scene.update(16, 16);
  assert.ok(c.scene.player.x > before);
  assert.equal(c.elements.get('#life-status').hidden, true);
});


test('chest hint follows interaction range and hides while a dialog is open', () => {
  const c = client('player'); c.welcome('player');
  c.scene.keys.D.isDown = false; c.scene.cursors.right.isDown = false;
  c.setMap({ terrain: [], objects: [{ id: 'chest', type: 'crate', x: 10, y: 6 }] });
  c.scene.update(0, 16);
  const hint = c.elements.get('#storage-interact');
  assert.equal(hint.hidden, false, '64 pixels is within reach');
  c.scene.player.x = 255;
  c.scene.update(16, 16);
  assert.equal(hint.hidden, true, '65 pixels is outside reach');
  c.scene.player.x = 256;
  c.scene.update(32, 16);
  assert.equal(hint.hidden, false);
  c.scene.openStorage();
  assert.equal(c.storageUI.isOpen, true);
  assert.equal(hint.hidden, true);
  assert.deepEqual(c.socket.sent.slice(-2), [
    { type: 'move', x: 256, y: 192, facing: 'down', moving: false },
    { type: 'storage', action: 'open', storage_id: 'chest' },
  ]);
  c.storageUI.isOpen = false;
  c.scene.update(48, 16);
  assert.equal(hint.hidden, false);
  c.socket.close(); c.scene.update(64, 16);
  assert.equal(hint.hidden, true);
});

test('chest remains usable beside a machine with food in hand', () => {
  const c = client('player'); c.welcome('player');
  c.setMap({ terrain: [], objects: [
    { id: 'chest', type: 'crate', x: 8, y: 6 },
    { id: 'mill', type: 'stone-mill', x: 8, y: 6 },
  ] });
  c.hotbar.model.assign('bread', 7);
  c.hotbar.update({ slots: [{ itemId: 'bread', quantity: 1 }], items: { bread: { edible: true } } });
  c.scene.openStorage();
  assert.equal(c.storageUI.isOpen, true);
  assert.ok(c.socket.sent.every(message => message.type === 'move' || message.type === 'storage'), 'opening a chest neither eats nor starts processing');
  assert.deepEqual(c.socket.sent.at(-1), { type: 'storage', action: 'open', storage_id: 'chest' });
});

test('clicking a reachable chest works even when a different chest is closer', () => {
  const c = client('player'); c.welcome('player');
  const near = { id: 'near', type: 'crate', x: 8, y: 6 };
  const clicked = { id: 'clicked', type: 'crate', x: 9, y: 6 };
  c.setMap({ terrain: [], objects: [near, clicked] });
  c.scene.openStorage(clicked);
  assert.equal(c.storageUI.isOpen, true);
  assert.deepEqual(c.socket.sent.at(-1), { type: 'storage', action: 'open', storage_id: 'clicked' });
});

test('out of reach and read only sessions cannot open chests or show an action', () => {
  for (const mode of ['player', 'observer']) {
    const c = client(mode); c.welcome(mode);
    c.scene.keys.D.isDown = false; c.scene.cursors.right.isDown = false;
    c.setMap({ terrain: [], objects: [{ id: 'chest', type: 'crate', x: mode === 'player' ? 20 : 8, y: 6 }] });
    c.scene.openStorage(); c.scene.update(0, 16);
    assert.equal(c.storageUI.isOpen, false);
    assert.equal(c.elements.get('#storage-interact').hidden, true);
    assert.equal(c.socket.sent.length, 0);
  }
});


test('room ID is required and used for the WebSocket path', () => {
  assert.equal(client('player', '').socket, undefined);
  assert.equal(client('player', 'world-02').socket.url, 'ws://localhost/ws/world-02?user_id=target');
});

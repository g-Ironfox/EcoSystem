import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from 'typescript';

const compile = source => ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext } }).outputText;
const motionJs = compile(await readFile(new URL('../src/remote-motion.ts', import.meta.url), 'utf8'));
const { RemoteMotion } = await import('data:text/javascript;base64,' + Buffer.from(motionJs).toString('base64'));
const plotRules = await readFile(new URL('../src/assets/plot-rules.json', import.meta.url), 'utf8');
const plotSource = (await readFile(new URL('../src/plot-model.ts', import.meta.url), 'utf8'))
  .replace("import rules from './assets/plot-rules.json';", `const rules = ${plotRules};`);
const plotModel = await import('data:text/javascript;base64,' + Buffer.from(compile(plotSource)).toString('base64'));
const machineSource = (await readFile(new URL('../src/machine-interaction.ts', import.meta.url), 'utf8')).replace("import rules from './assets/thresher-rules.json';", `const rules = ${await readFile(new URL('../src/assets/thresher-rules.json', import.meta.url), 'utf8')};`);
const machineModel = await import('data:text/javascript;base64,' + Buffer.from(compile(machineSource)).toString('base64'));
const source = await readFile(new URL('../src/main.ts', import.meta.url), 'utf8');
const mainJs = compile(source.replace(/^import .*;$/gm, ''));

function client(mode = 'observer') {
  const elements = new Map();
  const element = selector => {
    if (!elements.has(selector)) elements.set(selector, {
      textContent: '', addEventListener() {}, setAttribute() {},
      classList: { toggle() {}, add() {}, remove() {} },
    });
    return elements.get(selector);
  };
  const document = { querySelector: element, querySelectorAll: () => [], body: element('body') };
  const location = new URL('http://localhost/?user_id=target&mode=' + mode);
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
  class SeedSelection { selected = 'turnip_seed'; subscribe() {} }
  const phaser = { Scene: class {}, Game: class {}, AUTO: 0,
    Scale: { RESIZE: 0, CENTER_BOTH: 0 }, Math: { Clamp: (n, min, max) => Math.min(max, Math.max(min, n)) } };
  const window = { addEventListener() {}, clearTimeout() {}, setTimeout() {} };
  const app = new Function('Phaser', 'InventoryUI', 'skins', 'RemoteMotion', 'DEFAULT_MAP', 'location', 'document', 'window', 'WebSocket', 'history', 'interactionError', 'nearestThresher', 'thresherAtPoint', 'SeedSelection', 'turnipSeedIcon', 'wheatSeedIcon',
    mainJs + '\nreturn { FarmScene, send, setMap: map => currentMap = map };')(phaser, Inventory, { 'farmer-0': { framePrefix: 'farmer', labelOffsetY: -32 } }, RemoteMotion,
    { terrain: [] }, location, document, window, Socket, {}, plotModel.interactionError, machineModel.nearestThresher, machineModel.thresherAtPoint, SeedSelection, '', '');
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
  c.scene.useTool({ x: 20, y: 20 });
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
    c.scene.useTool({ x: 20, y: 20 });
  }
  assert.equal(c.socket.sent.length, 0);
  c.setMap({ terrain: [{ x: 20, y: 20, type: 'soil' }] });
  c.scene.useTool({ x: 20, y: 20 });
  assert.deepEqual(c.socket.sent, [{ type: 'plot', x: 20, y: 20, action: 'hoe' }]);
});

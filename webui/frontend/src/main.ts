import Phaser from 'phaser';
import './style.css';
import farmAtlasUrl from './assets/farm-atlas.png';
import farmAtlasDataUrl from './assets/farm-atlas.json?url';
import { MapRenderer } from './map-renderer';
import { DEFAULT_MAP, type MapDocument, type MapObject } from './map-model';
import woodWallUrl from './assets/wood-wall.png';
import { machineTextures } from './machine-assets';
import { MachineInteraction, MachinePanel, nearestMachine, machineAtPoint, isMachineType, machineDefinitions, type MachineEvent, type MachineSnapshot, type HoldSource } from './machine-interaction';
import { InventoryUI } from './inventory';
import { StorageUI } from './storage';
import satietyFull from './assets/satiety-full.svg';
import satietyOkay from './assets/satiety-okay.svg';
import satietyLow from './assets/satiety-low.svg';
import satietyHungry from './assets/satiety-hungry.svg';
import { Hotbar } from './hotbar';
import { plotActionFor, machineInputError, itemQuantity } from './hotbar-model';
import skins from './assets/skins.json';
import { sayoYawn } from './sayo-idle';
import { RemoteMotion } from './remote-motion';
import { interactionError, mapWithPlots, plotAt, plotState, type Plot } from './plot-model';

type PlayerData = { id: string; name: string; x: number; y: number; skinId: string; facing?: string; moving?: boolean; dead?: boolean };

const TILE = 32;
const COLS = 72;
const ROWS = 48;
const BORDER_TILES = 1;
const MOVEMENT_MARGIN = BORDER_TILES * TILE + TILE / 2;
// Keep the original visible area: a larger world must not shrink its characters.
const VIEW_COLS = 18;
const VIEW_ROWS = 12;
type SkinId = keyof typeof skins;
function skinFor(id: string) { return skins[id as SkinId] ?? skins['farmer-0']; }
function skinFrame(id: string, facing = 'down', frame = 0) {
  const skin = skinFor(id);
  return `${skin.framePrefix}-${skin.fixedFacing ?? facing}-${frame}`;
}
const players = new Map<string, PlayerData>();
const plots = new Map<string, Plot>();
const machineTasks = new Map<string, MachineSnapshot>();
let socket: WebSocket | undefined;
let playerId = '';
let connectionId = '';
let welcomePlayer: PlayerData | undefined;
const roomId = new URLSearchParams(location.search).get('room_id') ?? '';
const validRoom = /^[A-Za-z0-9_.-]{1,64}$/.test(roomId) && roomId !== '.' && roomId !== '..';
let userId = new URLSearchParams(location.search).get('user_id')?.trim() ?? '';
const requestedObserverMode = new URLSearchParams(location.search).get('mode') === 'observer';
let observerMode = requestedObserverMode;
let sessionReady = false;
let characterDead = false;
document.body.classList.toggle('observer-mode', observerMode);
let reconnectAllowed = true;
let userName = '你';
let sceneRef: FarmScene | undefined;
let currentMap: MapDocument = DEFAULT_MAP;
let toastTimer = 0;
let serverOffset = 0;
const hotbar = new Hotbar(() => sceneRef?.cancelMachine(), () => inventoryUI.toggle());
hotbar.setReadOnly(observerMode);
const inventoryUI = new InventoryUI(
  () => {
    if (observerMode) return;
    if (socket?.readyState === WebSocket.OPEN) send({ type: 'inventory', action: 'sort' });
    else notify('连接农场后才能整理背包');
  },
  hotbar,
  () => sceneRef?.cancelMachine(),
  observerMode,
  eatFood,
);
const storageUI = new StorageUI((action, stack) => {
  if (!canControl()) { notify('连接农场后才能操作箱子'); return; }
  sceneRef?.cancelMachine();
  send({ type: 'storage', action, storage_id: storageUI.storageId, ...stack });
});

inventoryUI.setReadOnly(observerMode);
storageUI.setReadOnly(observerMode);
document.querySelector('#storage-interact')?.addEventListener('click', () => sceneRef?.openStorage());
document.querySelector('#satiety-indicator')?.addEventListener('click', () => inventoryUI.openFood());

const connectionLabel = document.querySelector<HTMLElement>('#connection-label')!;
const playerCount = document.querySelector<HTMLElement>('#player-count')!;
const toast = document.querySelector<HTMLElement>('#toast')!;

function notify(text: string) {
  toast.textContent = text;
  toast.classList.add('visible');
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => toast.classList.remove('visible'), 1800);
}

function updateSatiety(value: number, life?: { lifeState?: string; starvationSeconds?: number; starvationLimitSeconds?: number }) {
  const indicator = document.querySelector<HTMLElement>('#satiety-indicator');
  if (!indicator || !Number.isFinite(value)) return;
  const dead = life?.lifeState === 'dead';
  const starving = !dead && value === 0;
  const label = dead ? '已死亡' : starving ? '极度饥饿' : value >= 70 ? '吃得饱饱' : value >= 40 ? '还不错' : value >= 15 ? '有点饿' : '饿了';
  const image = indicator.querySelector('img');
  if (image) image.src = value >= 70 ? satietyFull : value >= 40 ? satietyOkay : value >= 15 ? satietyLow : satietyHungry;
  const text = indicator.querySelector('span');
  if (text) text.textContent = label;
  indicator.dataset.level = dead ? 'dead' : starving ? 'starving' : value >= 70 ? 'full' : value >= 40 ? 'okay' : value >= 15 ? 'low' : 'hungry';
  indicator.title = `${label} · 点击查看食物`;
  indicator.setAttribute('aria-label', indicator.title);
  const status = document.querySelector<HTMLElement>('#life-status');
  const statusText = document.querySelector<HTMLElement>('#life-status-text');
  if (status) {
    status.hidden = !dead && !starving;
    status.dataset.state = dead ? 'dead' : 'starving';
  }
  if (statusText) {
    const remaining = Math.max(0, Math.ceil((life?.starvationLimitSeconds ?? 600) - (life?.starvationSeconds ?? 0)));
    statusText.textContent = dead ? '角色已因饥饿死亡，等待控制台复活。' : `极度饥饿：再过 ${Math.floor(remaining / 60)} 分 ${remaining % 60} 秒将死亡，请尽快进食。`;
  }
}

function eatFood(itemId: string) {
  if (!canControl()) { notify('连接农场后才能进食'); return; }
  if (itemQuantity(hotbar.state, itemId) < 1) { notify('背包里没有这种食物了'); return; }
  sceneRef?.cancelMachine();
  send({ type: 'eat', item_id: itemId });
}

function canControl() {
  return sessionReady && !observerMode && !characterDead && reconnectAllowed && socket?.readyState === WebSocket.OPEN;
}

function uiOpen() { return inventoryUI.isOpen || storageUI.isOpen; }

function nearestStorage(map: MapDocument, x: number, y: number) {
  return (map.objects ?? []).filter(obj => obj.type === 'crate')
    .map(crate => ({ crate, distance: Math.hypot(x - crate.x * TILE, y - crate.y * TILE) }))
    .filter(entry => entry.distance <= 64).sort((a, b) => a.distance - b.distance)[0]?.crate;
}

function storageAtPoint(map: MapDocument, x: number, y: number) {
  return (map.objects ?? []).find(obj => obj.type === 'crate'
    && x >= obj.x * TILE - 16 && x < obj.x * TILE + 16
    && y >= obj.y * TILE - 32 && y < obj.y * TILE);
}

function send(data: object) {
  if (canControl()) socket!.send(JSON.stringify(data));
}

function connect() {
  if (!reconnectAllowed || !validRoom) return;
  if (!userId) {
    userId = `guest-${crypto.randomUUID().slice(0, 8)}`;
    const url = new URL(location.href);
    url.searchParams.set('user_id', userId);
    history.replaceState(null, '', url);
  }
  if (!/^[A-Za-z0-9_.-]{1,64}$/.test(userId)) {
    connectionLabel.textContent = '用户 ID 格式不正确';
    notify('user_id 需为 1–64 位字母、数字、点、下划线或短横线');
    reconnectAllowed = false;
    return;
  }
  hotbar.setUser(`${roomId}:${userId}`);
  sessionReady = false;
  machineTasks.clear();
  updateModeToggle();
  const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
  const params = new URLSearchParams({ user_id: userId });
  if (requestedObserverMode) params.set('mode', 'observer');
  const connection = new WebSocket(`${protocol}//${location.host}/ws/${encodeURIComponent(roomId)}?${params}`);
  socket = connection;
  let heartbeatTimer: number | undefined;
  connection.addEventListener('open', () => {
    heartbeatTimer = window.setInterval(() => {
      if (connection.readyState === WebSocket.OPEN) connection.send(JSON.stringify({ type: 'heartbeat' }));
    }, 1000);
  });
  connection.addEventListener('message', (event) => {
    const data = JSON.parse(event.data);
    if (data.worldTime) {
      const { day, hour, minute } = data.worldTime;
      const pad = (value: number) => String(value).padStart(2, '0');
      document.querySelector<HTMLElement>('#world-time')!.textContent = `第 ${day} 天 · ${pad(hour)}:${pad(minute)}`;
    }
    if (data.type === 'heartbeat') return;
    if ((data.type === 'settings' || data.type === 'welcome') && data.settings) {
      for (const [type, definition] of Object.entries(machineDefinitions)) {
        const seconds = data.settings[`${type.replaceAll('-', '_')}_seconds`];
        if (Number.isInteger(seconds) && seconds > 0) definition.durationMs = seconds * 1000;
      }
    }
    if (data.inventory) {
      hotbar.update(data.inventory);
      inventoryUI.update(data.inventory);
      storageUI.update(data.inventory, data.storageId);
      const wasDead = characterDead;
      characterDead = data.inventory.lifeState === 'dead';
      inventoryUI.setReadOnly(observerMode || characterDead);
      hotbar.setReadOnly(observerMode || characterDead);
      storageUI.setReadOnly(observerMode || characterDead);
      document.body.classList.toggle('dead-mode', characterDead);
      if (characterDead && !wasDead) sceneRef?.cancelMachine();
      updateSatiety(data.inventory.satiety, data.inventory);
      if (data.message) notify(data.message);
    }
    if (data.type === 'machine') {
      const prior = machineTasks.get(data.machineId) as MachineEvent | undefined;
      if (data.state === 'working') {
        machineTasks.set(data.machineId, { ...data, receivedAt: performance.now() });
      } else if (prior?.jobId === data.jobId) {
        machineTasks.delete(data.machineId);
      }
      sceneRef?.receiveMachine(data);
      return;
    }
    if (data.type === 'storage' && data.storage) { storageUI.updateStorage(data.storage, data.storageId); return; }
    if (data.type === 'action_result') { notify(data.message); return; }
    if (data.type === 'error') {
      sceneRef?.cancelMachine();
      reconnectAllowed = false;
      const messages: Record<string, string> = {
        'Room not found': '房间不存在，请切换房间',
        'Room disabled': '房间已停用，请切换房间',
        'Invalid room_id': '房间 ID 格式不正确',
        'User disabled': '此用户已停用，请联系管理员',
        'User deleted': '此用户已删除',
        'User already connected': '此角色已在其他页面或程序中连接',
        'Invalid user_id': '用户 ID 格式不正确',
      };
      connectionLabel.textContent = messages[data.message] ?? '无法进入农场，请稍后刷新';
      document.querySelector('.connection')?.classList.remove('online');
      notify(connectionLabel.textContent);
      return;
    }
    if (data.type === 'map' || data.type === 'welcome') {
      if (data.map) { currentMap = data.map; sceneRef?.setMap(currentMap); }
    }
    if (data.type === 'welcome') {
      // Fail closed if an old server accepts an observation URL as a control connection.
      if (requestedObserverMode && data.mode !== 'observer') {
        reconnectAllowed = false;
        connectionLabel.textContent = '服务端未确认观察模式，请刷新后重试';
        socket?.close();
        return;
      }
      observerMode = data.mode === 'observer';
      sessionReady = true;
      document.body.classList.toggle('observer-mode', observerMode);
      inventoryUI.setReadOnly(observerMode || characterDead);
      hotbar.setReadOnly(observerMode || characterDead);
      storageUI.setReadOnly(observerMode || characterDead);
      updateModeToggle();
      playerId = data.playerId;
      connectionId = data.connectionId;
      welcomePlayer = data.player ?? undefined;
      if (welcomePlayer) sceneRef?.syncLocalPosition(welcomePlayer, true);
      userName = data.displayName;
      connectionLabel.textContent = observerMode ? `${userName} · 观察中` : `${userName} · 已连接`;
      connectionLabel.title = `房间：${roomId} · 用户：${userId}`;
      document.querySelector('.connection')?.classList.add('online');
      const home = new URL('/', location.href);
      home.searchParams.set('room_id', roomId);
      home.searchParams.set('user_id', userId);
      if (observerMode) home.searchParams.set('mode', 'observer');
      document.querySelector<HTMLAnchorElement>('.brand')!.href = home.pathname + home.search;
    }
    if (data.type === 'state') {
      serverOffset = data.serverTime - Date.now();
      players.clear();
      Object.entries(data.players as Record<string, PlayerData>).forEach(([id, player]) => players.set(id, player));
      if (observerMode && welcomePlayer) {
        welcomePlayer = players.get(playerId) ?? { ...welcomePlayer, moving: false };
        sceneRef?.syncLocalPosition(welcomePlayer);
      }
      plots.clear();
      Object.values(data.plots as Record<string, Plot>).forEach((plot) => plots.set(`${plot.x},${plot.y}`, plot));
      machineTasks.clear();
      Object.entries((data.machineTasks ?? {}) as Record<string, MachineEvent>).forEach(([machineId, task]) =>
        machineTasks.set(machineId, { ...task, receivedAt: performance.now() }));
      updatePlayers();
      sceneRef?.syncScene();
    }
    if (data.type === 'player') {
      players.set(data.player.id, data.player);
      if (data.player.id === playerId) {
        welcomePlayer = data.player;
        if (observerMode || data.sourceConnectionId !== connectionId) sceneRef?.syncLocalPosition(data.player);
      }
      sceneRef?.syncScene(false);
    }
    if (data.type === 'plot') {
      const plot = data.plot as Plot;
      if (data.actorId === playerId && data.message) notify(data.message);
      plots.set(`${plot.x},${plot.y}`, plot);
      sceneRef?.setMap(currentMap);
    }
  });
  connection.addEventListener('close', (event) => {
    window.clearInterval(heartbeatTimer);
    sceneRef?.cancelMachine();
    sessionReady = false;
    document.querySelector('.connection')?.classList.remove('online');
    if (event.code === 1008) reconnectAllowed = false;
    if (!reconnectAllowed) return;
    connectionLabel.textContent = '连接中断，正在重连';
    window.setTimeout(connect, 1600);
  });
  connection.addEventListener('error', () => connection.close());
}

function updatePlayers() {
  playerCount.textContent = `${players.size} 位角色`;
}

class FarmScene extends Phaser.Scene {
  private cursors!: Phaser.Types.Input.Keyboard.CursorKeys;
  private keys!: Record<string, Phaser.Input.Keyboard.Key>;
  private actors = new Map<string, Phaser.GameObjects.Container>();
  private remoteMotions = new Map<string, RemoteMotion>();
  private observedMotion = new RemoteMotion();
  private player!: Phaser.GameObjects.Container;
  private playerBody!: Phaser.GameObjects.Image;
  private highlight!: Phaser.GameObjects.Rectangle;
  private lastSent = 0;
  private facing = 'down';
  private moving = false;
  private externallyMoving = false;
  private tick = 0;
  private mapRenderer!: MapRenderer;
  private machineInteraction?: MachineInteraction;
  private machinePanel?: MachinePanel;
  private machineLabels = new Map<string, Phaser.GameObjects.Text>();
  private storageHighlight?: Phaser.GameObjects.Rectangle;
  private storagePrompt = document.querySelector<HTMLButtonElement>('#storage-interact')!;

  constructor() { super('farm'); }

  preload() {
    this.load.atlas('farm', farmAtlasUrl, farmAtlasDataUrl);
    for (const [type, url] of Object.entries(machineTextures)) this.load.image(type, url);
    this.load.spritesheet('wood-wall', woodWallUrl, { frameWidth: 32, frameHeight: 48 });
  }

  create() {
    sceneRef = this;
    this.cameras.main.setBackgroundColor('#78a957');
    this.mapRenderer = new MapRenderer(this, currentMap);
    this.setMap(currentMap);
    this.cursors = this.input.keyboard!.createCursorKeys();
    this.machineInteraction = new MachineInteraction(send, notify);
    this.machinePanel = new MachinePanel(document.querySelector<HTMLElement>('#machine-panel')!, machineTextures);
    this.keys = this.input.keyboard!.addKeys('W,A,S,D,SPACE') as Record<string, Phaser.Input.Keyboard.Key>;
    this.input.keyboard!.removeCapture(Phaser.Input.Keyboard.KeyCodes.SPACE);
    this.input.keyboard!.on('keydown-E', (event: KeyboardEvent) => {
      if (!canControl() || event.repeat || uiOpen()) return;
      const target = event.target;
      if (target instanceof HTMLElement && target.closest('button, a, input, textarea, select, [contenteditable]') && !target.closest('.hotbar-slot, #storage-interact')) return;
      if (nearestStorage(currentMap, this.player.x, this.player.y)) {
        event.preventDefault();
        this.openStorage();
      }
    });
    this.input.keyboard!.on('keydown-SPACE', (event: KeyboardEvent) => {
      if (observerMode || event.repeat) return;
      const target = event.target;
      if (target instanceof HTMLElement && target.closest('button, a, input, textarea, select, [contenteditable]') && !target.closest('.hotbar-slot')) return;
      if (!uiOpen()) {
        event.preventDefault();
        const machine = nearestMachine(currentMap, this.player.x, this.player.y);
        const hand = hotbar.selection;
        if (hand && hotbar.state?.items[hand.id]?.edible) { eatFood(hand.id); return; }
        const crate = nearestStorage(currentMap, this.player.x, this.player.y);
        if (crate && !machine) { this.openStorage(crate); return; }
        const matchesMachine = machine && hand && hand.id in machineDefinitions[machine.type as keyof typeof machineDefinitions].input;
        if (machine && (matchesMachine || !plotActionFor(hand, hotbar.state))) this.beginMachine(machine, 'keyboard');
        else this.useHeldItem();
      }
    });
    this.input.on('pointerdown', (pointer: Phaser.Input.Pointer) => {
      if (observerMode) return;
      if (uiOpen() || pointer.button !== 0) return;
      const crate = storageAtPoint(currentMap, pointer.worldX, pointer.worldY);
      if (crate) {
        this.openStorage(crate);
        return;
      }
      const machine = machineAtPoint(currentMap, pointer.worldX, pointer.worldY);
      if (machine) { this.beginMachine(machine, 'pointer'); return; }
      const tile = this.tileAt(pointer.worldX, pointer.worldY);
      this.faceTile(tile.x, tile.y);
      this.useHeldItem(tile);
    });
    this.input.keyboard!.on('keyup-SPACE', () => this.machineInteraction?.cancel('keyboard'));
    this.input.on('pointerup', () => this.machineInteraction?.cancel('pointer'));
    this.input.on('pointerupoutside', () => this.machineInteraction?.cancel('pointer'));
    const cancel = () => this.cancelMachine();
    const cancelPointer = () => this.machineInteraction?.cancel('pointer');
    const onVisibility = () => { if (document.hidden) cancel(); };
    window.addEventListener('blur', cancel);
    window.addEventListener('pointerup', cancelPointer);
    window.addEventListener('pointercancel', cancelPointer);
    document.addEventListener('visibilitychange', onVisibility);
    this.events.once('shutdown', () => {
      cancel();
      window.removeEventListener('blur', cancel);
      window.removeEventListener('pointerup', cancelPointer);
      window.removeEventListener('pointercancel', cancelPointer);
      document.removeEventListener('visibilitychange', onVisibility);
    });
    this.highlight = this.add.rectangle(0, 0, TILE - 4, TILE - 4, 0xfff5b5, 0.17)
      .setStrokeStyle(2, 0xfff1a3, 0.95).setDepth(7);
    this.storageHighlight = this.add.rectangle(0, 0, 36, 34, 0xffefae, 0.12)
      .setStrokeStyle(2, 0xffefae, 0.95).setDepth(10001).setVisible(false);
    this.player = this.makeActor('you', 8 * TILE, 6 * TILE, 'farmer-0', true);
    this.playerBody = this.player.getByName('body') as Phaser.GameObjects.Image;
    if (welcomePlayer) this.syncLocalPosition(welcomePlayer, true);
    this.highlight.setVisible(!observerMode);
    this.cameras.main.setBounds(-6 * TILE, -6 * TILE, (COLS + 12) * TILE, (ROWS + 12) * TILE);
    this.cameras.main.startFollow(this.player, true, 0.12, 0.12);
    this.fitCamera();
    this.scale.on('resize', () => this.fitCamera());
    this.syncScene();
    this.time.addEvent({ delay: 1000, loop: true, callback: () => {
      for (const plot of plots.values()) if (plot.seed) this.drawPlot(plot);
    } });
  }

  syncLocalPosition(data: PlayerData, immediate = false) {
    if (!this.player) return;
    if (observerMode) {
      this.observedMotion.push(data, performance.now(), immediate);
      if (!immediate) return;
    }
    this.player.setPosition(data.x, data.y);
    this.facing = data.facing ?? 'down';
    this.externallyMoving = Boolean(data.moving);
    this.player.setData('skinId', data.skinId);
  }

  private fitCamera() {
    const widthZoom = this.scale.width / (VIEW_COLS * TILE);
    const heightZoom = this.scale.height / (VIEW_ROWS * TILE);
    // Integer zoom keeps each 32px source pixel crisp at every viewport size.
    this.cameras.main.setZoom(Phaser.Math.Clamp(Math.round(Math.min(widthZoom, heightZoom)), 1, 3));
  }

  private sprite(frame: string, x: number, y: number, depth: number, originX = 0.5, originY = 0.5) {
    return this.add.image(x, y, 'farm', frame).setOrigin(originX, originY).setDepth(depth);
  }

  setMap(map: MapDocument) {
    this.mapRenderer?.sync(mapWithPlots(map, plots));
    const machine = this.machineInteraction?.job?.machine;
    if (machine && !map.objects.some(obj => obj.id === machine.id && obj.type === machine.type && obj.x === machine.x && obj.y === machine.y)) this.cancelMachine();
    const machines = map.objects.filter(obj => isMachineType(obj.type) || obj.type === 'crate');
    for (const [id, label] of this.machineLabels) {
      if (!machines.some(obj => obj.id === id)) { label.destroy(); this.machineLabels.delete(id); }
    }
    for (const obj of machines) {
      let label = this.machineLabels.get(obj.id);
      if (!label) {
        label = this.add.text(0, 0, obj.type === 'crate' ? '公共箱子' : machineDefinitions[obj.type as keyof typeof machineDefinitions].name, { fontFamily: 'Arial, sans-serif', fontSize: '9px', color: '#fff0bf', stroke: '#514536', strokeThickness: 3 }).setOrigin(.5).setDepth(10000);
        this.machineLabels.set(obj.id, label);
      }
      label.setText(obj.type === 'crate' ? '公共箱子' : machineDefinitions[obj.type as keyof typeof machineDefinitions].name);
      label.setPosition(obj.x * TILE, obj.y * TILE - 39);
    }
    for (const plot of plots.values()) this.drawPlot(plot);
    document.querySelector('.panel-heading h1')!.textContent = map.name;
  }

  private makeActor(id: string, x: number, y: number, skinId: string, local = false) {
    const actor = this.add.container(x, y).setDepth(y + 20);
    const skin = skinFor(skinId);
    const shadow = this.sprite('shadow', 0, 3, 0, .5, 1).setName('shadow');
    const body = this.sprite(skinFrame(skinId), 0, 0, 2, .5, 1).setName('body');
    const name = this.add.text(0, skin.labelOffsetY, local ? '你' : id, {
      fontFamily: 'Arial, sans-serif', fontSize: '8px', color: '#fff2d1',
      stroke: '#4d5940', strokeThickness: 2, fontStyle: 'bold',
    }).setName('label').setOrigin(0.5);
    actor.add([shadow, body, name]);
    actor.setData('skinId', skinId);
    return actor;
  }

  private tileAt(x: number, y: number) {
    return { x: Phaser.Math.Clamp(Math.floor(x / TILE), 0, COLS - 1), y: Phaser.Math.Clamp(Math.floor(y / TILE), 0, ROWS - 1) };
  }

  private targetTile() {
    const directions: Record<string, [number, number]> = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0] };
    const [dx, dy] = directions[this.facing];
    const tile = this.tileAt(this.player.x, this.player.y);
    return { x: Phaser.Math.Clamp(tile.x + dx, 0, COLS - 1), y: Phaser.Math.Clamp(tile.y + dy, 0, ROWS - 1) };
  }

  private faceTile(x: number, y: number) {
    const dx = x * TILE + TILE / 2 - this.player.x;
    const dy = y * TILE + TILE / 2 - this.player.y;
    this.facing = Math.abs(dx) > Math.abs(dy) ? (dx < 0 ? 'left' : 'right') : (dy < 0 ? 'up' : 'down');
  }

  receiveMachine(event: MachineEvent) {
    this.machineInteraction?.receive(event, performance.now());
  }

  cancelMachine() {
    this.machineInteraction?.cancel();
  }

  private beginMachine(machine: MapObject, source: HoldSource) {
    if (!canControl() || uiOpen()) return;
    const nearest = nearestMachine({ ...currentMap, objects: [machine] }, this.player.x, this.player.y);
    if (!nearest) { notify(`请靠近${machineDefinitions[machine.type as keyof typeof machineDefinitions].name}，再按住空格或长按机器`); return; }
    const error = machineInputError(hotbar.selection, hotbar.state, machineDefinitions[machine.type as keyof typeof machineDefinitions].input);
    if (error) { notify(error); return; }
    if (this.moving) { notify('停下脚步后再操作设备'); return; }
    // Flush the last local position before the server checks reach and stationary state.
    send({ type: 'move', x: Math.round(this.player.x), y: Math.round(this.player.y), facing: this.facing, moving: false });
    this.machineInteraction?.start(machine, source, performance.now());
  }

  openStorage(crate = nearestStorage(currentMap, this.player.x, this.player.y)) {
    if (!canControl() || uiOpen() || !crate) return;
    if (Math.hypot(this.player.x - crate.x * TILE, this.player.y - crate.y * TILE) > 64) {
      notify('请靠近箱子再打开 · 靠近后按 E 或点击箱子');
      return;
    }
    this.cancelMachine();
    // Save the current position before the server checks the next transfer's reach.
    send({ type: 'move', x: Math.round(this.player.x), y: Math.round(this.player.y), facing: this.facing, moving: false });
    this.moving = false;
    storageUI.open(crate.id);
    send({ type: 'storage', action: 'open', storage_id: crate.id });
    this.updateStorage(false);
  }

  private updateStorage(control: boolean) {
    const crate = control && !uiOpen() ? nearestStorage(currentMap, this.player.x, this.player.y) : undefined;
    this.storagePrompt.hidden = !crate;
    this.storageHighlight?.setVisible(Boolean(crate));
    if (crate) this.storageHighlight?.setPosition(crate.x * TILE, crate.y * TILE - 16);
  }

  private updateMachine(control: boolean) {
    const interaction = this.machineInteraction;
    if (!interaction) return;
    if (!control || this.moving || uiOpen() || document.hidden) interaction.cancel();
    interaction.tick(performance.now());
    const nearest = nearestMachine(currentMap, this.player.x, this.player.y);
    this.machinePanel?.render(nearest, interaction, nearest ? machineTasks.get(nearest.id) : undefined,
      performance.now(), control && !uiOpen(),
      nearest ? machineInputError(hotbar.selection, hotbar.state, machineDefinitions[nearest.type as keyof typeof machineDefinitions].input) : undefined);
  }

  private useHeldItem(target = this.targetTile()) {
    if (observerMode || uiOpen()) return;
    if (socket?.readyState !== WebSocket.OPEN) { notify('正在连接农场，请稍等'); return; }
    const food = hotbar.selection;
    if (food && hotbar.state?.items[food.id]?.edible) { eatFood(food.id); return; }
    const tile = target;
    if (tile.x < BORDER_TILES || tile.x >= COLS - BORDER_TILES
      || tile.y < BORDER_TILES || tile.y >= ROWS - BORDER_TILES) {
      notify('木墙边界不能开垦，请在墙内耕种');
      return;
    }
    if (machineAtPoint(currentMap, tile.x * TILE + TILE / 2, tile.y * TILE + TILE / 2)) { notify('机器占用了这块土地，请靠近后按住空格或长按机器操作'); return; }
    const hand = hotbar.selection;
    const action = plotActionFor(hand, hotbar.state);
    if (!action) { notify(hand ? '这个物品暂时不能用于地块，请对准对应的机器' : '当前空手，请先选择要使用的物品'); return; }
    if (!hand || itemQuantity(hotbar.state, hand.id) < 1) { notify('背包中没有这个物品，请重新选择'); return; }
    const error = interactionError(currentMap, plots, tile.x, tile.y, action, Date.now() + serverOffset);
    if (error) { notify(error); return; }
    send({ type: 'plot', x: tile.x, y: tile.y, action, item_id: hand.id,
      ...(action === 'seed' ? { seed_id: hand.id } : {}) });
  }

  drawPlot(plot: Plot) {
    const key = plot.x + ',' + plot.y;
    this.children.getByName('plot-' + key)?.destroy();
    plot = plotAt(currentMap, plots, plot.x, plot.y);
    if (!plot.tilled || (!plot.watered && !plot.seed)) return;
    const tile = this.add.container(plot.x * TILE, plot.y * TILE).setDepth(-1).setName('plot-' + key);
    const adjacent = (x: number, y: number) => plotAt(currentMap, plots, x, y).tilled ?? false;
    const mask = Number(adjacent(plot.x, plot.y - 1)) + Number(adjacent(plot.x + 1, plot.y)) * 2
      + Number(adjacent(plot.x, plot.y + 1)) * 4 + Number(adjacent(plot.x - 1, plot.y)) * 8;
    tile.add(this.add.image(0, 0, 'farm', (plot.watered ? 'wet-' : 'soil-') + mask).setOrigin(0));
    if (plot.seed) {
      const mature = plotState(currentMap, plots, plot.x, plot.y, Date.now() + serverOffset) === 'mature';
      tile.add(this.add.image(0, 0, 'farm', plot.seed === 'wheat'
        ? (mature ? 'wheat-crop-2' : plot.watered ? 'wheat-crop-1' : 'wheat-crop-0')
        : (mature ? 'crop-2' : plot.watered ? 'crop-1' : 'crop-0')).setOrigin(0));
    }
  }

  syncScene(redrawPlots = true) {
    if (redrawPlots) {
      this.mapRenderer.sync(mapWithPlots(currentMap, plots));
      for (const child of this.children.getChildren().slice()) if (child.name.startsWith('plot-')) child.destroy();
      for (const plot of plots.values()) this.drawPlot(plot);
    }
    for (const [id, data] of players) {
      if (id === playerId) {
        userName = data.name;
        this.player.setData('skinId', data.skinId);
        (this.player.getByName('label') as Phaser.GameObjects.Text).setY(skinFor(data.skinId).labelOffsetY);
        (this.player.getByName('label') as Phaser.GameObjects.Text).setText(`${userName}（${data.dead ? '已死亡' : observerMode ? '观察中' : '你'}）`);
        connectionLabel.textContent = `${userName} · ${observerMode ? '观察中' : '已连接'}`;
        continue;
      }
      let actor = this.actors.get(id);
      if (!actor) {
        actor = this.makeActor(id, data.x, data.y, data.skinId);
        this.actors.set(id, actor);
      }
      actor.setData('skinId', data.skinId);
      (actor.getByName('label') as Phaser.GameObjects.Text).setText(`${data.name}${data.dead ? ' · 已死亡' : ''}`).setY(skinFor(data.skinId).labelOffsetY);
      let motion = this.remoteMotions.get(id);
      if (!motion) { motion = new RemoteMotion(); this.remoteMotions.set(id, motion); }
      motion.push(data, performance.now());
    }
    for (const [id, actor] of this.actors) {
      if (!players.has(id) || id === playerId) { actor.destroy(); this.actors.delete(id); this.remoteMotions.delete(id); }
    }
  }

  update(_time: number, delta: number) {
    if (!sessionReady || !reconnectAllowed || socket?.readyState !== WebSocket.OPEN) { this.updateMachine(false); this.updateStorage(false); return; }
    const control = canControl();
    if (observerMode) {
      const observed = this.observedMotion.sample(performance.now());
      if (observed) {
        this.player.setPosition(observed.x, observed.y);
        this.facing = observed.facing ?? 'down';
        this.externallyMoving = Boolean(observed.moving);
      }
    }
    const left = control && !uiOpen() && (this.cursors.left.isDown || this.keys.A.isDown);
    const right = control && !uiOpen() && (this.cursors.right.isDown || this.keys.D.isDown);
    const up = control && !uiOpen() && (this.cursors.up.isDown || this.keys.W.isDown);
    const down = control && !uiOpen() && (this.cursors.down.isDown || this.keys.S.isDown);
    let dx = Number(right) - Number(left);
    let dy = Number(down) - Number(up);
    const wasMoving = this.moving;
    this.moving = dx !== 0 || dy !== 0;
    if (this.moving) {
      this.externallyMoving = false;
      if (Math.abs(dx) > Math.abs(dy)) this.facing = dx < 0 ? 'left' : 'right';
      else if (dy !== 0) this.facing = dy < 0 ? 'up' : 'down';
      if (dx && dy) { dx *= 0.7071; dy *= 0.7071; }
      const speed = TILE * 3.6 * delta / 1000;
      this.player.x = Phaser.Math.Clamp(this.player.x + dx * speed, MOVEMENT_MARGIN, COLS * TILE - MOVEMENT_MARGIN);
      this.player.y = Phaser.Math.Clamp(this.player.y + dy * speed, MOVEMENT_MARGIN, ROWS * TILE - MOVEMENT_MARGIN);
    }
    this.updateMachine(control);
    this.updateStorage(control);
    const actorFrame = (actor: Phaser.GameObjects.Container, skin: string, direction: string | undefined, moving: boolean, dead = false) => {
      const idle = sayoYawn(actor, skin === 'resident-sayo' && direction === 'down' && !moving && !dead, this.tick);
      if (idle !== undefined) return skinFrame(skin, 'yawn', idle);
      const step = moving && !dead ? [0, 1, 0, 3][Math.floor(this.tick / 130) % 4] : 0;
      return skinFrame(skin, direction, step);
    };
    this.playerBody.setTexture('farm', actorFrame(this.player, this.player.getData('skinId'), this.facing, this.moving || this.externallyMoving, characterDead));
    for (const [id, actor] of this.actors) {
      const data = players.get(id);
      if (!data) continue;
      const rendered = this.remoteMotions.get(id)?.sample(performance.now()) ?? data;
      actor.setPosition(rendered.x, rendered.y);
      const direction = ['down', 'up', 'left', 'right'].includes(rendered.facing ?? '') ? rendered.facing : 'down';
      const texture = actorFrame(actor, data.skinId, direction, Boolean(rendered.moving), data.dead);
      (actor.getByName('body') as Phaser.GameObjects.Image).setTexture('farm', texture);
      actor.setDepth(actor.y + 20);
    }
    this.tick += delta;
    this.player.setDepth(this.player.y + 20);
    const target = this.targetTile();
    this.highlight.setPosition(target.x * TILE + TILE / 2, target.y * TILE + TILE / 2);
    const action = plotActionFor(hotbar.selection, hotbar.state);
    this.highlight.setFillStyle(action === 'hoe' ? 0xffefae : action === 'water' ? 0xa9e6e0 : 0xd8efa8, action ? 0.16 : 0.04);
    if (control && ((this.time.now - this.lastSent > 90 && this.moving) || wasMoving !== this.moving)) {
      send({ type: 'move', x: Math.round(this.player.x), y: Math.round(this.player.y), facing: this.facing, moving: this.moving });
      this.lastSent = this.time.now;
    }
    if (this.time.now - this.lastSent > 300 && !this.moving) this.lastSent = this.time.now;
  }
}

const game = validRoom ? new Phaser.Game({
  type: Phaser.AUTO,
  parent: 'game',
  width: COLS * TILE,
  height: ROWS * TILE,
  backgroundColor: '#78a957',
  pixelArt: true,
  render: { antialias: false, roundPixels: true },
  scale: { mode: Phaser.Scale.RESIZE, autoCenter: Phaser.Scale.CENTER_BOTH },
  scene: [FarmScene],
}) : undefined;

document.querySelector('#observer-inventory')?.addEventListener('click', () => inventoryUI.toggle());

window.addEventListener('keydown', (event) => {
  if (event.altKey || event.ctrlKey || event.metaKey || event.target instanceof HTMLElement && event.target.closest('input,textarea,select,[contenteditable]')) return;
  if ((event.key === 'b' || event.key === 'B') && !event.repeat) { event.preventDefault(); inventoryUI.toggle(); return; }
  if (observerMode || uiOpen() || event.repeat) return;
  if (/^[1-8]$/.test(event.key)) { event.preventDefault(); hotbar.select(Number(event.key) - 1); }
});

document.querySelector('#clear-farm')?.addEventListener('click', () => {
  if (observerMode) return;
  if (window.confirm('要清除这片农场里所有已开垦的土地吗？')) send({ type: 'reset' });
});
document.querySelector('#copy-room')?.addEventListener('click', async () => {
  try { await navigator.clipboard.writeText(location.href); notify('农场链接已复制'); }
  catch { notify('复制失败，请从地址栏分享链接'); }
});
document.querySelector('#share-room')?.addEventListener('click', async () => {
  try { await navigator.clipboard.writeText(location.href); notify('农场链接已复制'); }
  catch { notify('复制失败，请从地址栏分享链接'); }
});
document.querySelector<HTMLButtonElement>('#toggle-panel')?.addEventListener('click', (event) => {
  const button = event.currentTarget as HTMLButtonElement;
  const collapsed = document.querySelector('#farm-panel')?.classList.toggle('collapsed') ?? false;
  button.setAttribute('aria-expanded', String(!collapsed));
});

window.addEventListener('beforeunload', () => { socket?.close(); game?.destroy(true); });
function updateModeToggle() {
  const modeToggle = document.querySelector<HTMLAnchorElement>('#mode-toggle');
  if (!modeToggle) return;
  const target = new URL(location.href);
  target.searchParams.set('user_id', userId);
  if (observerMode) target.searchParams.delete('mode');
  else target.searchParams.set('mode', 'observer');
  modeToggle.href = target.pathname + target.search + target.hash;
  modeToggle.textContent = observerMode ? '切换为控制' : '观察模式';
  modeToggle.title = observerMode ? '切换到可操作模式' : '以只读方式观察农场';
}
if (observerMode) {
  document.querySelector<HTMLElement>('.eyebrow')!.textContent = '只读观察';
  document.querySelector<HTMLElement>('.game-footer')!.textContent = '观察模式 · 可查看农场动态和背包';
}
const roomForm = document.querySelector<HTMLFormElement>('#room-join');
if (roomForm) {
  document.querySelector<HTMLElement>('#app')!.hidden = !validRoom;
  roomForm.hidden = validRoom;
  roomForm.querySelector<HTMLInputElement>('[name=user_id]')!.value = userId;
  roomForm.querySelector<HTMLInputElement>('[name=mode]')!.value = requestedObserverMode ? 'observer' : '';
  if (validRoom) {
    document.querySelector<HTMLElement>('#room-label')!.textContent = roomId;
    const query = new URLSearchParams({ room_id: roomId });
    document.querySelectorAll<HTMLAnchorElement>('a[href="/admin.html"]').forEach(a => a.href = `/admin.html?${query}`);
    query.delete('room_id');
    if (userId) query.set('user_id', userId);
    if (requestedObserverMode) query.set('mode', 'observer');
    document.querySelector<HTMLAnchorElement>('#switch-room')!.href = `/?${query}`;
  }
}
connect();

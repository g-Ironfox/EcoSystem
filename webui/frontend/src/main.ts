import Phaser from 'phaser';
import './style.css';
import farmAtlasUrl from './assets/farm-atlas.png';
import farmAtlasDataUrl from './assets/farm-atlas.json?url';
import assemblies from './assets/assemblies.json';
import woodWallUrl from './assets/wood-wall.png';

type Tool = 'hoe' | 'water' | 'seed';
type PlayerData = { id: string; name: string; x: number; y: number; color: string; facing?: string; moving?: boolean; kind?: 'player' | 'npc'; character?: string };
type Plot = { x: number; y: number; tilled?: boolean; watered?: boolean; seed?: string };

const TILE = 32;
const COLS = 72;
const ROWS = 48;
const BORDER_TILES = 1;
const MOVEMENT_MARGIN = BORDER_TILES * TILE + TILE / 2;
// Keep the original visible area: a larger world must not shrink its characters.
const VIEW_COLS = 18;
const VIEW_ROWS = 12;
const FARMER_PALETTES: Record<string, number> = { '#e68662': 0, '#f28c6b': 0, '#71a8d8': 1, '#d8b34e': 2, '#9b80c9': 3 };
const players = new Map<string, PlayerData>();
const plots = new Map<string, Plot>();
let activeTool: Tool = 'hoe';
let socket: WebSocket | undefined;
let playerId = '';
let userId = new URLSearchParams(location.search).get('user_id')?.trim() ?? '';
let reconnectAllowed = true;
let userName = '你';
let sceneRef: FarmScene | undefined;
let toastTimer = 0;

const connectionLabel = document.querySelector<HTMLElement>('#connection-label')!;
const playerCount = document.querySelector<HTMLElement>('#player-count')!;
const toast = document.querySelector<HTMLElement>('#toast')!;

function notify(text: string) {
  toast.textContent = text;
  toast.classList.add('visible');
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => toast.classList.remove('visible'), 1800);
}

function send(data: object) {
  if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(data));
}

function connect() {
  if (!reconnectAllowed) return;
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
  const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
  socket = new WebSocket(`${protocol}//${location.host}/ws/meadow?user_id=${encodeURIComponent(userId)}`);
  socket.addEventListener('message', (event) => {
    const data = JSON.parse(event.data);
    if (data.type === 'error') {
      reconnectAllowed = false;
      const messages: Record<string, string> = {
        'User disabled': '此用户已停用，请联系管理员',
        'User deleted': '此用户已删除',
        'Invalid user_id': '用户 ID 格式不正确',
      };
      connectionLabel.textContent = messages[data.message] ?? '无法进入农场，请稍后刷新';
      document.querySelector('.connection')?.classList.remove('online');
      notify(connectionLabel.textContent);
      return;
    }
    if (data.type === 'welcome') {
      playerId = data.playerId;
      userName = data.displayName;
      connectionLabel.textContent = `${userName} · 已连接`;
      connectionLabel.title = `用户 ID：${userId}`;
      document.querySelector('.connection')?.classList.add('online');
      document.querySelector<HTMLAnchorElement>('.brand')!.href = `/?user_id=${encodeURIComponent(userId)}`;
    }
    if (data.type === 'state') {
      players.clear();
      Object.entries(data.players as Record<string, PlayerData>).forEach(([id, player]) => players.set(id, player));
      plots.clear();
      Object.values(data.plots as Record<string, Plot>).forEach((plot) => plots.set(`${plot.x},${plot.y}`, plot));
      updatePlayers();
      sceneRef?.syncScene();
    }
    if (data.type === 'player') {
      players.set(data.player.id, data.player);
      sceneRef?.syncScene(false);
    }
    if (data.type === 'plot') {
      const plot = data.plot as Plot;
      plots.set(`${plot.x},${plot.y}`, plot);
      sceneRef?.drawPlot(plot);
      for (const [dx, dy] of [[-1,0],[1,0],[0,-1],[0,1]]) {
        const neighbor = plots.get(`${plot.x + dx},${plot.y + dy}`);
        if (neighbor) sceneRef?.drawPlot(neighbor);
      }
    }
  });
  socket.addEventListener('close', (event) => {
    document.querySelector('.connection')?.classList.remove('online');
    if (event.code === 1008) reconnectAllowed = false;
    if (!reconnectAllowed) return;
    connectionLabel.textContent = '连接中断，正在重连';
    window.setTimeout(connect, 1600);
  });
  socket.addEventListener('error', () => socket?.close());
}

function updatePlayers() {
  const residents = [...players.values()].filter((player) => player.kind === 'npc').length;
  const farmers = players.size - residents;
  playerCount.textContent = `${farmers} 位农夫${residents ? ` · ${residents} 位住民` : ''}`;
}

class FarmScene extends Phaser.Scene {
  private cursors!: Phaser.Types.Input.Keyboard.CursorKeys;
  private keys!: Record<string, Phaser.Input.Keyboard.Key>;
  private actors = new Map<string, Phaser.GameObjects.Container>();
  private player!: Phaser.GameObjects.Container;
  private playerBody!: Phaser.GameObjects.Image;
  private highlight!: Phaser.GameObjects.Rectangle;
  private lastSent = 0;
  private facing = 'down';
  private moving = false;
  private tick = 0;

  constructor() { super('farm'); }

  preload() {
    this.load.atlas('farm', farmAtlasUrl, farmAtlasDataUrl);
    this.load.spritesheet('wood-wall', woodWallUrl, { frameWidth: 32, frameHeight: 48 });
  }

  create() {
    sceneRef = this;
    this.cameras.main.setBackgroundColor('#78a957');
    this.drawWorld();
    this.drawFarmObjects();
    this.drawBoundary();
    this.cursors = this.input.keyboard!.createCursorKeys();
    this.keys = this.input.keyboard!.addKeys('W,A,S,D,SPACE') as Record<string, Phaser.Input.Keyboard.Key>;
    this.input.keyboard!.on('keydown-SPACE', () => this.useTool());
    this.input.on('pointerdown', (pointer: Phaser.Input.Pointer) => {
      const tile = this.tileAt(pointer.worldX, pointer.worldY);
      this.faceTile(tile.x, tile.y);
      this.useTool(tile);
    });
    this.highlight = this.add.rectangle(0, 0, TILE - 4, TILE - 4, 0xfff5b5, 0.17)
      .setStrokeStyle(2, 0xfff1a3, 0.95).setDepth(7);
    this.player = this.makeActor('you', 8 * TILE, 6 * TILE, '#e68662', true);
    this.playerBody = this.player.getByName('body') as Phaser.GameObjects.Image;
    this.actors.set('you', this.player);
    this.cameras.main.setBounds(-6 * TILE, -6 * TILE, (COLS + 12) * TILE, (ROWS + 12) * TILE);
    this.cameras.main.startFollow(this.player, true, 0.12, 0.12);
    this.fitCamera();
    this.scale.on('resize', () => this.fitCamera());
    this.syncScene();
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

  private assemble(name: keyof typeof assemblies, x: number, y: number) {
    const object = assemblies[name];
    const group = this.add.container(x, y).setDepth(y);
    for (const tile of object.tiles) {
      group.add(this.add.image(tile.x - object.width / 2, tile.y - object.height + 8, 'farm', tile.name).setOrigin(0));
    }
    return group;
  }

  private drawWorld() {
    const hash = (x: number, y: number) => Math.abs((x * 374761393 + y * 668265263) ^ ((x + y) * 1274126177));
    // Decorative meadow extends past the playable map so full-screen integer zoom
    // never stretches pixels or exposes a blank border on wider viewports.
    for (let y = -8; y < ROWS + 8; y++) {
      for (let x = -8; x < COLS + 8; x++) {
        this.sprite('grass-' + hash(x, y) % 8, x * TILE, y * TILE, -10, 0, 0);
      }
    }
    const paths = new Set<string>();
    for (let x = BORDER_TILES; x < COLS - BORDER_TILES; x++) {
      paths.add(x + ',5'); paths.add(x + ',6');
    }
    for (let y = 3; y <= 4; y++) for (let x = 3; x <= 4; x++) paths.add(x + ',' + y);
    for (let y = 7; y <= 9; y++) paths.add('8,' + y);
    // Connect the southern meadow and eastern grove to the original farm path.
    for (let y = 7; y < ROWS - 2; y++) {
      paths.add('22,' + y); paths.add('23,' + y);
    }
    for (let x = 8; x <= 58; x++) paths.add(x + ',17');
    for (let y = 7; y <= 36; y++) paths.add('49,' + y);
    for (let x = 23; x <= 62; x++) paths.add(x + ',32');
    const water = new Set(['14,7','15,7','13,8','14,8','15,8','16,8','13,9','14,9','15,9','16,9','14,10','15,10']);
    for (const [kind, cells] of [['path', paths], ['water', water]] as const) {
      for (const key of cells) {
        const [x, y] = key.split(',').map(Number);
        const mask = Number(cells.has(x + ',' + (y - 1))) + Number(cells.has((x + 1) + ',' + y)) * 2
          + Number(cells.has(x + ',' + (y + 1))) * 4 + Number(cells.has((x - 1) + ',' + y)) * 8;
        this.sprite(kind + '-' + mask, x * TILE, y * TILE, -5, 0, 0);
      }
    }
    for (const [x, y] of [[14.3, 8.2], [15.5, 9.6]]) {
      const ripple = this.sprite('ripples', x * TILE, y * TILE, -3);
      this.tweens.add({ targets: ripple, alpha: 0.35, x: ripple.x + 3, duration: 2400, yoyo: true, repeat: -1 });
    }
    this.sprite('lily', 15.5 * TILE, 8.5 * TILE, -2);
  }

  private drawFarmObjects() {
    this.assemble('cottage', 3.4 * TILE, 4.6 * TILE);
    for (const [x, y, apple] of [[0.6, 3.8, 0], [6.4, 2.4, 1], [10.7, 1.5, 0], [15.6, 2.4, 1], [17.5, 4.6, 0], [1.1, 10.3, 0], [4.3, 12.0, 1], [11.2, 12.3, 0], [18.0, 10.8, 0]]) {
      this.assemble(apple ? 'tree-apple' : 'tree-oak', x * TILE, y * TILE);
    }
    // Leave broad clearings for farming; trees mark the new edges and grove.
    for (const [x, y, apple] of [
      [21.5, 2.8, 1], [27.2, 3.4, 0], [32.5, 2.6, 1], [35.0, 4.5, 0],
      [27.5, 10.4, 1], [32.7, 11.6, 0], [35.2, 15.4, 0],
      [1.2, 16.5, 0], [3.8, 22.8, 1], [11.4, 23.2, 0],
      [18.2, 22.7, 1], [27.8, 22.9, 0], [33.7, 22.5, 1],
    ]) {
      this.assemble(apple ? 'tree-apple' : 'tree-oak', x * TILE, y * TILE);
    }
    // Lightly populate the new meadows while leaving the paths and clearings open.
    for (let y = 10; y < ROWS - 3; y += 7) {
      for (let x = 28; x < COLS - 3; x += 8) {
        if (x < 36 && y < 24) continue;
        if (Math.abs(x - 49) < 3 || Math.abs(y - 17) < 2 || Math.abs(y - 32) < 2) continue;
        this.assemble((x + y) % 3 ? 'tree-oak' : 'tree-apple', (x + .5) * TILE, (y + .4) * TILE);
        this.sprite('bush', (x + 1.6) * TILE, (y + .9) * TILE, (y + .9) * TILE, .5, 1);
        this.sprite('daisies', (x - 1.4) * TILE, (y + 1.5) * TILE, (y + 1.5) * TILE, .5, 1);
      }
    }
    const props: [string, number, number][] = [
      ['barrel', 1.55, 4.65], ['mailbox', 5.5, 4.7], ['crate', 6.3, 4.75], ['sign', 7.5, 5.1],
      ['sunflowers', 1.5, 4.7], ['sunflowers', 10.8, 3.8], ['sunflowers', 11.6, 3.9],
      ['scarecrow', 10.8, 9.5], ['log', 2.8, 9.7], ['rock', 4.2, 8.8], ['rock', 12.4, 10.4],
      ['bush', 0.6, 7.8], ['bush', 16.9, 2.9], ['mushrooms', 1.7, 9.8], ['mushrooms', 6.8, 2.5],
      ['reeds', 13.0, 8.9], ['reeds', 16.9, 10.1], ['bush', 16.7, 10.9],
    ];
    for (let x = 6.8; x <= 10.8; x++) props.push(['fence', x, 4.65]);
    for (let x = 6.0; x <= 10.0; x++) props.push(['fence', x, 11.2]);
    for (const [x, y] of [[6.3,3.5],[9.2,2.8],[10.3,3.6],[11.7,4.7],[3.5,8.8],[5.2,10.4],[11.8,9.8],[12,7.5],[16.7,7.4],[1.2,7.5]]) {
      props.push(['daisies', x, y], ['tuft', x + .35, y + .55]);
    }
    for (const [x, y] of [[20,3.8],[29,7.8],[33,13.8],[5,15],[14,15.2],[10,20.5],[26,19.5],[31,21]]) {
      props.push(['daisies', x, y], ['tuft', x + .6, y + .5]);
    }
    props.push(['sign', 21.3, 7.5], ['bush', 29.5, 12.5], ['bush', 2, 20],
      ['rock', 34, 17], ['log', 5.5, 21.5], ['mushrooms', 28.5, 11]);
    for (const [name, x, y] of props) this.sprite(name, x * TILE, y * TILE, y * TILE, .5, 1);
  }

  private drawBoundary() {
    // Use non-overlapping side segments. The last segment stops at the top
    // of the southern corner artwork, before it can cover the corner post.
    for (let y = 1; y < ROWS - 1; y++) {
      for (const x of [0, COLS - 1]) {
        this.add.image(x * TILE, (y + 1) * TILE, 'wood-wall', 2)
          .setOrigin(0, 1).setCrop(0, 16, TILE, y === ROWS - 2 ? 16 : TILE)
          .setDepth((y + 1) * TILE);
      }
    }
    for (let x = 0; x < COLS; x++) {
      for (const y of [0, ROWS - 1]) {
        // Dedicated NW/NE/SW/SE caps end the horizontal boards at the post.
        const corner = x === 0 ? (y === 0 ? 3 : 5)
          : x === COLS - 1 ? (y === 0 ? 4 : 6) : x % 2;
        this.add.image(x * TILE, (y + 1) * TILE, 'wood-wall', corner)
          .setOrigin(0, 1).setDepth((y + 1) * TILE + 1);
      }
    }
  }

  private makeActor(id: string, x: number, y: number, color: string, local = false, character?: string) {
    const actor = this.add.container(x, y).setDepth(y + 20);
    const colorId = FARMER_PALETTES[color.toLowerCase()] ?? 0;
    const shadow = this.sprite('shadow', 0, 3, 0, .5, 1).setName('shadow');
    const body = this.sprite(character ? `resident-48-${character}-down-0` : `farmer-${colorId}-down-0`, 0, 0, 2, .5, 1).setName('body');
    const name = this.add.text(0, character ? -52 : -36, local ? '你' : id, {
      fontFamily: 'Arial, sans-serif', fontSize: '8px', color: '#fff2d1',
      stroke: '#4d5940', strokeThickness: 2, fontStyle: 'bold',
    }).setName('label').setOrigin(0.5);
    actor.add([shadow, body, name]);
    actor.setData('colorId', colorId);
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

  private useTool(target = this.targetTile()) {
    const tile = target;
    if (tile.x < BORDER_TILES || tile.x >= COLS - BORDER_TILES
      || tile.y < BORDER_TILES || tile.y >= ROWS - BORDER_TILES) {
      notify('木墙边界不能开垦，请在墙内耕种');
      return;
    }
    const plot = plots.get(`${tile.x},${tile.y}`);
    if (activeTool === 'hoe' || plot?.tilled) {
      send({ type: 'plot', x: tile.x, y: tile.y, action: activeTool });
      if (activeTool === 'hoe') notify(plot?.tilled ? '土地恢复原样' : '开垦了一块土地');
      else notify(activeTool === 'water' ? '作物喝饱水啦' : '种子埋进土里了');
    } else {
      notify('先用锄头开垦土地');
    }
  }

  drawPlot(plot: Plot) {
    const key = plot.x + ',' + plot.y;
    this.children.getByName('plot-' + key)?.destroy();
    if (!plot.tilled) return;
    const tile = this.add.container(plot.x * TILE, plot.y * TILE).setDepth(-1).setName('plot-' + key);
    const adjacent = (x: number, y: number) => plots.get(x + ',' + y)?.tilled ?? false;
    const mask = Number(adjacent(plot.x, plot.y - 1)) + Number(adjacent(plot.x + 1, plot.y)) * 2
      + Number(adjacent(plot.x, plot.y + 1)) * 4 + Number(adjacent(plot.x - 1, plot.y)) * 8;
    tile.add(this.add.image(0, 0, 'farm', (plot.watered ? 'wet-' : 'soil-') + mask).setOrigin(0));
    if (plot.seed) tile.add(this.add.image(0, 0, 'farm', plot.watered ? 'crop-1' : 'crop-0').setOrigin(0));
  }

  syncScene(redrawPlots = true) {
    if (redrawPlots) {
      for (const child of this.children.getChildren().slice()) if (child.name.startsWith('plot-')) child.destroy();
      for (const plot of plots.values()) this.drawPlot(plot);
    }
    for (const [id, data] of players) {
      if (id === playerId) {
        userName = data.name;
        this.player.setData('colorId', FARMER_PALETTES[data.color.toLowerCase()] ?? 0);
        (this.player.getByName('label') as Phaser.GameObjects.Text).setText(`${userName}（你）`);
        connectionLabel.textContent = `${userName} · 已连接`;
        continue;
      }
      let actor = this.actors.get(id);
      if (!actor) {
        actor = this.makeActor(id, data.x, data.y, data.color, false, data.kind === 'npc' ? data.character : undefined);
        this.actors.set(id, actor);
      }
      (actor.getByName('label') as Phaser.GameObjects.Text).setText(data.kind === 'npc' ? `${data.name} · 住民` : data.name);
      if (actor.getData('targetX') !== data.x || actor.getData('targetY') !== data.y) {
        actor.setData({ targetX: data.x, targetY: data.y });
        this.tweens.killTweensOf(actor);
        this.tweens.add({ targets: actor, x: data.x, y: data.y, duration: 100, ease: 'Linear' });
      }
    }
    for (const [id, actor] of this.actors) {
      if (id !== 'you' && !players.has(id)) { actor.destroy(); this.actors.delete(id); }
    }
  }

  update(_time: number, delta: number) {
    if (!reconnectAllowed || socket?.readyState !== WebSocket.OPEN) return;
    const left = this.cursors.left.isDown || this.keys.A.isDown;
    const right = this.cursors.right.isDown || this.keys.D.isDown;
    const up = this.cursors.up.isDown || this.keys.W.isDown;
    const down = this.cursors.down.isDown || this.keys.S.isDown;
    let dx = Number(right) - Number(left);
    let dy = Number(down) - Number(up);
    const wasMoving = this.moving;
    this.moving = dx !== 0 || dy !== 0;
    if (this.moving) {
      if (Math.abs(dx) > Math.abs(dy)) this.facing = dx < 0 ? 'left' : 'right';
      else if (dy !== 0) this.facing = dy < 0 ? 'up' : 'down';
      if (dx && dy) { dx *= 0.7071; dy *= 0.7071; }
      const speed = TILE * 3.6 * delta / 1000;
      this.player.x = Phaser.Math.Clamp(this.player.x + dx * speed, MOVEMENT_MARGIN, COLS * TILE - MOVEMENT_MARGIN);
      this.player.y = Phaser.Math.Clamp(this.player.y + dy * speed, MOVEMENT_MARGIN, ROWS * TILE - MOVEMENT_MARGIN);
    }
    const walkFrame = (moving: boolean) => moving ? [0, 1, 0, 3][Math.floor(this.tick / 130) % 4] : 0;
    this.playerBody.setTexture('farm', `farmer-${this.player.getData('colorId')}-${this.facing}-${walkFrame(this.moving)}`);
    for (const [id, actor] of this.actors) {
      if (id === 'you') continue;
      const data = players.get(id);
      if (!data) continue;
      // NPCs keep their front view while movement still drives position and walk frames.
      const direction = data.kind === 'npc' ? 'down'
        : (['down','up','left','right'].includes(data.facing ?? '') ? data.facing : 'down');
      const frame = walkFrame(Boolean(data.moving));
      const texture = data.kind === 'npc' && data.character
        ? `resident-48-${data.character}-${direction}-${frame}`
        : `farmer-${actor.getData('colorId')}-${direction}-${frame}`;
      (actor.getByName('body') as Phaser.GameObjects.Image).setTexture('farm', texture);
      actor.setDepth(actor.y + 20);
    }
    this.tick += delta;
    this.player.setDepth(this.player.y + 20);
    const target = this.targetTile();
    this.highlight.setPosition(target.x * TILE + TILE / 2, target.y * TILE + TILE / 2);
    this.highlight.setFillStyle(activeTool === 'hoe' ? 0xffefae : activeTool === 'water' ? 0xa9e6e0 : 0xd8efa8, 0.16);
    if ((this.time.now - this.lastSent > 90 && this.moving) || wasMoving !== this.moving) {
      send({ type: 'move', x: Math.round(this.player.x), y: Math.round(this.player.y), facing: this.facing, moving: this.moving });
      this.lastSent = this.time.now;
    }
    if (this.time.now - this.lastSent > 300 && !this.moving) this.lastSent = this.time.now;
  }
}

const game = new Phaser.Game({
  type: Phaser.AUTO,
  parent: 'game',
  width: COLS * TILE,
  height: ROWS * TILE,
  backgroundColor: '#78a957',
  pixelArt: true,
  render: { antialias: false, roundPixels: true },
  scale: { mode: Phaser.Scale.RESIZE, autoCenter: Phaser.Scale.CENTER_BOTH },
  scene: [FarmScene],
});

document.querySelectorAll<HTMLButtonElement>('.tool').forEach((button) => {
  button.addEventListener('click', () => {
    activeTool = button.dataset.tool as Tool;
    document.querySelector('.tool.active')?.classList.remove('active');
    button.classList.add('active');
  });
});

window.addEventListener('keydown', (event) => {
  const key = event.key;
  if (['1', '2', '3'].includes(key)) document.querySelector<HTMLButtonElement>(`.tool[data-tool="${({ '1': 'hoe', '2': 'water', '3': 'seed' } as Record<string, string>)[key]}"]`)?.click();
});

document.querySelector('#clear-farm')?.addEventListener('click', () => {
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

window.addEventListener('beforeunload', () => { socket?.close(); game.destroy(true); });
connect();

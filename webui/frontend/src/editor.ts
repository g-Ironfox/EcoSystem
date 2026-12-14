import Phaser from 'phaser';
import './editor.css';
import atlasUrl from './assets/farm-atlas.png';
import atlasDataUrl from './assets/farm-atlas.json?url';
import woodWallUrl from './assets/wood-wall.png';
import { machineTextures } from './machine-assets';
import { isMachineType } from './machine-interaction';
import assemblies from './assets/assemblies.json';
import { catalog, DEFAULT_MAP, cloneMap, insideMap, readMap, validateMap, type MapDocument, type MapObject, type MapResponse, type ObjectKind, type TerrainKind } from './map-model';
import { MapRenderer, objectBounds } from './map-renderer';
import { objectAtGrid, objectGridPosition, objectGeometry, clampGridPosition, gridPositionFits } from './object-grid';

type Mode = 'terrain' | 'object' | 'select' | 'erase' | 'pan';
const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
const roomId = new URLSearchParams(location.search).get('room_id') ?? '';
const roomQuery = new URLSearchParams({ room_id: roomId });
const DRAFT_KEY = `little-acre-map-draft-v1:${roomId}`;
document.querySelector<HTMLAnchorElement>('.editor-brand')!.href = `/admin.html?${roomQuery}`;
document.querySelector<HTMLAnchorElement>('a[target="_blank"]')!.href = `/?${roomQuery}`;
if (!roomId) location.replace('/admin.html');
const TILE = 32;
let map = cloneMap(DEFAULT_MAP);
let revision = 0;
let savedSnapshot = '';
let loaded = false;
let saving = false;
let mode: Mode = 'terrain';
let terrain: 'grass' | TerrainKind = 'grass';
let objectKind: ObjectKind = 'tree-oak';
let brushSize = 1;
let selectedId: string | null = null;
let gridVisible = true;
let spaceHeld = false;
let scene: EditorScene | undefined;
let renderDirty = true;
let mapGeneration = 0;
let toastTimer = 0;
let draftTimer = 0;
const history: string[] = [];
const future: string[] = [];
const snapshot = () => JSON.stringify(map);
const dirty = () => loaded && snapshot() !== savedSnapshot;
const selected = () => map.objects.find((obj) => obj.id === selectedId);

function notify(message: string, error = false) {
  const toast = $('editor-toast');
  toast.textContent = message;
  toast.classList.toggle('error', error);
  toast.classList.add('visible');
  clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => toast.classList.remove('visible'), error ? 6500 : 3200);
}

function storeDraft() {
  if (!loaded) return;
  try {
    if (dirty()) localStorage.setItem(DRAFT_KEY, JSON.stringify({ map, baseRevision: revision }));
    else localStorage.removeItem(DRAFT_KEY);
  } catch { $('footer-message').textContent = '本机草稿存储空间不足，请导出 JSON 备份'; }
}

function selectionUI() {
  const obj = selected();
  $('selection-empty').hidden = Boolean(obj);
  $('selection-fields').hidden = !obj;
  $('selection-name').textContent = obj ? catalog[obj.type].name : '未选择';
  if (obj) {
    const position = objectGridPosition(obj), geometry = objectGeometry(obj.type);
    for (const key of ['x', 'y'] as const) {
      const input = $<HTMLInputElement>('selected-' + key);
      if (document.activeElement !== input) input.value = String(Number(position[key].toFixed(3)));
      input.max = String(key === 'x' ? 71 - geometry.columns : 47 - geometry.rows);
    }
    $('selection-footprint').textContent = `占地 ${geometry.columns} × ${geometry.rows} 格 · 坐标为左上角`;
  }
}

function updateUI() {
  const changed = dirty();
  $('save-state').parentElement!.classList.toggle('dirty', changed);
  $('save-state').textContent = saving ? '正在保存…' : !loaded ? '正在载入地图…' : changed ? '有未保存的修改' : '所有修改已保存';
  $('revision-label').textContent = loaded ? `版本 ${revision}` : '';
  $<HTMLButtonElement>('save-map').disabled = !loaded || saving || !changed;
  $<HTMLButtonElement>('undo').disabled = !history.length;
  $<HTMLButtonElement>('redo').disabled = !future.length;
  if (document.activeElement !== $('map-name')) $<HTMLInputElement>('map-name').value = map.name;
  $('terrain-count').textContent = String(map.terrain.length);
  $('object-count').textContent = String(map.objects.length);
  $('footer-message').textContent = loaded ? (changed ? '草稿自动暂存于本机 · 保存后更新游戏' : '地图已连接 · 可以开始布置') : '正在准备地图与素材';
  selectionUI();
}

function changed() {
  renderDirty = true;
  mapGeneration++;
}

function commit(before: string) {
  if (before === snapshot()) return;
  history.push(before);
  if (history.length > 60) history.shift();
  future.length = 0;
  changed(); updateUI(); storeDraft();
}

function changeMap(action: () => void) {
  if (!loaded) return;
  scene?.finishGesture();
  const before = snapshot(); action(); commit(before);
}

function setMode(next: Mode) {
  scene?.finishGesture();
  mode = next;
  document.querySelectorAll<HTMLButtonElement>('[data-mode]').forEach((button) => button.classList.toggle('active', button.dataset.mode === next));
  document.querySelectorAll<HTMLButtonElement>('[data-terrain]').forEach((button) => button.classList.toggle('active', next === 'terrain' && button.dataset.terrain === terrain));
  document.querySelectorAll<HTMLButtonElement>('[data-object]').forEach((button) => button.classList.toggle('active', next === 'object' && button.dataset.object === objectKind));
  $('current-tool').textContent = next === 'terrain' ? `${({ grass: '草地', path: '小路', water: '水域', soil: '耕地' })[terrain]}画笔 · 拖动绘制`
    : next === 'object' ? `${catalog[objectKind].name} · 点击放置`
    : next === 'select' ? '选择物件 · 拖动移动位置' : next === 'erase' ? '橡皮 · 擦除地形和物件' : '平移 · 拖动画布';
  scene?.refreshCursor();
}

function undo(redo = false) {
  if (!loaded) return;
  scene?.finishGesture();
  const from = redo ? future : history;
  const to = redo ? history : future;
  const value = from.pop();
  if (!value) return;
  to.push(snapshot()); map = JSON.parse(value) as MapDocument;
  if (!selected()) selectedId = null;
  changed(); updateUI(); storeDraft();
}

function download(document: MapDocument, suffix = '') {
  const url = URL.createObjectURL(new Blob([JSON.stringify(document, null, 2)], { type: 'application/json' }));
  const a = documentElement('a');
  a.href = url; a.download = `little-acre-map${suffix}.json`; a.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function documentElement<K extends keyof HTMLElementTagNameMap>(tag: K) { return document.createElement(tag); }

async function save() {
  if (!loaded || saving) return;
  scene?.finishGesture();
  if (!dirty()) return;
  const outgoing = cloneMap(map);
  try { validateMap(outgoing); }
  catch (error) { notify((error as Error).message, true); return; }
  saving = true; updateUI();
  try {
    const response = await fetch(`/api/admin/map?${roomQuery}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ map: outgoing, expectedRevision: revision }) });
    const body = await response.json();
    if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : '地图数据未通过校验，请检查坐标或重新导入');
    const saved = body as MapResponse;
    revision = saved.revision;
    savedSnapshot = JSON.stringify(saved.map);
    storeDraft();
    notify(`已保存为版本 ${revision}，游戏中的地图已同步更新`);
  } catch (error) { notify((error as Error).message || '保存失败，请检查网络后重试', true); }
  finally { saving = false; updateUI(); }
}

async function load(offerDraft = false) {
  if (saving) return;
  try {
    const data = await readMap(roomId);
    map = data.map; revision = data.revision; savedSnapshot = snapshot(); loaded = true;
    selectedId = null; history.length = 0; future.length = 0;
    changed(); updateUI();
    if (offerDraft) {
      try {
        const text = localStorage.getItem(DRAFT_KEY);
        if (text) {
          const draft = JSON.parse(text) as { map: unknown; baseRevision: number };
          const draftMap = validateMap(draft.map);
          if (JSON.stringify(draftMap) !== savedSnapshot) {
            const stale = draft.baseRevision !== revision;
            $('draft-banner').hidden = false;
            $('draft-message').textContent = stale ? '发现旧版本的本机草稿，可先下载备份。' : '发现上次未保存的本机草稿。';
            $('restore-draft').textContent = stale ? '下载草稿' : '恢复草稿';
            $('restore-draft').onclick = () => {
              if (stale) { download(draftMap, '-draft'); return; }
              if (dirty() && !window.confirm('用上次草稿替换当前修改？当前修改可以撤销。')) return;
              changeMap(() => { map = cloneMap(draftMap); selectedId = null; });
              $('draft-banner').hidden = true; notify('草稿已恢复，保存后即可同步到游戏');
            };
          }
        }
      } catch { notify('本机草稿无法读取，可继续编辑已保存地图', true); }
    }
  } catch (error) {
    notify((error as Error).message, true);
    $('save-state').textContent = '加载失败';
    $('footer-message').textContent = '地图加载失败，请点击「重新载入」重试';
  }
}

function deleteSelected() {
  if (!selected()) return;
  changeMap(() => { map.objects = map.objects.filter((obj) => obj.id !== selectedId); selectedId = null; });
}

function duplicateSelected() {
  const obj = selected();
  if (!obj) return;
  if (map.objects.length >= 1500) { notify('最多可放置 1500 个物件', true); return; }
  changeMap(() => {
    const position = objectGridPosition(obj);
    const target = clampGridPosition(obj.type, position.x + 1, position.y + 1);
    const copy = { ...obj, id: `object-${crypto.randomUUID()}`, ...objectAtGrid(obj.type, target.x, target.y) };
    map.objects.push(copy); selectedId = copy.id;
  });
}

for (const [kind, info] of Object.entries(catalog)) {
  const button = documentElement('button'); button.className = 'material';
  button.dataset.object = kind; button.dataset.category = info.group;
  button.title = `放置${info.name}`;
  const canvas = documentElement('canvas'); canvas.width = 64; canvas.height = 64; canvas.dataset.objectThumb = kind;
  const label = documentElement('span'); label.textContent = info.name;
  button.append(canvas, label);
  button.onclick = () => { objectKind = kind as ObjectKind; setMode('object'); };
  $('object-palette').append(button);
}
$('asset-count').textContent = `${Object.keys(catalog).length} 件素材`;
document.querySelectorAll<HTMLButtonElement>('[data-terrain]').forEach((button) => button.onclick = () => { terrain = button.dataset.terrain as typeof terrain; setMode('terrain'); });
document.querySelectorAll<HTMLButtonElement>('[data-mode]').forEach((button) => button.onclick = () => setMode(button.dataset.mode as Mode));
document.querySelectorAll<HTMLButtonElement>('#category-tabs button').forEach((button) => button.onclick = () => {
  document.querySelector('#category-tabs .active')?.classList.remove('active'); button.classList.add('active');
  document.querySelectorAll<HTMLButtonElement>('[data-object]').forEach((item) => { item.hidden = button.dataset.category !== '全部' && item.dataset.category !== button.dataset.category; });
});
$('brush-size').oninput = () => { brushSize = Number($<HTMLInputElement>('brush-size').value); $('brush-label').textContent = `${brushSize} × ${brushSize} 格`; scene?.refreshCursor(); };
$('undo').onclick = () => undo(); $('redo').onclick = () => undo(true);
$('save-map').onclick = () => void save();
$('export-map').onclick = () => { if (loaded) download(map); };
$('import-map').onclick = () => { if (loaded) $<HTMLInputElement>('import-file').click(); };
$('import-file').onchange = async () => {
  const input = $<HTMLInputElement>('import-file');
  const file = input.files?.[0];
  if (!file) return;
  try {
    if (file.size > 1_500_000) throw new Error('地图文件过大，请选择小于 1.5 MB 的 JSON');
    const value = JSON.parse(await file.text());
    const incoming = validateMap(value?.map ?? value);
    changeMap(() => { map = incoming; selectedId = null; });
    notify('地图已导入草稿，保存后才会更新游戏');
  } catch (error) { notify((error as Error).message || '导入失败，请选择地图 JSON', true); }
  input.value = '';
};
$('reload-map').onclick = () => {
  if (dirty() && !window.confirm('放弃当前未保存的修改，重新载入已保存的地图？建议先导出备份。')) return;
  void load().then(() => { if (loaded) { storeDraft(); $('draft-banner').hidden = true; } });
};
$('dismiss-draft').onclick = () => { $('draft-banner').hidden = true; };
$('toggle-grid').onclick = () => {
  gridVisible = !gridVisible; $('toggle-grid').classList.toggle('active', gridVisible);
  $('toggle-grid').setAttribute('aria-pressed', String(gridVisible)); scene?.setGridVisible();
};
$('fit-map').onclick = () => scene?.fitMap();
$('zoom-in').onclick = () => scene?.zoomBy(1.25);
$('zoom-out').onclick = () => scene?.zoomBy(.8);
$('delete-object').onclick = deleteSelected;
$('duplicate-object').onclick = duplicateSelected;
let nameBefore = '';
$('map-name').onfocus = () => { nameBefore = snapshot(); };
$('map-name').oninput = () => {
  if (!loaded) return;
  map.name = $<HTMLInputElement>('map-name').value;
  updateUI(); clearTimeout(draftTimer); draftTimer = window.setTimeout(storeDraft, 500);
};
$('map-name').onchange = () => { if (loaded && nameBefore) commit(nameBefore); };
for (const key of ['x', 'y'] as const) $('selected-' + key).onchange = () => {
  const obj = selected();
  if (!obj) return;
  const value = Number($<HTMLInputElement>('selected-' + key).value);
  const position = objectGridPosition(obj);
  const target = { x: Math.round(position.x), y: Math.round(position.y), [key]: value };
  if (!gridPositionFits(obj.type, target.x, target.y)) {
    notify('请输入整格坐标，并让物件的整个占地保持在木墙内', true);
    $<HTMLInputElement>('selected-' + key).value = String(Number(position[key].toFixed(3))); return;
  }
  changeMap(() => { Object.assign(obj, objectAtGrid(obj.type, target.x, target.y)); });
};

window.addEventListener('keydown', (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's') { event.preventDefault(); void save(); return; }
  if ((event.target as HTMLElement).closest('input,textarea,select,[contenteditable=true]')) return;
  const key = event.key.toLowerCase();
  if (event.ctrlKey || event.metaKey) {
    if (key === 's') { event.preventDefault(); void save(); }
    if (key === 'z') { event.preventDefault(); undo(event.shiftKey); }
    if (key === 'y') { event.preventDefault(); undo(true); }
    return;
  }
  if (event.code === 'Space') { event.preventDefault(); spaceHeld = true; return; }
  if (event.repeat) return;
  if (key === 'b') setMode('terrain');
  if (key === 'v') setMode('select');
  if (key === 'e') setMode('erase');
  if (key === 'h') setMode('pan');
  if (key === 'g') $('toggle-grid').click();
  if (key === 'delete' || key === 'backspace') { event.preventDefault(); deleteSelected(); }
});
window.addEventListener('keyup', (event) => { if (event.code === 'Space') spaceHeld = false; });
window.addEventListener('blur', () => { spaceHeld = false; scene?.finishGesture(); });
window.addEventListener('beforeunload', (event) => {
  scene?.finishGesture(); storeDraft();
  if (dirty()) { event.preventDefault(); event.returnValue = ''; }
});

class EditorScene extends Phaser.Scene {
  private mapLayer!: MapRenderer;
  private grid!: Phaser.GameObjects.Graphics;
  private cursor!: Phaser.GameObjects.Graphics;
  private selection!: Phaser.GameObjects.Graphics;
  private before: string | null = null;
  private panning = false;
  private lastScreen = { x: 0, y: 0 };
  private lastCell: { x: number; y: number } | null = null;
  private dragOffset: { x: number; y: number } | null = null;
  private hover = { x: -100, y: -100 };
  private miniState = '';
  private fitMode = true;

  constructor() { super('map-editor'); }
  preload() {
    this.load.atlas('farm', atlasUrl, atlasDataUrl);
    for (const [type, url] of Object.entries(machineTextures)) this.load.image(type, url);
    this.load.spritesheet('wood-wall', woodWallUrl, { frameWidth: 32, frameHeight: 48 });
    this.load.on('loaderror', () => notify('部分素材加载失败，请刷新页面重试', true));
  }
  create() {
    scene = this;
    this.cameras.main.setBackgroundColor('#d3dbc3').setRoundPixels(true);
    this.mapLayer = new MapRenderer(this, map, 0);
    this.grid = this.add.graphics().setDepth(100000);
    this.grid.lineStyle(1, 0x49623c, .16);
    for (let x = 0; x <= 72; x++) this.grid.lineBetween(x * TILE, 0, x * TILE, 48 * TILE);
    for (let y = 0; y <= 48; y++) this.grid.lineBetween(0, y * TILE, 72 * TILE, y * TILE);
    this.cursor = this.add.graphics().setDepth(100002);
    this.selection = this.add.graphics().setDepth(100001);
    this.input.mouse!.disableContextMenu();
    this.input.on('pointerdown', (pointer: Phaser.Input.Pointer) => this.down(pointer));
    this.input.on('pointermove', (pointer: Phaser.Input.Pointer) => this.move(pointer));
    this.input.on('pointerup', () => this.finishGesture());
    this.input.on('pointerupoutside', () => this.finishGesture());
    this.input.on('wheel', (pointer: Phaser.Input.Pointer, _objects: unknown, _dx: number, dy: number) => this.zoomBy(dy > 0 ? .9 : 1.1, pointer));
    this.game.canvas.addEventListener('pointerleave', () => { this.cursor.clear(); });
    window.addEventListener('pointerup', () => this.finishGesture());
    this.scale.on('resize', () => { this.miniState = ''; if (this.fitMode) this.fitMap(); });
    $('mini-map').onclick = (event) => {
      this.fitMode = false;
      const rect = $('mini-map').getBoundingClientRect();
      this.cameras.main.centerOn((event.clientX - rect.left) / rect.width * 72 * TILE, (event.clientY - rect.top) / rect.height * 48 * TILE);
    };
    this.paintThumbnails(); this.fitMap(); this.setGridVisible(); updateUI();
  }

  setGridVisible() { this.grid?.setVisible(gridVisible); }
  fitMap() {
    this.fitMode = true;
    const cam = this.cameras.main;
    const zoom = Phaser.Math.Clamp(Math.min((this.scale.width - 56) / (72 * TILE), (this.scale.height - 132) / (48 * TILE)), .08, 2);
    cam.setZoom(zoom).centerOn(36 * TILE, 24 * TILE);
    $('zoom-label').textContent = `${Math.round(zoom * 100)}%`;
  }
  zoomBy(factor: number, pointer?: Phaser.Input.Pointer) {
    this.fitMode = false;
    const cam = this.cameras.main;
    const world = pointer ? cam.getWorldPoint(pointer.x, pointer.y) : null;
    const zoom = Phaser.Math.Clamp(cam.zoom * factor, .08, 4);
    cam.setZoom(zoom);
    if (world && pointer) cam.centerOn(world.x - (pointer.x - cam.width / 2) / zoom, world.y - (pointer.y - cam.height / 2) / zoom);
    $('zoom-label').textContent = `${Math.round(zoom * 100)}%`;
  }
  private point(pointer: Phaser.Input.Pointer) {
    const world = this.cameras.main.getWorldPoint(pointer.x, pointer.y);
    this.hover = world;
    const cell = { x: Math.floor(world.x / TILE), y: Math.floor(world.y / TILE) };
    $('cursor-position').textContent = `X ${cell.x} · Y ${cell.y}`;
    return { world, cell };
  }
  private pick(x: number, y: number): MapObject | undefined {
    return [...map.objects].sort((a, b) => b.y - a.y).find((obj) => objectBounds(obj).contains(x, y));
  }
  private down(pointer: Phaser.Input.Pointer) {
    if (!loaded) return;
    this.finishGesture();
    const { world, cell } = this.point(pointer);
    if (mode === 'pan' || spaceHeld || pointer.middleButtonDown() || pointer.rightButtonDown()) {
      this.fitMode = false; this.panning = true; this.lastScreen = { x: pointer.x, y: pointer.y }; return;
    }
    if (!insideMap(cell.x, cell.y)) { notify('木墙边界已锁定，请在墙内编辑'); return; }
    this.before = snapshot(); this.lastCell = cell;
    if (mode === 'select') {
      const obj = this.pick(world.x, world.y);
      selectedId = obj?.id ?? null;
      const position = obj && objectGridPosition(obj);
      this.dragOffset = position ? { x: position.x * TILE - world.x, y: position.y * TILE - world.y } : null;
      selectionUI();
    } else if (mode === 'object') {
      if (map.objects.length >= 1500) { notify('最多可放置 1500 个物件', true); return; }
      if (!gridPositionFits(objectKind, cell.x, cell.y)) { notify('这里放不下整个物件，请移到木墙内侧'); return; }
      const obj: MapObject = { id: `object-${crypto.randomUUID()}`, type: objectKind, ...objectAtGrid(objectKind, cell.x, cell.y) };
      map.objects.push(obj); selectedId = obj.id; changed(); selectionUI();
    } else this.paintLine(cell, cell);
    this.refreshCursor();
  }
  private move(pointer: Phaser.Input.Pointer) {
    const { world, cell } = this.point(pointer);
    if (this.panning) {
      const cam = this.cameras.main;
      cam.scrollX -= (pointer.x - this.lastScreen.x) / cam.zoom;
      cam.scrollY -= (pointer.y - this.lastScreen.y) / cam.zoom;
      this.lastScreen = { x: pointer.x, y: pointer.y }; return;
    }
    if (this.before && pointer.isDown) {
      if (mode === 'select' && this.dragOffset) {
        const obj = selected();
        if (obj) {
          const target = clampGridPosition(obj.type, (world.x + this.dragOffset.x) / TILE, (world.y + this.dragOffset.y) / TILE);
          Object.assign(obj, objectAtGrid(obj.type, target.x, target.y));
          changed(); selectionUI();
        }
      } else if ((mode === 'terrain' || mode === 'erase') && this.lastCell) this.paintLine(this.lastCell, cell);
      this.lastCell = cell;
    }
    this.refreshCursor();
  }
  private paintLine(from: { x: number; y: number }, to: { x: number; y: number }) {
    const steps = Math.max(Math.abs(to.x - from.x), Math.abs(to.y - from.y), 1);
    const cells = new Map(map.terrain.map((cell) => [`${cell.x},${cell.y}`, cell]));
    const erased = new Set<string>();
    for (let i = 0; i <= steps; i++) {
      const cx = Math.round(from.x + (to.x - from.x) * i / steps);
      const cy = Math.round(from.y + (to.y - from.y) * i / steps);
      const radius = (brushSize - 1) / 2;
      for (let y = cy - radius; y <= cy + radius; y++) for (let x = cx - radius; x <= cx + radius; x++) {
        if (!insideMap(x, y)) continue;
        const key = `${x},${y}`;
        if (mode === 'erase' || terrain === 'grass') cells.delete(key);
        else cells.set(key, { x, y, type: terrain });
      }
      if (mode === 'erase') {
        const area = new Phaser.Geom.Rectangle((cx - radius) * TILE, (cy - radius) * TILE, brushSize * TILE, brushSize * TILE);
        for (const obj of map.objects) if (Phaser.Geom.Intersects.RectangleToRectangle(area, objectBounds(obj))) erased.add(obj.id);
      }
    }
    map.terrain = [...cells.values()];
    if (erased.size) { map.objects = map.objects.filter((obj) => !erased.has(obj.id)); if (selectedId && erased.has(selectedId)) selectedId = null; }
    changed();
  }
  finishGesture() {
    this.panning = false; this.dragOffset = null; this.lastCell = null;
    const before = this.before; this.before = null;
    if (before) commit(before);
  }
  refreshCursor() {
    if (!this.cursor) return;
    this.cursor.clear();
    const x = Math.floor(this.hover.x / TILE), y = Math.floor(this.hover.y / TILE);
    if (!Number.isFinite(x) || mode === 'pan' || mode === 'select') return;
    const valid = mode === 'object' ? gridPositionFits(objectKind, x, y) : insideMap(x, y);
    const color = valid ? 0xfff3b7 : 0xc56f56;
    this.cursor.lineStyle(2 / this.cameras.main.zoom, color, .95);
    this.cursor.fillStyle(color, .15);
    if (mode === 'object') {
      const bounds = objectBounds({ id: 'preview', type: objectKind, ...objectAtGrid(objectKind, x, y) });
      this.cursor.fillRectShape(bounds).strokeRectShape(bounds);
    } else {
      const radius = (brushSize - 1) / 2;
      this.cursor.fillRect((x - radius) * TILE, (y - radius) * TILE, brushSize * TILE, brushSize * TILE);
      this.cursor.strokeRect((x - radius) * TILE, (y - radius) * TILE, brushSize * TILE, brushSize * TILE);
    }
  }
  private paintThumbnails() {
    const source = this.textures.get('farm').getSourceImage() as HTMLImageElement;
    const drawFrame = (context: CanvasRenderingContext2D, name: string, x: number, y: number) => {
      const standalone = isMachineType(name);
      const frame = this.textures.getFrame(standalone ? name : 'farm', standalone ? undefined : name);
      const image = standalone ? this.textures.get(name).getSourceImage() as HTMLImageElement : source;
      context.drawImage(image, frame.cutX, frame.cutY, frame.cutWidth, frame.cutHeight, x, y, frame.cutWidth, frame.cutHeight);
    };
    document.querySelectorAll<HTMLCanvasElement>('.material canvas').forEach((canvas) => {
      const kind = canvas.dataset.objectThumb as ObjectKind | undefined;
      const assembly = kind && Object.hasOwn(assemblies, kind) ? assemblies[kind as keyof typeof assemblies] : null;
      const width = assembly?.width ?? 32, height = assembly?.height ?? 32;
      const image = documentElement('canvas'); image.width = width; image.height = height;
      const context = image.getContext('2d')!;
      if (assembly) { for (const tile of assembly.tiles) drawFrame(context, tile.name, tile.x, tile.y); }
      else drawFrame(context, canvas.dataset.frame ?? kind!, 0, 0);
      const target = canvas.getContext('2d')!; target.imageSmoothingEnabled = false;
      const scale = Math.min(56 / width, 56 / height);
      target.clearRect(0, 0, 64, 64); target.drawImage(image, (64 - width * scale) / 2, (64 - height * scale) / 2, width * scale, height * scale);
    });
  }
  private miniMap() {
    const cam = this.cameras.main;
    const state = `${cam.scrollX},${cam.scrollY},${cam.zoom},${mapGeneration}`;
    if (state === this.miniState) return;
    this.miniState = state;
    const canvas = $<HTMLCanvasElement>('mini-map'); const ctx = canvas.getContext('2d')!;
    const scale = canvas.width / (map.width * TILE);
    ctx.fillStyle = '#99b57d'; ctx.fillRect(0, 0, canvas.width, canvas.height);
    for (const cell of map.terrain) { ctx.fillStyle = ({ water: '#75aeb2', path: '#e2c794', soil: '#ae8052' })[cell.type]; ctx.fillRect(cell.x * TILE * scale, cell.y * TILE * scale, TILE * scale, TILE * scale); }
    for (const obj of map.objects) {
      ctx.fillStyle = obj.type === 'cottage' ? '#af7051' : obj.type.startsWith('tree') ? '#57794a' : '#85925e';
      ctx.fillRect(obj.x * TILE * scale - 2, obj.y * TILE * scale - 2, obj.type === 'cottage' ? 9 : 4, 4);
    }
    ctx.strokeStyle = '#94744c'; ctx.lineWidth = 4; ctx.strokeRect(2, 2, canvas.width - 4, canvas.height - 4);
    const topLeft = cam.getWorldPoint(0, 0), bottomRight = cam.getWorldPoint(cam.width, cam.height);
    ctx.strokeStyle = '#fcf6dc'; ctx.lineWidth = 2;
    ctx.strokeRect(topLeft.x * scale, topLeft.y * scale, (bottomRight.x - topLeft.x) * scale, (bottomRight.y - topLeft.y) * scale);
  }
  update() {
    if (renderDirty) { this.mapLayer.sync(map); renderDirty = false; }
    this.selection.clear();
    const obj = selected();
    if (obj) {
      this.selection.lineStyle(2 / this.cameras.main.zoom, 0xffefb2, 1);
      this.selection.strokeRectShape(objectBounds(obj));
      this.selection.fillStyle(0xffefb2, .8); this.selection.fillCircle(obj.x * TILE, obj.y * TILE, 3 / this.cameras.main.zoom);
    }
    this.miniMap();
  }
}

const host = $('map-editor');
new Phaser.Game({ type: Phaser.AUTO, parent: host, width: host.clientWidth, height: host.clientHeight, backgroundColor: '#d3dbc3', pixelArt: true,
  render: { antialias: false, roundPixels: true }, scale: { mode: Phaser.Scale.RESIZE }, scene: [EditorScene] });
updateUI();
void load(true);

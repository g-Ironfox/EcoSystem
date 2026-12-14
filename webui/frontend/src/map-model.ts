import catalog from './assets/map-catalog.json';
import defaultMap from './assets/default-map.json';

export { catalog };
export type ObjectKind = keyof typeof catalog;
export type TerrainKind = 'path' | 'water' | 'soil';
export type MapObject = { id: string; type: ObjectKind; x: number; y: number };
export type TerrainCell = { x: number; y: number; type: TerrainKind };
export type MapDocument = {
  version: 1; name: string; width: 72; height: 48; tileSize: 32; borderTiles: 1;
  terrain: TerrainCell[]; objects: MapObject[];
};
export type MapResponse = { map: MapDocument; revision: number; updatedAt: string };
export const DEFAULT_MAP = defaultMap as MapDocument;
export const cloneMap = (map: MapDocument): MapDocument => structuredClone(map);
export const insideMap = (x: number, y: number) => Number.isFinite(x) && Number.isFinite(y) && x >= 1 && y >= 1 && x < 71 && y < 47;

/** Validate imports before rendering them or replacing the user's current draft. */
export function validateMap(input: unknown): MapDocument {
  if (!input || typeof input !== 'object' || Array.isArray(input)) throw new Error('请选择有效的地图 JSON 文件');
  const m = input as Record<string, unknown>;
  const keys = ['version', 'name', 'width', 'height', 'tileSize', 'borderTiles', 'terrain', 'objects'];
  if (Object.keys(m).some((key) => !keys.includes(key))) throw new Error('地图包含不支持的字段');
  if (m.version !== 1 || m.width !== 72 || m.height !== 48 || m.tileSize !== 32 || m.borderTiles !== 1) {
    throw new Error('当前支持 72×48 格、32 像素地块和一格木墙的第 1 版地图');
  }
  if (typeof m.name !== 'string' || !m.name.trim() || m.name.length > 40) throw new Error('地图名称需为 1–40 个字符');
  if (!Array.isArray(m.terrain) || m.terrain.length > 3220 || !Array.isArray(m.objects) || m.objects.length > 1500) {
    throw new Error('地图格式有误，最多支持 3220 块地形和 1500 个物件');
  }
  const cells = new Set<string>();
  for (const cell of m.terrain) {
    if (!cell || typeof cell !== 'object' || Object.keys(cell).some((key) => !['x', 'y', 'type'].includes(key))
      || !Number.isInteger(cell.x) || !Number.isInteger(cell.y) || !insideMap(cell.x, cell.y)
      || !['path', 'water', 'soil'].includes(cell.type)) throw new Error('地形坐标、类型有误，或占用了木墙边界');
    const key = `${cell.x},${cell.y}`;
    if (cells.has(key)) throw new Error('地图中有重复的地形坐标');
    cells.add(key);
  }
  const ids = new Set<string>();
  for (const obj of m.objects) {
    if (!obj || typeof obj !== 'object' || Object.keys(obj).some((key) => !['id', 'type', 'x', 'y'].includes(key))
      || typeof obj.id !== 'string' || !/^[A-Za-z0-9_.-]{1,64}$/.test(obj.id)
      || typeof obj.type !== 'string' || !Object.hasOwn(catalog, obj.type)
      || typeof obj.x !== 'number' || typeof obj.y !== 'number' || !insideMap(obj.x, obj.y)) {
      throw new Error('物件类型、ID 或坐标有误，物件锚点需在木墙内');
    }
    if (ids.has(obj.id)) throw new Error('地图中有重复的物件 ID');
    ids.add(obj.id);
  }
  return cloneMap(m as MapDocument);
}

export async function readMap(roomId: string): Promise<MapResponse> {
  const response = await fetch(`/api/map?room_id=${encodeURIComponent(roomId)}`, { cache: 'no-store' });
  if (!response.ok) throw new Error('地图加载失败，请检查服务后重试');
  const data = await response.json() as MapResponse;
  data.map = validateMap(data.map);
  return data;
}

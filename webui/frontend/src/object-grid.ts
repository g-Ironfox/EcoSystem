import assemblies from './assets/assemblies.json';
import type { MapObject, ObjectKind } from './map-model';

const TILE = 32;

/** Visual origin relative to the renderer's original bottom/center anchor. */
export function objectGeometry(kind: ObjectKind) {
  const assembly = Object.hasOwn(assemblies, kind) ? assemblies[kind as keyof typeof assemblies] : undefined;
  const width = assembly?.width ?? TILE, height = assembly?.height ?? TILE;
  const water = kind === 'lily' || kind === 'ripples';
  return { width, height, offsetX: width / 2, offsetY: assembly ? height - 8 : water ? height / 2 : height,
    columns: Math.ceil(width / TILE), rows: Math.ceil(height / TILE) };
}

export function objectGridPosition(obj: MapObject) {
  const geometry = objectGeometry(obj.type);
  return { x: obj.x - geometry.offsetX / TILE, y: obj.y - geometry.offsetY / TILE };
}

/** Keep saved/game anchors intact while snapping the visual top-left to a tile. */
export function objectAtGrid(kind: ObjectKind, x: number, y: number) {
  const geometry = objectGeometry(kind);
  return { x: x + geometry.offsetX / TILE, y: y + geometry.offsetY / TILE };
}

export function gridPositionFits(kind: ObjectKind, x: number, y: number) {
  const geometry = objectGeometry(kind);
  return Number.isInteger(x) && Number.isInteger(y) && x >= 1 && y >= 1
    && x + geometry.columns <= 71 && y + geometry.rows <= 47;
}

export function clampGridPosition(kind: ObjectKind, x: number, y: number) {
  const geometry = objectGeometry(kind);
  return { x: Math.max(1, Math.min(71 - geometry.columns, Math.round(x))),
    y: Math.max(1, Math.min(47 - geometry.rows, Math.round(y))) };
}

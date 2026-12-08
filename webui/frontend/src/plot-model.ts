import { type MapDocument, type TerrainCell } from './map-model';
import rules from './assets/plot-rules.json';

export type Plot = { x: number; y: number; tilled?: boolean; watered?: boolean; seed?: string; maturesAt?: number };

export type PlotAction = 'hoe' | 'water' | 'seed' | 'harvest';
export type PlotState = 'blocked' | 'untilled' | 'empty' | 'planted' | 'mature';
export type BaseTerrain = keyof typeof rules.terrain;

export function terrainAt(map: MapDocument, x: number, y: number): BaseTerrain {
  return map.terrain.find((cell) => cell.x === x && cell.y === y)?.type ?? 'grass';
}

/** Saved terrain constrains runtime state, including stale plots from older clients. */
export function plotAt(map: MapDocument, plots: ReadonlyMap<string, Plot>, x: number, y: number): Plot {
  const plot = plots.get(`${x},${y}`) ?? { x, y };
  const rule = rules.terrain[terrainAt(map, x, y)];
  if (!rule.cultivable) return { x, y };
  return rule.permanentSoil ? { ...plot, tilled: true } : plot;
}

export function plotState(map: MapDocument, plots: ReadonlyMap<string, Plot>, x: number, y: number, now: number): PlotState {
  if (!rules.terrain[terrainAt(map, x, y)].cultivable) return 'blocked';
  const plot = plotAt(map, plots, x, y);
  if (!plot.tilled) return 'untilled';
  if (!plot.seed) return 'empty';
  return plot.maturesAt !== undefined && now >= plot.maturesAt ? 'mature' : 'planted';
}

/** Client feedback uses the same guards as the server; inventory stays authoritative there. */
export function interactionError(map: MapDocument, plots: ReadonlyMap<string, Plot>, x: number, y: number, action: PlotAction, now: number): string | undefined {
  const state = plotState(map, plots, x, y, now);
  const terrain = rules.terrain[terrainAt(map, x, y)];
  if (state === 'blocked') return 'error' in terrain ? terrain.error : undefined;
  const transition: { next?: string; error?: string; unwateredError?: string } = rules.states[state][action];
  const plot = plotAt(map, plots, x, y);
  return !plot.maturesAt && transition.unwateredError ? transition.unwateredError : transition.error;
}

/** Use one autotile layer so saved and newly hoed soil join without seams. */
export function mapWithPlots(map: MapDocument, plots: ReadonlyMap<string, Plot>): MapDocument {
  const cells = new Map<string, TerrainCell>(map.terrain.map((cell) => [`${cell.x},${cell.y}`, cell]));
  for (const [key, plot] of plots) {
    if (plotAt(map, plots, plot.x, plot.y).tilled) cells.set(key, { x: plot.x, y: plot.y, type: 'soil' });
  }
  return { ...map, terrain: [...cells.values()] };
}

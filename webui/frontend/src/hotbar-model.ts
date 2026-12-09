import type { InventoryState } from './inventory';
import type { PlotAction } from './plot-model';

export type HandSelection = { id: string } | null;
export const ITEM_SLOT_INDICES = [0, 1, 2, 3, 4, 5, 6, 7] as const;
const DEFAULT_ITEMS: (string | null)[] = ['hoe', 'water', 'turnip_seed', 'scythe', 'wheat_seed', null, null, null];

/** Every shortcut references a backpack item type, never a separate tool or quantity. */
export class HotbarModel {
  private items = [...DEFAULT_ITEMS];
  selectedIndex = 0;

  constructor(saved?: unknown) {
    if (!Array.isArray(saved)) return;
    // Upgrade the old five configurable slots while retaining their arrangement.
    if (saved.length === 5) saved = ['hoe', 'water', saved[0], 'scythe', ...saved.slice(1)];
    if (!Array.isArray(saved) || saved.length !== ITEM_SLOT_INDICES.length) return;
    const used = new Set<string>();
    this.items = saved.map(value => {
      if (typeof value !== 'string' || !/^[a-z][a-z0-9_]{0,63}$/.test(value) || used.has(value)) return null;
      used.add(value);
      return value;
    });
  }

  get slots(): HandSelection[] { return this.items.map(id => id ? { id } : null); }
  get selection() { return this.slots[this.selectedIndex]; }
  get savedItems() { return [...this.items]; }
  select(index: number) {
    if (!Number.isInteger(index) || index < 0 || index >= this.items.length) return;
    this.selectedIndex = index;
  }

  assign(itemId: string, index?: number) {
    const existing = this.items.indexOf(itemId);
    const empty = this.items.indexOf(null);
    const position = index ?? (existing >= 0 ? existing : empty >= 0 ? empty : this.selectedIndex);
    if (!Number.isInteger(position) || position < 0 || position >= this.items.length) return;
    if (existing >= 0 && existing !== position) this.items[existing] = this.items[position];
    this.items[position] = itemId;
    this.selectedIndex = position;
  }

  /** Reconcile only authoritative inventory snapshots; missing stock becomes a real empty slot. */
  reconcile(inventory: InventoryState) {
    let changed = false;
    this.items = this.items.map(id => {
      if (id && itemQuantity(inventory, id) < 1) { changed = true; return null; }
      return id;
    });
    return changed;
  }

  clear(index: number) {
    if (Number.isInteger(index) && index >= 0 && index < this.items.length) this.items[index] = null;
  }
}

export function itemQuantity(inventory: InventoryState | undefined, itemId: string) {
  return inventory?.slots.reduce((total, slot) => total + (slot?.itemId === itemId ? slot.quantity : 0), 0) ?? 0;
}

export function plotActionFor(selection: HandSelection, inventory: InventoryState | undefined): PlotAction | undefined {
  return selection ? inventory?.items[selection.id]?.plotAction : undefined;
}

/** Machine inputs must match the hand; the server still validates the entire exchange. */
export function machineInputError(selection: HandSelection, inventory: InventoryState | undefined, input: Record<string, number>): string | undefined {
  const entries = Object.entries(input);
  const name = (id: string) => inventory?.items[id]?.name ?? id;
  if (!entries.some(([id]) => selection?.id === id)) {
    return `先在快捷栏选中${entries.map(([id]) => name(id)).join('或')}`;
  }
  if (entries.some(([id, quantity]) => itemQuantity(inventory, id) < quantity)) return '所需材料数量不足';
  return undefined;
}

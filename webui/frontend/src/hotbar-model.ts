import type { InventoryState } from './inventory';
import type { PlotAction } from './plot-model';

export type ToolId = 'hoe' | 'water' | 'scythe';
export type HandSelection = { kind: 'tool'; id: ToolId } | { kind: 'item'; id: string } | null;
export const ITEM_SLOT_INDICES = [2, 4, 5, 6, 7] as const;
const DEFAULT_ITEMS: (string | null)[] = ['turnip_seed', 'wheat_seed', null, null, null];

/** Shortcuts reference item types, never inventory slot positions or separate quantities. */
export class HotbarModel {
  private items = [...DEFAULT_ITEMS];
  selectedIndex = 0;

  constructor(saved?: unknown) {
    if (!Array.isArray(saved) || saved.length !== ITEM_SLOT_INDICES.length) return;
    const used = new Set<string>();
    this.items = saved.map(value => {
      if (typeof value !== 'string' || !/^[a-z][a-z0-9_]{0,63}$/.test(value) || used.has(value)) return null;
      used.add(value);
      return value;
    });
  }

  get slots(): HandSelection[] {
    return [
      { kind: 'tool', id: 'hoe' }, { kind: 'tool', id: 'water' }, this.itemAt(0),
      { kind: 'tool', id: 'scythe' }, ...this.items.slice(1).map(id => id ? { kind: 'item' as const, id } : null),
    ];
  }

  get selection() { return this.slots[this.selectedIndex]; }
  get savedItems() { return [...this.items]; }
  select(index: number) {
    if (!Number.isInteger(index) || index < 0 || index >= 8) return;
    this.selectedIndex = index;
  }

  assign(itemId: string, index?: number) {
    const existing = this.items.indexOf(itemId);
    const selected = (ITEM_SLOT_INDICES as readonly number[]).indexOf(this.selectedIndex);
    const empty = this.items.indexOf(null);
    const position = index === undefined
      ? existing >= 0 ? existing : empty >= 0 ? empty : selected >= 0 ? selected : this.items.length - 1
      : (ITEM_SLOT_INDICES as readonly number[]).indexOf(index);
    if (position < 0) return;
    if (existing >= 0 && existing !== position) this.items[existing] = this.items[position];
    this.items[position] = itemId;
    this.selectedIndex = ITEM_SLOT_INDICES[position];
  }

  clear(index: number) {
    const position = (ITEM_SLOT_INDICES as readonly number[]).indexOf(index);
    if (position >= 0) this.items[position] = null;
  }

  private itemAt(index: number): HandSelection {
    const id = this.items[index];
    return id ? { kind: 'item', id } : null;
  }
}

export function itemQuantity(inventory: InventoryState | undefined, itemId: string) {
  return inventory?.slots.reduce((total, slot) => total + (slot?.itemId === itemId ? slot.quantity : 0), 0) ?? 0;
}

export function plotActionFor(selection: HandSelection): PlotAction | undefined {
  if (selection?.kind === 'tool') return selection.id === 'scythe' ? 'harvest' : selection.id;
  if (selection?.id === 'turnip_seed' || selection?.id === 'wheat_seed') return 'seed';
  return undefined;
}

/** Machine inputs must match the hand; the server still validates the entire exchange. */
export function machineInputError(selection: HandSelection, inventory: InventoryState | undefined, input: Record<string, number>): string | undefined {
  const entries = Object.entries(input);
  const name = (id: string) => inventory?.items[id]?.name ?? id;
  if (!entries.some(([id]) => selection?.kind === 'item' && selection.id === id)) {
    return `先在快捷栏选中${entries.map(([id]) => name(id)).join('或')}`;
  }
  if (entries.some(([id, quantity]) => itemQuantity(inventory, id) < quantity)) return '所需材料数量不足';
  return undefined;
}

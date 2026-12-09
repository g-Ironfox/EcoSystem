import seedIcon from './assets/icon-seed.png';
import turnipIcon from './assets/icon-turnip.png';
import wheatIcon from './assets/icon-wheat.png';
import wheatSeedIcon from './assets/icon-wheat-seed.png';
import woodIcon from './assets/icon-wood.png';
import stoneIcon from './assets/icon-stone.png';
import strawIcon from './assets/icon-straw.png';
import flourIcon from './assets/icon-flour.png';
import doughIcon from './assets/icon-dough.png';
import breadIcon from './assets/icon-bread.png';

type Item = { name: string; category: string; description: string };
type SeedId = 'turnip_seed' | 'wheat_seed';

export class SeedSelection {
  private current: SeedId = 'turnip_seed';
  private listeners = new Set<(seedId: SeedId) => void>();

  get selected() { return this.current; }

  select(itemId: string) {
    if (itemId !== 'turnip_seed' && itemId !== 'wheat_seed') return;
    this.current = itemId;
    for (const listener of this.listeners) listener(this.current);
  }

  subscribe(listener: (seedId: SeedId) => void) {
    this.listeners.add(listener);
    listener(this.current);
    return () => this.listeners.delete(listener);
  }
}

type Slot = { itemId: string; quantity: number } | null;
export type InventoryState = { capacity: number; stackLimit: number; slots: Slot[]; items: Record<string, Item> };
const ICONS: Record<string, string> = { turnip_seed: seedIcon, turnip: turnipIcon, wheat_seed: wheatSeedIcon, wheat: wheatIcon, wood: woodIcon, stone: stoneIcon, straw: strawIcon, flour: flourIcon, dough: doughIcon, bread: breadIcon };
const CATEGORIES: Record<string, string> = { seeds: '种子', crops: '收获', materials: '材料', food: '食物' };

export class InventoryUI {
  private state: InventoryState | undefined;
  private filter = 'all';
  private selected = -1;
  private dialog = document.querySelector<HTMLDialogElement>('#inventory-dialog')!;
  private grid = document.querySelector<HTMLElement>('#inventory-grid')!;
  private detail = document.querySelector<HTMLElement>('#inventory-detail')!;

  constructor(private sort: () => void, private seedSelection: SeedSelection, private activateSeedTool: () => void, private readOnly = false) {
    document.querySelector('#open-inventory')!.addEventListener('click', () => this.toggle());
    document.querySelector('#close-inventory')!.addEventListener('click', () => this.dialog.close());
    document.querySelector('#sort-inventory')!.addEventListener('click', () => { if (!this.readOnly) this.sort(); });
    document.querySelectorAll<HTMLButtonElement>('[data-inventory-filter]').forEach(button => {
      button.addEventListener('click', () => {
        this.filter = button.dataset.inventoryFilter!;
        this.selected = -1;
        this.render();
      });
    });
    this.dialog.addEventListener('click', event => {
      const bounds = this.dialog.getBoundingClientRect();
      if (event.target === this.dialog && (event.clientX < bounds.left || event.clientX > bounds.right
        || event.clientY < bounds.top || event.clientY > bounds.bottom)) this.dialog.close();
    });
  }

  setReadOnly(readOnly: boolean) {
    this.readOnly = readOnly;
    this.render();
  }

  get isOpen() { return this.dialog.open; }

  toggle() {
    if (this.isOpen) this.dialog.close();
    else this.dialog.showModal();
  }

  update(state: InventoryState) {
    this.state = state;
    this.render();
  }

  private icon(itemId: string) {
    const image = document.createElement('img');
    image.src = ICONS[itemId] ?? turnipIcon;
    image.alt = '';
    return image;
  }

  private render() {
    const state = this.state;
    if (!state) return;
    const used = state.slots.filter(Boolean).length;
    document.querySelector('#inventory-capacity')!.textContent = `${used} / ${state.capacity} 格`;
    document.querySelector('#inventory-status')!.textContent = `已用 ${used} 格 · 空余 ${state.capacity - used} 格 · 每格最多 ${state.stackLimit} 个`;
    const count = document.querySelector<HTMLElement>('#seed-count')!;
    const selectedSeed = this.seedSelection.selected;
    const seeds = state.slots.reduce((total, slot) => total + (slot?.itemId === selectedSeed ? slot.quantity : 0), 0);
    count.textContent = `${state.items[selectedSeed]?.name ?? '种子'} · ${seeds} 个`;
    document.querySelector<HTMLButtonElement>('#sort-inventory')!.toggleAttribute('disabled', this.readOnly);
    const preview = document.querySelector('#inventory-preview')!;
    preview.replaceChildren();
    const totals = new Map<string, number>();
    for (const slot of state.slots) if (slot) totals.set(slot.itemId, (totals.get(slot.itemId) ?? 0) + slot.quantity);
    for (const [itemId, quantity] of totals) {
      const card = document.createElement('div');
      card.className = 'item';
      const icon = document.createElement('span');
      icon.className = 'item-emoji';
      icon.append(this.icon(itemId));
      const text = document.createElement('span');
      const name = document.createElement('b');
      name.textContent = state.items[itemId].name;
      const count = document.createElement('small');
      count.textContent = `${quantity} 个`;
      text.append(name, count);
      card.append(icon, text);
      preview.append(card);
    }
    if (!totals.size) preview.textContent = '背包空空的，去田里收获一些作物吧。';
    document.querySelectorAll<HTMLButtonElement>('[data-inventory-filter]').forEach(button => {
      button.setAttribute('aria-pressed', String(button.dataset.inventoryFilter === this.filter));
    });
    const focusedSlot = this.grid.contains(document.activeElement)
      ? (document.activeElement as HTMLElement).dataset.slot : undefined;
    this.grid.replaceChildren();
    let visible = 0;
    state.slots.forEach((slot, index) => {
      if (slot && this.filter !== 'all' && state.items[slot.itemId].category !== this.filter) return;
      if (!slot && this.filter !== 'all') return;
      visible++;
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'inventory-slot';
      button.dataset.slot = String(index);
      button.setAttribute('aria-pressed', String(index === this.selected));
      if (slot) {
        const item = state.items[slot.itemId];
        button.setAttribute('aria-label', `${item.name}，${slot.quantity} 个，第 ${index + 1} 格`);
        button.title = `${item.name} × ${slot.quantity}`;
        const count = document.createElement('span');
        count.className = 'slot-count';
        count.textContent = String(slot.quantity);
        button.append(this.icon(slot.itemId), count);
        button.addEventListener('click', () => { this.selected = index; this.render(); });
      } else {
        button.classList.add('empty');
        button.setAttribute('aria-label', `第 ${index + 1} 格，空格`);
        button.disabled = true;
      }
      this.grid.append(button);
    });
    if (!visible) {
      const empty = document.createElement('p');
      empty.className = 'inventory-empty';
      empty.textContent = '还没有这类物品，去农场逛逛吧。';
      this.grid.append(empty);
    }
    if (focusedSlot !== undefined) this.grid.querySelector<HTMLButtonElement>(`[data-slot="${focusedSlot}"]`)?.focus();
    this.detail.replaceChildren();
    const slot = state.slots[this.selected];
    if (!slot) {
      this.detail.textContent = '选择一件物品，查看它的用途。';
      return;
    }
    const item = state.items[slot.itemId];
    const name = document.createElement('strong');
    name.textContent = item.name;
    const meta = document.createElement('small');
    meta.textContent = `${CATEGORIES[item.category]} · ${slot.quantity} / ${state.stackLimit}`;
    const description = document.createElement('p');
    description.textContent = item.description;
    this.detail.append(this.icon(slot.itemId), name, meta, description);
    if (item.category === 'seeds' && !this.readOnly) {
      const equip = document.createElement('button');
      equip.type = 'button';
      equip.className = 'backpack-button';
      equip.textContent = '选择种子去播种';
      equip.addEventListener('click', () => {
        const count = this.state!.slots.reduce((total, entry) => total + (entry?.itemId === slot.itemId ? entry.quantity : 0), 0);
        this.seedSelection.select(slot.itemId);
        document.querySelector<HTMLElement>('#seed-count')!.textContent = `${item.name} · ${count} 个`;
        this.activateSeedTool();
        this.dialog.close();
      });
      this.detail.append(equip);
    }
  }
}

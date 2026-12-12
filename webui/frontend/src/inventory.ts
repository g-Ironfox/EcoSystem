import { ITEM_ICONS } from './item-assets';
import type { PlotAction } from './plot-model';
import type { Hotbar } from './hotbar';

export type Item = { name: string; category: string; description: string; plotAction?: PlotAction; hint?: string; edible?: boolean };
type Slot = { itemId: string; quantity: number } | null;
export type StorageState = { capacity: number; stackLimit: number; slots: Slot[]; items: Record<string, Item> };
export type InventoryState = { pendingStarterItems?: string[]; satiety: number; lifeState?: string; capacity: number; stackLimit: number; slots: Slot[]; items: Record<string, Item>; storage?: StorageState };
const CATEGORIES: Record<string, string> = { tools: '工具', seeds: '种子', crops: '收获', materials: '材料', food: '食物' };

export class InventoryUI {
  private state: InventoryState | undefined;
  private filter = 'all';
  private selected = -1;
  private dialog = document.querySelector<HTMLDialogElement>('#inventory-dialog')!;
  private grid = document.querySelector<HTMLElement>('#inventory-grid')!;
  private detail = document.querySelector<HTMLElement>('#inventory-detail')!;

  constructor(private sort: () => void, private hotbar: Hotbar, private onOpen: () => void, private readOnly = false, private eat: (itemId: string) => void = () => {}) {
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

  setReadOnly(readOnly: boolean) { this.readOnly = readOnly; this.render(); }
  get isOpen() { return this.dialog.open; }

  toggle() {
    if (this.isOpen) this.dialog.close();
    else { this.onOpen(); this.render(); this.dialog.showModal(); }
  }

  openFood() {
    this.filter = 'food';
    this.selected = this.state?.slots.findIndex(slot => slot && this.state?.items[slot.itemId]?.edible) ?? -1;
    if (!this.isOpen) this.onOpen();
    this.render();
    if (!this.isOpen) this.dialog.showModal();
  }

  update(state: InventoryState) {
    // Sorting or a server update must not silently select a different type of item.
    const selectedId = this.state?.slots[this.selected]?.itemId;
    this.state = state;
    if (selectedId && state.slots[this.selected]?.itemId !== selectedId) this.selected = state.slots.findIndex(slot => slot?.itemId === selectedId);
    this.render();
  }

  private icon(itemId: string) {
    const image = document.createElement('img');
    image.src = ITEM_ICONS[itemId] ?? ITEM_ICONS.turnip;
    image.alt = '';
    return image;
  }

  private render() {
    const dead = this.state?.lifeState === 'dead';
    document.querySelector('#inventory-title')!.textContent = dead ? '角色已死亡 · 背包只读' : this.readOnly ? '目标背包 · 只读' : '我的背包';
    document.querySelector('#inventory-note')!.textContent = dead ? '背包已保留 · 请在用户管理控制台复活角色' : this.readOnly ? '物品随目标角色实时同步 · 仅可查看' : '物品随你的用户 ID 保存';
    if (!this.state) this.detail.textContent = this.readOnly ? '选择物品查看名称、数量和用途。' : '选择物品查看用途，放入底部快捷栏即可拿在手上。';
    const state = this.state;
    if (!state) return;
    const used = state.slots.filter(Boolean).length;
    document.querySelector('#inventory-capacity')!.textContent = `${used} / ${state.capacity} 格`;
    document.querySelector('#inventory-status')!.textContent = `${dead ? '已死亡 · ' : ''}饱腹感 ${state.satiety} / 100 · 已用 ${used} 格 · 空余 ${state.capacity - used} 格`;
    if (state.pendingStarterItems?.length) document.querySelector('#inventory-status')!.textContent += ` · 请空出 ${state.pendingStarterItems.length} 格，领取旧存档农具`;
    document.querySelector<HTMLButtonElement>('#sort-inventory')!.disabled = this.readOnly;
    document.querySelectorAll<HTMLButtonElement>('[data-inventory-filter]').forEach(button => {
      button.setAttribute('aria-pressed', String(button.dataset.inventoryFilter === this.filter));
    });
    const focusedSlot = this.grid.contains(document.activeElement) ? (document.activeElement as HTMLElement).dataset.slot : undefined;
    this.grid.replaceChildren();
    let visible = 0;
    state.slots.forEach((slot, index) => {
      if (this.filter !== 'all' && (!slot || state.items[slot.itemId].category !== this.filter)) return;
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
      const empty = document.createElement('p'); empty.className = 'inventory-empty';
      empty.textContent = '还没有这类物品，去农场逛逛吧。'; this.grid.append(empty);
    }
    if (focusedSlot !== undefined) this.grid.querySelector<HTMLButtonElement>(`[data-slot="${focusedSlot}"]`)?.focus();
    this.detail.replaceChildren();
    const slot = state.slots[this.selected];
    if (!slot) { this.detail.textContent = this.readOnly ? '选择物品查看名称、数量和用途。' : '选择物品查看用途，放入底部快捷栏即可拿在手上。'; return; }
    const item = state.items[slot.itemId];
    const name = document.createElement('strong'); name.textContent = item.name;
    const meta = document.createElement('small'); meta.textContent = `${CATEGORIES[item.category] ?? item.category} · ${slot.quantity} / ${state.stackLimit}`;
    const description = document.createElement('p'); description.textContent = item.description;
    this.detail.append(this.icon(slot.itemId), name, meta, description);
    if (this.readOnly) return;
    const equip = document.createElement('button'); equip.type = 'button'; equip.className = 'backpack-button';
    equip.textContent = '拿在手上 · 放入快捷栏';
    const place = (index?: number) => { this.hotbar.equipItem(slot.itemId, index); this.dialog.close(); };
    equip.addEventListener('click', () => place());
    const label = document.createElement('p'); label.textContent = '也可以指定栏位；已放入的物品会交换位置：';
    const targets = document.createElement('div'); targets.className = 'hotbar-targets';
    for (const index of this.hotbar.itemSlots) {
      const button = document.createElement('button'); button.type = 'button';
      const current = this.hotbar.slots[index];
      button.textContent = `${index + 1} · ${current ? this.hotbar.name(current) : '空槽'}`;
      button.setAttribute('aria-label', `将${item.name}放入快捷栏第 ${index + 1} 格`);
      button.addEventListener('click', () => place(index));
      targets.append(button);
    }
    this.detail.append(equip, label, targets);
    if (item.edible) {
      const eat = document.createElement('button'); eat.type = 'button'; eat.className = 'backpack-button eat-food-button';
      eat.textContent = state.satiety >= 95 ? '现在还饱，留着稍后吃' : `吃一个${item.name}`;
      eat.disabled = state.satiety >= 95;
      eat.addEventListener('click', () => this.eat(slot.itemId));
      this.detail.append(eat);
    }
    const boundIndex = this.hotbar.slots.findIndex(current => current?.id === slot.itemId);
    if (boundIndex >= 0) {
      const clear = document.createElement('button'); clear.type = 'button'; clear.className = 'text-button';
      clear.textContent = '移出快捷栏';
      clear.addEventListener('click', () => { this.hotbar.clear(boundIndex); this.render(); });
      this.detail.append(clear);
    }
  }
}

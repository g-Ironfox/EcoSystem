import type { InventoryState } from './inventory';
import { ITEM_ICONS } from './item-assets';
import { HotbarModel, ITEM_SLOT_INDICES, itemQuantity, type HandSelection } from './hotbar-model';

export class Hotbar {
  private root = document.querySelector<HTMLElement>('#hotbar')!;
  private model = new HotbarModel();
  private inventory?: InventoryState;
  private userId = '';
  private readOnly = false;
  private buttons: HTMLButtonElement[] = [];
  private label = document.createElement('strong');
  private hint = document.createElement('span');

  constructor(private onChange: () => void, openInventory: () => void) {
    const context = document.createElement('div');
    context.className = 'hotbar-context';
    context.append(this.label, this.hint);
    const slots = document.createElement('div');
    slots.className = 'hotbar-slots';
    slots.setAttribute('role', 'group');
    slots.setAttribute('aria-label', '选择手持物品');
    for (let i = 0; i < 8; i++) {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'hotbar-slot';
      button.dataset.hotbarSlot = String(i);
      button.addEventListener('click', () => this.select(i));
      button.addEventListener('contextmenu', event => { event.preventDefault(); this.clear(i); });
      slots.append(button);
      this.buttons.push(button);
    }
    const backpack = document.createElement('button');
    backpack.type = 'button';
    backpack.className = 'hotbar-backpack';
    backpack.setAttribute('aria-label', '打开背包，B');
    backpack.setAttribute('aria-haspopup', 'dialog');
    backpack.innerHTML = '<span aria-hidden="true">▦</span><small>背包</small><kbd>B</kbd>';
    backpack.addEventListener('click', openInventory);
    slots.append(backpack);
    const heading = document.createElement('div');
    heading.className = 'hotbar-heading';
    heading.append(context);
    this.root.append(heading, slots);
    this.render();
  }

  get selection(): HandSelection { return this.model.selection; }
  get slots() { return this.model.slots; }
  get state() { return this.inventory; }
  get itemSlots() { return ITEM_SLOT_INDICES; }
  get currentIndex() { return this.model.selectedIndex; }

  setUser(userId: string) {
    if (userId === this.userId) return;
    this.userId = userId;
    let saved: unknown;
    try { saved = JSON.parse(localStorage.getItem(`little-acre-hotbar-v3:${userId}`) ?? localStorage.getItem(`little-acre-hotbar-v2:${userId}`) ?? 'null'); } catch { /* Storage may be unavailable. */ }
    this.model = new HotbarModel(saved);
    this.onChange();
    this.render();
  }

  select(index: number) {
    if (this.readOnly) return;
    this.model.select(index);
    this.onChange();
    this.render();
    this.buttons[this.model.selectedIndex]?.focus({ preventScroll: true });
  }

  equipItem(itemId: string, index?: number) {
    if (this.readOnly || !this.inventory?.items[itemId] || itemQuantity(this.inventory, itemId) < 1) return;
    this.model.assign(itemId, index);
    this.save();
    this.onChange();
    this.render();
  }

  clear(index: number) {
    if (this.readOnly) return;
    this.model.clear(index);
    this.save();
    this.onChange();
    this.render();
  }

  update(inventory: InventoryState) {
    this.inventory = inventory;
    if (this.model.reconcile(inventory)) this.save();
    this.render();
  }
  setReadOnly(readOnly: boolean) { this.readOnly = readOnly; this.render(); }

  name(selection: HandSelection): string {
    return !selection ? '空手' : this.inventory?.items[selection.id]?.name ?? '物品';
  }

  private save() {
    try { localStorage.setItem(`little-acre-hotbar-v3:${this.userId}`, JSON.stringify(this.model.savedItems)); } catch { /* Still usable for this session. */ }
  }

  private render() {
    this.model.slots.forEach((selection, index) => {
      const button = this.buttons[index];
      const name = this.name(selection);
      const count = selection ? itemQuantity(this.inventory, selection.id) : undefined;
      button.disabled = this.readOnly;
      button.classList.toggle('selected', index === this.model.selectedIndex);
      button.classList.toggle('unavailable', count === 0);
      button.classList.toggle('empty', !selection);
      button.setAttribute('aria-pressed', String(index === this.model.selectedIndex));
      button.setAttribute('aria-label', `第 ${index + 1} 格，${name}${count === undefined ? '' : `，${count} 个`}`);
      button.title = `${index + 1} · ${name}${count === undefined ? '' : ` × ${count}`}`;
      button.replaceChildren();
      const key = document.createElement('kbd');
      key.textContent = String(index + 1);
      button.append(key);
      const url = selection ? ITEM_ICONS[selection.id] : undefined;
      if (url) { const image = document.createElement('img'); image.src = url; image.alt = ''; button.append(image); }
      else { const placeholder = document.createElement('span'); placeholder.className = 'hotbar-placeholder'; placeholder.textContent = '+'; button.append(placeholder); }
      if (count !== undefined) { const badge = document.createElement('span'); badge.className = 'hotbar-count'; badge.textContent = String(count); button.append(badge); }
      const text = document.createElement('small'); text.textContent = selection ? name : '空槽'; button.append(text);
    });
    const hand = this.selection;
    this.label.textContent = this.name(hand);
    this.hint.textContent = !hand ? '按 B 从背包配置快捷栏'
      : this.inventory?.items[hand.id]?.hint ? this.inventory.items[hand.id].hint!
      : ['wheat', 'flour', 'dough'].includes(hand.id) ? '靠近对应机器，长按机器或按住空格加工'
      : '材料暂存于背包 · 当前暂无可用交互';
  }
}

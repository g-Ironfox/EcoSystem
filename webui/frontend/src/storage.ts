import { ITEM_ICONS } from './item-assets';
import type { InventoryState, StorageState } from './inventory';

type Direction = 'deposit' | 'withdraw' | 'deposit_all';
export type StackTransfer = { item_id: string; slot_index: number; quantity: number };

export class StorageUI {
  private dialog = document.querySelector<HTMLDialogElement>('#storage-dialog')!;
  private inventoryGrid = document.querySelector<HTMLElement>('#storage-inventory-grid')!;
  private storageGrid = document.querySelector<HTMLElement>('#storage-grid')!;
  private status = document.querySelector<HTMLElement>('#storage-status')!;
  private inventory?: InventoryState;
  private readOnly = false;
  private selectedStorageId = '';
  private storageReady = false;

  constructor(private transfer: (direction: Direction, stack?: StackTransfer) => void) {
    document.querySelector('#close-storage')!.addEventListener('click', () => this.dialog.close());
    this.dialog.addEventListener('click', event => {
      const bounds = this.dialog.getBoundingClientRect();
      if (event.target === this.dialog && (event.clientX < bounds.left || event.clientX > bounds.right
        || event.clientY < bounds.top || event.clientY > bounds.bottom)) this.dialog.close();
    });
    document.querySelector('#deposit-all')!.addEventListener('click', () => {
      if (!this.readOnly) this.transfer('deposit_all');
    });
  }

  get isOpen() { return this.dialog.open; }
  get storageId() { return this.selectedStorageId; }
  setReadOnly(readOnly: boolean) { this.readOnly = readOnly; this.render(); }
  update(inventory: InventoryState, storageId?: string) {
    const useStorage = !this.selectedStorageId || !storageId || storageId === this.selectedStorageId;
    this.inventory = useStorage || !this.inventory ? inventory : { ...inventory, storage: this.inventory.storage };
    if (useStorage) this.storageReady = true;
    this.render();
  }
  updateStorage(storage: StorageState, storageId?: string) {
    if (this.inventory && (!storageId || storageId === this.selectedStorageId)) {
      this.inventory = { ...this.inventory, storage };
      this.storageReady = true;
      this.render();
    }
  }
  open(storageId = '') {
    this.selectedStorageId = storageId;
    this.storageReady = false;
    this.render();
    if (!this.dialog.open) this.dialog.showModal();
  }

  private icon(itemId: string) {
    const image = document.createElement('img');
    image.src = ITEM_ICONS[itemId] ?? ITEM_ICONS.turnip;
    image.alt = '';
    return image;
  }

  private renderSlot(root: HTMLElement, slot: { itemId: string; quantity: number } | null,
                    state: InventoryState | StorageState, direction: Direction, index: number) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'storage-slot';
    if (!slot) {
      button.classList.add('empty');
      button.disabled = true;
      button.setAttribute('aria-label', '空格');
      root.append(button);
      return;
    }
    const item = state.items[slot.itemId];
    button.disabled = this.readOnly;
    button.title = `${direction === 'deposit' ? '存入' : '取出'}这一格：${item.name} × ${slot.quantity}`;
    button.setAttribute('aria-label', `${item.name}，${slot.quantity} 个`);
    const count = document.createElement('span');
    count.className = 'slot-count';
    count.textContent = String(slot.quantity);
    button.append(this.icon(slot.itemId), count);
    button.addEventListener('click', () => {
      if (!this.readOnly) this.transfer(direction, { item_id: slot.itemId, slot_index: index, quantity: slot.quantity });
    });
    root.append(button);
  }

  private renderGrid(root: HTMLElement, slots: ({ itemId: string; quantity: number } | null)[],
                     state: InventoryState | StorageState, direction: Direction) {
    root.replaceChildren();
    slots.forEach((slot, index) => this.renderSlot(root, slot, state, direction, index));
  }

  private render() {
    const inventory = this.inventory;
    if (!inventory) return;
    const used = inventory.slots.filter(Boolean).length;
    this.renderGrid(this.inventoryGrid, inventory.slots, inventory, 'deposit');
    const deposit = document.querySelector<HTMLButtonElement>('#deposit-all');
    if (!this.storageReady || !inventory.storage) {
      this.status.textContent = '正在读取箱子…';
      this.storageGrid.replaceChildren();
      if (deposit) deposit.disabled = true;
      return;
    }
    const storage = inventory.storage;
    const stored = storage.slots.filter(Boolean).length;
    this.status.textContent = `背包 ${used} / ${inventory.capacity} 格 · 箱子 ${stored} / ${storage.capacity} 格`;
    this.renderGrid(this.storageGrid, storage.slots, storage, 'withdraw');
    if (deposit) deposit.disabled = this.readOnly || !inventory.slots.some(slot => slot && ['crops', 'materials'].includes(inventory.items[slot.itemId]?.category));
  }
}

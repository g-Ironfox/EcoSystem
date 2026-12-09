import { isMachineType } from './machine-interaction';
import Phaser from 'phaser';
import assemblies from './assets/assemblies.json';
import { type MapDocument, type MapObject, type ObjectKind } from './map-model';

import { objectGeometry, objectGridPosition } from './object-grid';

const TILE = 32;
type AssemblyKind = keyof typeof assemblies;
const isAssembly = (kind: ObjectKind): kind is AssemblyKind => Object.hasOwn(assemblies, kind);

export function objectBounds(obj: MapObject): Phaser.Geom.Rectangle {
  const geometry = objectGeometry(obj.type), position = objectGridPosition(obj);
  return new Phaser.Geom.Rectangle(position.x * TILE, position.y * TILE, geometry.width, geometry.height);
}

/** The game and editor share terrain autotiles, prop anchors and corner caps. */
export class MapRenderer {
  private terrain = new Map<string, Phaser.GameObjects.Image>();
  private objects = new Map<string, { type: ObjectKind; actor: Phaser.GameObjects.Image | Phaser.GameObjects.Container }>();
  private fixed: Phaser.GameObjects.GameObject[] = [];

  constructor(private scene: Phaser.Scene, map: MapDocument, padding = 8) {
    const hash = (x: number, y: number) => Math.abs((x * 374761393 + y * 668265263) ^ ((x + y) * 1274126177));
    for (let y = -padding; y < map.height + padding; y++) {
      for (let x = -padding; x < map.width + padding; x++) {
        this.fixed.push(scene.add.image(x * TILE, y * TILE, 'farm', 'grass-' + hash(x, y) % 8).setOrigin(0).setDepth(-10));
      }
    }
    for (let y = 1; y < map.height - 1; y++) {
      for (const x of [0, map.width - 1]) {
        this.fixed.push(scene.add.image(x * TILE, (y + 1) * TILE, 'wood-wall', 2)
          .setOrigin(0, 1).setCrop(0, 16, TILE, y === map.height - 2 ? 16 : TILE).setDepth((y + 1) * TILE));
      }
    }
    for (let x = 0; x < map.width; x++) {
      for (const y of [0, map.height - 1]) {
        const frame = x === 0 ? (y === 0 ? 3 : 5) : x === map.width - 1 ? (y === 0 ? 4 : 6) : x % 2;
        this.fixed.push(scene.add.image(x * TILE, (y + 1) * TILE, 'wood-wall', frame).setOrigin(0, 1).setDepth((y + 1) * TILE + 1));
      }
    }
    this.sync(map);
  }

  sync(map: MapDocument) {
    const cells = new Map(map.terrain.map((cell) => [`${cell.x},${cell.y}`, cell.type]));
    for (const [key, actor] of this.terrain) {
      if (!cells.has(key)) { actor.destroy(); this.terrain.delete(key); }
    }
    for (const cell of map.terrain) {
      const { x, y, type } = cell;
      const mask = Number(cells.get(`${x},${y - 1}`) === type) + Number(cells.get(`${x + 1},${y}`) === type) * 2
        + Number(cells.get(`${x},${y + 1}`) === type) * 4 + Number(cells.get(`${x - 1},${y}`) === type) * 8;
      const key = `${x},${y}`;
      const frame = `${type}-${mask}`;
      const existing = this.terrain.get(key);
      if (existing) { if (existing.frame.name !== frame) existing.setFrame(frame); }
      else this.terrain.set(key, this.scene.add.image(x * TILE, y * TILE, 'farm', frame).setOrigin(0).setDepth(-5));
    }
    const ids = new Set(map.objects.map((obj) => obj.id));
    for (const [id, entry] of this.objects) {
      if (!ids.has(id)) { this.scene.tweens.killTweensOf(entry.actor); entry.actor.destroy(); this.objects.delete(id); }
    }
    for (const obj of map.objects) {
      let entry = this.objects.get(obj.id);
      if (entry && entry.type !== obj.type) {
        this.scene.tweens.killTweensOf(entry.actor); entry.actor.destroy(); this.objects.delete(obj.id); entry = undefined;
      }
      const water = obj.type === 'lily' || obj.type === 'ripples';
      const depth = water ? -2 : obj.y * TILE;
      if (entry) {
        if (entry.actor.getData('mapX') !== obj.x || entry.actor.getData('mapY') !== obj.y) {
          this.scene.tweens.killTweensOf(entry.actor);
          entry.actor.setPosition(obj.x * TILE, obj.y * TILE);
          entry.actor.setData({ mapX: obj.x, mapY: obj.y });
        }
        entry.actor.setDepth(depth);
        continue;
      }
      let actor: Phaser.GameObjects.Container | Phaser.GameObjects.Image;
      if (isAssembly(obj.type)) {
        const data = assemblies[obj.type];
        actor = this.scene.add.container(obj.x * TILE, obj.y * TILE);
        for (const tile of data.tiles) actor.add(this.scene.add.image(tile.x - data.width / 2, tile.y - data.height + 8, 'farm', tile.name).setOrigin(0));
      } else {
        actor = this.scene.add.image(obj.x * TILE, obj.y * TILE, isMachineType(obj.type) ? obj.type : 'farm', isMachineType(obj.type) ? undefined : obj.type).setOrigin(.5, water ? .5 : 1);
      }
      actor.setDepth(depth).setData({ mapX: obj.x, mapY: obj.y });
      this.objects.set(obj.id, { type: obj.type, actor });
      if (obj.type === 'ripples') this.scene.tweens.add({ targets: actor, alpha: .35, x: actor.x + 3, duration: 2400, yoyo: true, repeat: -1 });
    }
  }

  destroy() {
    for (const entry of this.objects.values()) { this.scene.tweens.killTweensOf(entry.actor); entry.actor.destroy(); }
    for (const actor of this.terrain.values()) actor.destroy();
    for (const actor of this.fixed) actor.destroy();
    this.objects.clear(); this.terrain.clear(); this.fixed = [];
  }
}

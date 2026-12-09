import seed from './assets/icon-seed.png';
import turnip from './assets/icon-turnip.png';
import wheat from './assets/icon-wheat.png';
import wheatSeed from './assets/icon-wheat-seed.png';
import wood from './assets/icon-wood.png';
import stone from './assets/icon-stone.png';
import straw from './assets/icon-straw.png';
import flour from './assets/icon-flour.png';
import dough from './assets/icon-dough.png';
import bread from './assets/icon-bread.png';
import hoe from './assets/icon-hoe.png';
import water from './assets/icon-water.png';
import scythe from './assets/icon-scythe.svg';

export const ITEM_ICONS: Record<string, string> = { turnip_seed: seed, turnip, wheat_seed: wheatSeed, wheat, wood, stone, straw, flour, dough, bread };
export const TOOLS = {
  hoe: { name: '锄头', icon: hoe, hint: '点击地块或按空格开垦' },
  water: { name: '水壶', icon: water, hint: '点击地块或按空格浇水' },
  scythe: { name: '镰刀', icon: scythe, hint: '点击成熟作物或按空格，用镰刀收获' },
};

import thresher from './assets/thresher.png';
import stoneMill from './assets/stone-mill.png';
import prepBoard from './assets/prep-board.png';
import oven from './assets/oven.png';
import type { MachineType } from './machine-interaction';

export const machineTextures: Record<MachineType, string> = {
  thresher, 'stone-mill': stoneMill, 'prep-board': prepBoard, oven,
};

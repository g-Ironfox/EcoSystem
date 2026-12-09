import rules from './assets/thresher-rules.json';
type MachineDefinition = { name: string; durationMs: number; input: Record<string, number>; output: Record<string, number> };
export const machineDefinitions = { thresher: rules.thresher, 'stone-mill': rules['stone-mill'], 'prep-board': rules['prep-board'], oven: rules.oven } satisfies Record<string, MachineDefinition>;
import type { MapDocument, MapObject } from './map-model';

export type HoldSource = 'keyboard' | 'pointer';
export type MachineType = keyof typeof machineDefinitions;
export function isMachineType(type: string): type is MachineType { return Object.hasOwn(machineDefinitions, type); }
export type MachineEvent = { jobId: string; machineId: string; actorId?: string; actorName?: string; machineType?: MachineType; state: 'working' | 'complete' | 'cancelled' | 'error'; elapsedMs?: number; durationMs?: number; message?: string };
export type MachineSnapshot = MachineEvent & { receivedAt: number };
type ActiveJob = { id: string; machine: MapObject; source: HoldSource; elapsed: number; duration: number; acknowledgedAt?: number; sentAt: number; startedAt: number };

export function nearestMachine(map: MapDocument, x: number, y: number) {
  return (map.objects ?? []).filter(obj => isMachineType(obj.type))
    .map(machine => ({ machine, distance: Math.hypot(x - machine.x * 32, y - (machine.y * 32 - 16)) }))
    .filter(entry => entry.distance <= rules.rangePixels).sort((a, b) => a.distance - b.distance)[0]?.machine;
}

export const nearestThresher = nearestMachine;

export function machineAtPoint(map: MapDocument, x: number, y: number) {
  return (map.objects ?? []).find(obj => (isMachineType(obj.type)) && x >= obj.x * 32 - 16
    && x < obj.x * 32 + 16 && y >= obj.y * 32 - 32 && y < obj.y * 32);
}

export const thresherAtPoint = machineAtPoint;

/** Only server acknowledgements can finish a batch; local interpolation stops below 100%. */
export class MachineInteraction {
  job?: ActiveJob;
  completion?: { machine: MapObject; until: number };

  constructor(private send: (message: object) => void, private notify: (message: string) => void) {}

  start(machine: MapObject, source: HoldSource, now: number, id = crypto.randomUUID()) {
    if (this.job) return;
    this.completion = undefined;
    this.job = { id, machine: { ...machine }, source, elapsed: 0, duration: machineDefinitions[machine.type as MachineType].durationMs, sentAt: now, startedAt: now };
    this.send({ type: 'machine', action: 'start', machine_id: machine.id, job_id: id });
  }

  cancel(source?: HoldSource, send = true) {
    if (!this.job || (source && source !== this.job.source)) return;
    const job = this.job;
    this.job = undefined;
    if (send) this.send({ type: 'machine', action: 'cancel', machine_id: job.machine.id, job_id: job.id });
  }

  receive(event: MachineEvent, now: number) {
    const job = this.job;
    if (!job || event.jobId !== job.id || event.machineId !== job.machine.id) return;
    if (event.state === 'working') {
      job.elapsed = event.elapsedMs ?? 0;
      job.duration = event.durationMs ?? machineDefinitions[job.machine.type as MachineType].durationMs;
      job.acknowledgedAt = now;
      return;
    }
    this.job = undefined;
    if (event.state === 'complete') this.completion = { machine: job.machine, until: now + 1400 };
    if (event.message) this.notify(event.message);
  }

  tick(now: number) {
    if (this.completion && now >= this.completion.until) this.completion = undefined;
    const job = this.job;
    if (!job) return;
    if (now - (job.acknowledgedAt ?? job.startedAt) > rules.holdTimeoutMs + 1000) {
      this.cancel();
      this.notify('操作连接已中断，请重新按住交互');
      return;
    }
    if (now - job.sentAt >= rules.heartbeatMs) {
      this.send({ type: 'machine', action: 'hold', machine_id: job.machine.id, job_id: job.id });
      job.sentAt = now;
    }
  }

  progress(now: number) {
    const job = this.job;
    if (!job) return this.completion ? 1 : 0;
    if (job.acknowledgedAt === undefined) return 0;
    return Math.min(.995, (job.elapsed + Math.min(rules.heartbeatMs, now - job.acknowledgedAt)) / job.duration);
  }
}

export class MachinePanel {
  private progress: HTMLProgressElement;
  private percent: HTMLElement;
  private hint: HTMLElement;
  private label: HTMLElement;
  private recipe: HTMLElement;
  private portrait: HTMLImageElement;

  constructor(private root: HTMLElement, private portraits: Record<MachineType, string>) {
    this.progress = root.querySelector('progress')!;
    this.percent = root.querySelector('[data-machine-percent]')!;
    this.hint = root.querySelector('[data-machine-hint]')!;
    this.label = root.querySelector('[data-machine-label]')!;
    this.recipe = root.querySelector('[data-machine-recipe]')!;
    this.portrait = root.querySelector<HTMLImageElement>('.machine-portrait')!;
  }

  private itemName(id: string) { return ({wheat:'小麦', wheat_seed:'小麦种子', straw:'麦秆', flour:'面粉', dough:'面团', bread:'面包'} as Record<string,string>)[id] ?? id; }

  render(machine: MapObject | undefined, interaction: MachineInteraction, machineState: MachineSnapshot | undefined,
         now: number, visible: boolean, inputHint?: string) {
    const localJob = interaction.job && (!machine || interaction.job.machine.id === machine.id) ? interaction.job : undefined;
    const remoteJob = machineState?.state === 'working' && machineState.machineId === machine?.id ? machineState : undefined;
    this.root.hidden = !visible || !(machine || localJob || interaction.completion);
    if (this.root.hidden) return;
    const type = (localJob?.machine.type ?? remoteJob?.machineType ?? interaction.completion?.machine.type ?? machine?.type ?? 'thresher') as MachineType;
    const definition = machineDefinitions[type];
    const finished = Boolean(interaction.completion);
    const working = Boolean(localJob || remoteJob);
    const duration = remoteJob?.durationMs ?? localJob?.duration ?? definition.durationMs;
    const baseProgress = localJob ? interaction.progress(now)
      : remoteJob ? Math.min(1, ((remoteJob.elapsedMs ?? 0) + Math.min(500, now - remoteJob.receivedAt)) / duration)
      : finished ? 1 : 0;
    const progress = Math.min(working ? .995 : 1, baseProgress);
    this.progress.value = progress * 100;
    this.percent.textContent = `${Math.floor(progress * 100)}%`;
    this.root.classList.toggle('working', working);
    this.root.classList.toggle('complete', finished);
    const name = definition.name;
    this.label.textContent = finished ? `${name}完成` : working ? `${remoteJob?.actorName ?? (localJob ? '你' : '角色')}正在使用${name}` : name;
    this.recipe.textContent = `${Object.entries(definition.input).map(([id, n]) => `${this.itemName(id)} ×${n}`).join(' ＋ ')}　→　${Object.entries(definition.output).map(([id, n]) => `${this.itemName(id)} ×${n}`).join(' ＋ ')}`;
    this.portrait.src = this.portraits[type];
    this.hint.textContent = finished ? '产物已放入背包 · 松开后可再次操作'
      : localJob ? '继续按住 · 松开或移动会中断'
      : remoteJob ? '机器正在工作'
      : inputHint ?? `按住空格或长按机器 ${duration / 1000} 秒 · 满格后产出`;
  }
}

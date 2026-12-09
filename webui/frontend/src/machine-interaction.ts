import rules from './assets/thresher-rules.json';
import type { MapDocument, MapObject } from './map-model';

export type HoldSource = 'keyboard' | 'pointer';
export type MachineEvent = { jobId: string; machineId: string; state: 'working' | 'complete' | 'cancelled' | 'error'; elapsedMs?: number; durationMs?: number; message?: string };
type ActiveJob = { id: string; machine: MapObject; source: HoldSource; elapsed: number; duration: number; acknowledgedAt?: number; sentAt: number; startedAt: number };

export function nearestThresher(map: MapDocument, x: number, y: number) {
  return (map.objects ?? []).filter(obj => obj.type === 'thresher')
    .map(machine => ({ machine, distance: Math.hypot(x - machine.x * 32, y - (machine.y * 32 - 16)) }))
    .filter(entry => entry.distance <= rules.rangePixels).sort((a, b) => a.distance - b.distance)[0]?.machine;
}

export function thresherAtPoint(map: MapDocument, x: number, y: number) {
  return (map.objects ?? []).find(obj => obj.type === 'thresher' && x >= obj.x * 32 - 16
    && x < obj.x * 32 + 16 && y >= obj.y * 32 - 32 && y < obj.y * 32);
}

/** Only server acknowledgements can finish a batch; local interpolation stops below 100%. */
export class MachineInteraction {
  job?: ActiveJob;
  completion?: { machine: MapObject; until: number };

  constructor(private send: (message: object) => void, private notify: (message: string) => void) {}

  start(machine: MapObject, source: HoldSource, now: number, id = crypto.randomUUID()) {
    if (this.job) return;
    this.completion = undefined;
    this.job = { id, machine: { ...machine }, source, elapsed: 0, duration: rules.durationMs, sentAt: now, startedAt: now };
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
      job.duration = event.durationMs ?? rules.durationMs;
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

  constructor(private root: HTMLElement) {
    this.progress = root.querySelector('progress')!;
    this.percent = root.querySelector('[data-machine-percent]')!;
    this.hint = root.querySelector('[data-machine-hint]')!;
    this.label = root.querySelector('[data-machine-label]')!;
  }

  render(machine: MapObject | undefined, interaction: MachineInteraction, now: number, visible: boolean) {
    this.root.hidden = !visible || !(machine || interaction.job || interaction.completion);
    if (this.root.hidden) return;
    const progress = interaction.progress(now);
    this.progress.value = progress * 100;
    this.percent.textContent = `${Math.floor(progress * 100)}%`;
    this.root.classList.toggle('working', Boolean(interaction.job));
    this.root.classList.toggle('complete', Boolean(interaction.completion));
    this.label.textContent = interaction.completion ? '脱粒完成' : interaction.job ? '正在脱粒' : '脱粒机';
    this.hint.textContent = interaction.completion ? '产物已放入背包 · 松开后可再次操作'
      : interaction.job ? '继续按住 · 松开或移动会中断'
      : `按住空格或长按机器 ${rules.durationMs / 1000} 秒 · 满格后产出`;
  }
}

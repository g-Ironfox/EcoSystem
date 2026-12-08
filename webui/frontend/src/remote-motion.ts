export type MotionState = { x: number; y: number; facing?: string; moving?: boolean };
type Snapshot = MotionState & { time: number };

// Render a short distance behind the network clock, interpolating received snapshots.
// Never extrapolate: a stopped or disconnected actor must not drift away.
export class RemoteMotion {
  private snapshots: Snapshot[] = [];
  constructor(private delay = 120) {}

  push(state: MotionState, time: number, reset = false) {
    if (reset) this.snapshots = [];
    const last = this.snapshots.at(-1);
    if (last && last.x === state.x && last.y === state.y
      && last.facing === state.facing && last.moving === state.moving) return;
    this.snapshots.push({ x: state.x, y: state.y, facing: state.facing, moving: state.moving, time });
    if (this.snapshots.length > 64) this.snapshots.shift();
  }

  sample(now: number): MotionState | undefined {
    const time = now - this.delay;
    while (this.snapshots.length > 1 && this.snapshots[1].time <= time) this.snapshots.shift();
    const a = this.snapshots[0], b = this.snapshots[1];
    if (!a) return;
    if (!b || time <= a.time) return a;
    const t = Math.max(0, Math.min(1, (time - a.time) / (b.time - a.time)));
    return { x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t,
      facing: b.facing, moving: a.x !== b.x || a.y !== b.y || Boolean(a.moving) };
  }
}

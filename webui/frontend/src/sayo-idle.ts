// The sheet only has a forward-facing yawn. Skip the rest pose between gestures.
const durations = [1400, 220, 120, 140, 840, 160, 140, 340];
const idleSince = new WeakMap<object, number>();

export function sayoYawn(actor: object, eligible: boolean, now: number): number | undefined {
  if (!eligible) {
    idleSince.delete(actor);
    return;
  }
  const start = idleSince.get(actor) ?? now;
  if (start === now) idleSince.set(actor, start);
  let elapsed = (now - start) % 18000;
  for (let i = 0; i < durations.length; i++) {
    elapsed -= durations[i];
    if (elapsed < 0) return i;
  }
}

// Carrying both items on one member is a choice, not a condition of credit.
// The decision to hand off is made independently of the delivery audit.
import assert from 'node:assert/strict';
const first = 'B6-gem',
  second = 'B13-gem';
export function carriers(lead, other, mode) {
  assert.ok(['together', 'split', 'at-home'].includes(mode));
  const onRoad = mode === 'at-home' ? lead : other;
  return { road: [onRoad, mode === 'split' ? lead : onRoad], home: [other, mode === 'split' ? lead : other] };
}

export function homeward(s, { scout, carrier, mode, turn, find, owns, travel, move, delay, install, limit }) {
  const { road, home } = carriers(scout, carrier, mode);
  const gems = [first, second];
  const carrying = gems.filter((id) => owns(scout, id));
  if (!carrying.length) return;
  function transfer(dest) {
    const send = carrying.filter((id) => dest[gems.indexOf(id)] !== scout);
    if (!send.length) return true;
    turn(scout, (v) => {
      const match = (x) => send.includes(x.item) && x.target === carrier;
      return find(v, 'give', (x) => match(x) && x.channel === 'free') ?? find(v, 'give', match);
    });
    return send.every((id) => owns(carrier, id));
  }
  if (!transfer(road)) return;
  if (delay) s.session.advanceTo(s.session.now + delay);
  if (!travel('square')) return;
  if (mode === 'at-home' && !transfer(home)) return;
  if (!install) return;
  const requested = carrying.slice(0, limit);
  for (const id of new Set(requested.map((g) => home[gems.indexOf(g)]))) {
    if (!move(id, 'vane')) return;
    turn(
      id,
      (v) =>
        find(v, 'install', (x) => requested.includes(x.item) && x.channel === 'free') ??
        find(v, 'install', (x) => requested.includes(x.item)),
    );
  }
}

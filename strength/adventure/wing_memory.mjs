// The actor remembers a particular place. Only the referee computes its
// displacement. No current occupant, safe neighbour, or gem is implied.
import assert from 'node:assert/strict';
import { clear, track, solid } from './dens_board.mjs';
const B = 'warlock';
export const gate = [160, 90, 0];
const point = (i) => [...track[i].slice(0, 2), 5];
export function recognizable(rule, p, to) {
  // Trace the centres of the occupied cells through each intervening face.
  if (rule.distance(p, to) > 120 || !clear(p, to)) return false;
  const cuts = [0, 1];
  for (let d = 0; d < 2; d++) {
    const a = p[d],
      b = to[d];
    for (let i = Math.min(a, b) + 2.5; i < Math.max(a, b); i += 5) cuts.push((i - a) / (b - a));
  }
  cuts.sort((a, b) => a - b);
  const cell = (t) =>
    p.map((x, j) => (j === 2 ? x + t * (to[j] - x) : Math.round((x + t * (to[j] - x)) / 5) * 5));
  for (let i = 1; i < cuts.length; i++) {
    const u = cuts[i - 1],
      v = cuts[i];
    if (solid(cell((u + v) / 2))) return false;
    if (u === v) {
      const [x, y, z] = cell(u);
      for (const dx of [0, -5]) for (const dy of [0, -5]) if (solid([x + dx, y + dy, z])) return false;
    }
  }
  return true;
}
export function witnessed(rule, probe, retreat, accept) {
  if (probe.outcome !== 'view' || !retreat.seen || !retreat.jump || !retreat.hp || retreat.where !== 'cove')
    return null;
  const { cast } = probe.reported;
  const last = probe.legs.at(-1);
  const source = retreat.moves[0];
  const centre = !!source;
  if (!centre && accept !== 'glimpse') return null;
  if (accept === 'no-recall') return null;
  assert.ok(
    cast.form === 'Owl' &&
      probe.con === 'Polymorph' &&
      probe.temp === 1 &&
      probe.join.first &&
      last[0] === 17,
  );
  const observation = centre ? source[2] : last[1],
    receipt = centre ? source[3] : last[2];
  const here = point(centre ? 16 : 17);
  assert.ok(cast.at < observation && observation < cast.until && observation < retreat.jump.at);
  assert.ok(
    probe.actions.some(
      (x) => x[0] === observation && x[1] === receipt && x[3] === 'dens/' + (centre ? 16 : 17),
    ),
  );
  assert.ok(
    rule.distance(here, gate) <= 120 && clear(here, gate) && recognizable(rule, here, gate) === centre,
  );
  return {
    owner: B,
    place: 'B13-entry',
    kind: centre ? 'clear' : 'glimpse',
    seenAt: observation,
    event: receipt,
    back: retreat.jump.id,
  };
}
export function recall() {
  let record = null;
  return {
    keep(x) {
      assert.ok(!record && x.owner === B && x.place === 'B13-entry' && x.event && x.back);
      record = structuredClone(x);
    },
    known(id) {
      return id === B && record ? structuredClone(record) : null;
    },
  };
}

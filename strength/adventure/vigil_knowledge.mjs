// Only the referee can see the item ledger. The decision below has no
// holder, party orders, spell slots, destination, real position or seed.
import assert from 'node:assert/strict';
import { nodes, cells } from './perch_move.mjs';
import { footprint, close } from './contest_space.mjs';

export const gate = 'B13-entry',
  pile = 'B13-hoard',
  stone = 'B13-gem';
export const W = 'wizard',
  B = 'warlock',
  G = 'rogue',
  H = 'cleric',
  home = 'cove';
export const team = [W, H, B, G];
export const policies = ['stay', 'watch', 'secure', 'suspect', 'oracle'];
export const reference = 'project:2D-observed-interruption';
export const ground = (zone) => cells[nodes.indexOf(zone)];
export const store = (zone) => 'vigil-custody/' + zone;
export const vaults = nodes.map((zone) => ({ id: store(zone), kind: 'passenger', zone }));
export function choose(mode, observed) {
  assert.ok(['stay', 'watch', 'secure'].includes(mode));
  if (mode === 'stay') return { purpose: 'stay', goal: null };
  const fact = observed.findLast((v) => v.kind === 'gem');
  if (fact) return { purpose: mode === 'secure' ? 'secure' : 'watch', goal: [...fact.point] };
  const path = observed.findLast((v) => v.kind === 'visitor');
  return path ? { purpose: 'guard', goal: [...path.point] } : { purpose: 'listen', goal: null };
}
export function partyGoal(seen) {
  // Trust only the caster's own visual memory or his completed control.
  if (!seen.identification) return null;
  return seen.drew ? gate : pile;
}
export function observation(event, point, at, b, cover) {
  const trace = { at, event, source: [...b.boss.point], point: [...point], cover };
  const marker = { pc: true, point, sheltered: cover, invisible: () => false };
  const visible = b.eyes(b.boss, marker);
  return { ...trace, visible, kind: visible ? 'gem' : 'unseen' };
}
export function intent(mode, observed, truth) {
  if (mode === 'oracle') return { goal: [...truth], purpose: 'secure' };
  if (mode === 'suspect') {
    const prior = choose('secure', observed);
    return prior.purpose === 'secure' ? prior : { goal: [...ground(pile)], purpose: 'secure' };
  }
  return choose(mode, observed);
}
export function canHandle(policy, distance, visible, loose) {
  return policy.purpose === 'secure' && visible && loose && distance <= 5;
}
export function rejoinOrder(order, face, modifier) {
  return [...order, { index: 4, role: 'second', face, mod: modifier, total: face + modifier }].sort(
    (l, r) => r.total - l.total || l.index - r.index,
  );
}
export function unoccupied(b, points) {
  return !points.some((p) => b.foes.some((u) => u.hp > 0 && footprint(u).some((c) => close(p, c))));
}
export const places = {
  [pile]: [
    [150, 110, 0],
    [155, 110, 0],
  ],
  [gate]: [
    [160, 90, 0],
    [165, 90, 0],
  ],
  [home]: [
    [375, 470, 0],
    [380, 470, 0],
  ],
};

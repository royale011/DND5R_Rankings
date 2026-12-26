// Regional effect while Sablewing remains in residence. The map does not
// specify how many feet of trail lie inside its one-mile radius.
import assert from 'node:assert/strict';
import { face } from './cove_attention.mjs';
export function trailTime({ miles, affected, allied = false, present = true }) {
  assert.ok(Number.isFinite(miles) && Number.isFinite(affected) && affected >= 0 && miles >= affected);
  return 1200 * (miles + (present && !allied ? affected : 0));
}
export function observe({ view, visible, watch, hears, passive, dc, disadvantaged = false }) {
  const sight = view && visible;
  if (sight && watch) return 'observed';
  if (sight && (dc === null || passive - 5 >= dc)) return 'passive-sight';
  if (hears && (dc === null || passive - (disadvantaged ? 5 : 0) >= dc)) return 'passive-hearing';
  return null;
}
export function lookInFog({ view, die, seed, key }) {
  if (die === null || view.hears) return { other: null, used: die };
  assert.ok(view.view && view.visible);
  const other = face(seed, key, 2, 20);
  return { other, used: Math.min(other, die) };
}
export function travelReceipt(s, run) {
  // The first object is the only cargo. This return is a separate route
  // timing check, never a complete repair or the decision to give up.
  if (run.stop === 'returned') s.journey(['wizard', 'cleric', 'warlock', 'rogue'], 'square');
  const history = s.session
    .audit()
    .filter(
      (e) =>
        e.type === 'completion' &&
        e.adapterId === 'journey' &&
        ['rest-stop', 'cove', 'square'].includes(e.declaration.to) &&
        e.at - e.startedAt >= 3600,
    );
  return {
    legs: history.map((t) => [t.actorId, t.startedAt, t.at, t.declaration.to, t.actionId]),
    at: s.session.now,
    gate: s.session.position('B6-gem'),
    other: s.session.position('B13-gem'),
  };
}

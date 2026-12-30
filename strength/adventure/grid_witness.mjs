// Post-play observations only. No unseen path is published to an actor.
import assert from 'node:assert/strict';
import { rule } from './grid_rule.mjs';
import { points, segments, passage, offset, report } from './horizon_map.mjs';

export function gridWitness({ game, actions, coveDay, hash }) {
  const moves = [],
    paid = new Map();
  let interrupted = null;
  let carry = 0,
    last = '';
  for (const e of actions('move')) {
    const change = e.changes.find((c) => c.id === e.actorId && c.from !== c.at);
    assert.ok(change);
    const { from, at: actual } = change,
      to = e.declaration.to;
    const path = points(from, to);
    if (!path) {
      assert.equal(actual, to);
      continue;
    }
    const key = e.at + ':' + e.actorId;
    if (key !== last) carry = 0;
    let cells = path;
    if (actual !== to) {
      const prefix = 'stop/' + from + '>' + to + '/';
      assert.ok(actual.startsWith(prefix) && !interrupted);
      const index = Number(actual.slice(prefix.length));
      assert.ok(Number.isInteger(index) && index >= 1 && index < path.length - 1);
      cells = path.slice(0, index + 1);
      assert.equal(game.session.position(e.actorId).at, actual);
      interrupted = { from, to, step: index, at: e.at, point: cells.at(-1) };
    }
    const quote = rule.walk(cells, { carry });
    if (actual === to) assert.deepEqual(quote, passage(from, to, carry));
    paid.set(key, (paid.get(key) ?? 0) + quote.feet);
    moves.push([e.actorId, e.at, from, actual, quote.feet]);
    carry = quote.carry;
    last = key;
  }
  for (const t of game.turns()) {
    const key = t.at + ':' + t.id;
    if (!paid.has(key)) continue;
    assert.ok(t.moved === paid.get(key) && t.moved <= t.movementBudget);
    paid.delete(key);
  }
  assert.equal(paid.size, 0);
  let flown = 0;
  for (const [i, step] of coveDay.eye.log.entries()) {
    const edge = segments[i];
    assert.equal(edge.from, step.from);
    assert.equal(edge.to, step.to);
    assert.equal(edge.feet, step.feet);
    if (!step.obstructed) flown += step.feet;
  }
  const ranges = actions('cast:Dimension Door').map((e) => {
    const q = e.information.find((x) => x.outcome);
    assert.ok(q.feet === rule.span(offset) && q.feet === rule.span(q.offset) && q.feet <= 500);
    return q.feet;
  });
  const found = game.contacts().find((x) => x.actorId === 'rogue' && x.seen);
  if (interrupted) {
    assert.deepEqual(found.point, interrupted.point);
    assert.equal(found.at, interrupted.at);
    assert.deepEqual(found.leg, [interrupted.from, interrupted.to]);
  }
  const contact = found?.contacts.find((v) => v.found);
  return {
    mode: rule.mode,
    interrupted,
    layout: hash(report()),
    flown,
    ranges,
    walk: moves.reduce((sum, m) => sum + m[4], 0),
    moves: moves.length,
    trail: hash(moves),
    touch: contact
      ? [found.zone, contact.id, contact.distanceFt ?? null, contact.channels, found.point ?? null]
      : null,
  };
}

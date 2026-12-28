// Historical views, write isolation, movement across pages and custody fallback.
import { strict as assert } from 'node:assert';
import { narrow, stage, March } from '../tools/adventure_anchors/march.mjs';
import { createHash } from 'node:crypto';

const empty = new Map();
assert.equal(narrow(empty), empty);
const crew = new Map(Array.from({ length: 1008 }, (_, i) => {
  const id = 'traveller-' + i;
  return [id, Object.freeze({ id, holder: null, zone: 'pass', hp: i % 15 + 1 })];
}));
const held = new Map(crew);
held.set('traveller-1', { ...held.get('traveller-1'), holder: 'traveller-0' });
assert.equal(narrow(held), held);

let actual = narrow(crew);
assert.ok(actual instanceof March);
assert.equal(actual.get('absent'), undefined);
assert.equal(actual.has('absent'), false);
assert.throws(() => actual.set('traveller-0', crew.get('traveller-0')), /invalid relocation/);
const hash = (ledger) => createHash('sha256').update(JSON.stringify([...ledger])).digest('hex');
const prior = [];
const mirror = new Map(crew);
for (let tick = 0; tick < 40; tick++) {
  prior.push([actual, hash(mirror)]);
  const result = stage(actual, [{ kind: 'move' }]);
  assert.ok(result instanceof March);
  assert.throws(() => new March(result), /uncommitted ledger/);
  const planned = [1007, tick * 23, 0, 32, 31, 32, 63, 64, 991];
  for (const n of planned) {
    const id = 'traveller-' + n;
    const p = mirror.get(id);
    const v = { ...p, hp: p.hp + 1, zone: 'camp-' + tick };
    result.set(id, { ...v });
    mirror.set(id, v);
    assert.deepEqual(result.get(id), v);
    assert.ok(Object.isFrozen(result.get(id)));
  }
  assert.deepEqual(result.changed(), [...mirror].filter(([k]) => planned.includes(Number(k.split('-')[1]))));
  actual = result.lock();
  assert.deepEqual([...actual.keys()], [...mirror.keys()]);
  assert.deepEqual([...actual.values()], [...mirror.values()]);
  assert.equal(hash(actual), hash(mirror));
}
const atEnd = hash(actual);
const transfer = stage(actual, [{ kind: 'move' }, { kind: 'custody' }]);
assert.ok(transfer instanceof Map);
assert.equal(hash(transfer), atEnd);
transfer.set('traveller-1', held.get('traveller-1'));
assert.notEqual(hash(transfer), atEnd);
assert.equal(hash(actual), atEnd);
for (const [view, stamp] of prior) assert.equal(hash(view), stamp);
const pending = stage(actual, []);
assert.throws(() => pending.set('traveller-1', held.get('traveller-1')), /invalid relocation/);
assert.throws(() => pending.set('traveller-1', crew.get('traveller-2')), /invalid relocation/);
console.log('4C verified 40 snapshots and custody fallback');

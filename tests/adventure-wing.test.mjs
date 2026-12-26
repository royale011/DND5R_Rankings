import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { grid } from '../strength/adventure/grid_geometry.mjs';
import { gate, recognizable, recall, witnessed } from '../strength/adventure/wing_memory.mjs';

const file = (n) =>
  readFileSync(
    new URL('../docs/work-notes/adventure-policy-evidence/dens-20261216/' + n, import.meta.url),
    'utf8',
  );
const pool = file('return.jsonl')
  .trim()
  .split('\n')
  .map((s) => JSON.parse(s));
const steps = JSON.parse(file('return.json')).map(([, p, r]) => [pool[p], pool[r]]);
const [full, flight] = steps.find(([, r]) => r.moves.length);
const [corner, back] = steps.find(([, r]) => r.seen && !r.moves.length);
const [broken, before] = steps.find(([, r]) => !r.seen);

test('An authentic flight can distinguish a partial view from a clear one', () => {
  for (const rule of [grid('square'), grid('alternating')]) {
    assert.ok(!recognizable(rule, [210, 50, 5], gate));
    assert.ok(recognizable(rule, [205, 50, 5], gate));
    assert.equal(witnessed(rule, corner, back, 'clear'), null);
    assert.equal(witnessed(rule, corner, back, 'glimpse').kind, 'glimpse');
    assert.equal(witnessed(rule, full, flight, 'clear').kind, 'clear');
    assert.equal(witnessed(rule, full, flight, 'no-recall'), null);
    assert.equal(witnessed(rule, broken, before, 'glimpse'), null);
  }
});
test('There is no map, landing guarantee or instant report to the other three', () => {
  const info = recall();
  const sight = witnessed(grid('square'), full, flight, 'clear');
  info.keep(sight);
  sight.place = 'B13-hoard';
  for (const peer of ['wizard', 'rogue', 'cleric']) assert.equal(info.known(peer), null);
  const v = info.known('warlock');
  assert.equal(v.place, 'B13-entry');
  assert.deepEqual(Object.keys(v).sort(), ['back', 'event', 'kind', 'owner', 'place', 'seenAt']);
  v.place = 'unknown';
  assert.equal(info.known('warlock').place, 'B13-entry');
  assert.throws(() => info.keep(v));
  assert.throws(() => recall().keep({ ...v, place: 'B13-entry', owner: 'rogue' }));
});
test('Returning alive, observing before the spell ends and paying for the move are necessary', () => {
  const r = grid('square');
  for (const bad of [{ jump: null }, { hp: 0 }, { where: 'dens/17' }, { seen: false }])
    assert.equal(witnessed(r, full, { ...flight, ...bad }, 'clear'), null);
  assert.throws(() => witnessed(r, { ...full, temp: 0 }, flight, 'clear'));
  const expired = structuredClone(full);
  expired.reported.cast.until = flight.moves[0][2];
  assert.throws(() => witnessed(r, expired, flight, 'clear'));
  assert.throws(() => witnessed(r, { ...full, actions: [] }, flight, 'clear'));
});
test('The visible arrival itself and the activation point use the same coordinates', () => {
  for (const [mode, expected] of [
    ['square', [380, 380, 380]],
    ['alternating', [485, 500, 520]],
  ]) {
    assert.deepEqual(
      [375, 405, 440].map((x) => grid(mode).distance([x, 470, 0], gate)),
      expected,
    );
  }
});

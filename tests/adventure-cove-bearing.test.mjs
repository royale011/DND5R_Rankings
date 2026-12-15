import { test } from 'node:test';
import assert from 'node:assert/strict';
import { pierreMap, proposal } from '../strength/adventure/cove_bearing.mjs';

const who = 'warlock',
  sheet = 'copy-1',
  origin = 'kitchen';
const conversation = () => ({
  who,
  now: 70,
  free: { id: 'Pierre', event: 'rescue', at: 20, canTalk: true },
  asked: { by: 'rogue', goal: 'recover-gems', event: 'ask', at: 30, to: 'Pierre' },
  drawing: { by: 'Pierre', event: 'draw', at: 50, request: 'ask', sheet },
  receivedBy: { by: who, event: 'receive', at: 60, readable: true, sheet },
});
function walk(name, to, vectors) {
  return {
    by: who,
    event: name,
    source: 'notes',
    at: 80,
    sheet,
    from: [0, 0],
    to,
    start: name + 0,
    end: name + vectors.length,
    steps: vectors.map((feet, i) => ({
      by: who,
      event: name + '-move-' + i,
      at: 5 + i,
      from: name + i,
      to: name + (i + 1),
      feet,
      completed: true,
    })),
  };
}
function example(mode = 'square') {
  return {
    who,
    now: 90,
    origin,
    mode,
    chart: pierreMap(conversation()),
    mark: {
      by: who,
      source: 'drawing',
      at: 80,
      event: 'aim',
      origin,
      sheet,
      from: [49, 72],
      to: [32, 18],
    },
    height: {
      by: who,
      source: 'conditional-level',
      origin,
      at: 82,
      event: 'level',
      forMark: 'aim',
      feet: 0,
    },
    walks: [
      walk(
        'right',
        [2, 0],
        [
          [5, 5, 0],
          [5, -5, 0],
        ],
      ),
      walk('down', [0, 2], [[0, 10, 0]]),
    ],
  };
}

test('request, drawing and actual receipt precede even a rough map', () => {
  for (const name of ['asked', 'free', 'drawing', 'receivedBy']) {
    const ev = conversation();
    delete ev[name];
    assert.equal(pierreMap(ev), null);
  }
  for (const change of [{ by: 'rogue' }, { sheet: 'other' }, { readable: false }, { at: 29 }]) {
    const ev = conversation();
    Object.assign(ev.receivedBy, change);
    assert.equal(pierreMap(ev), null);
  }
  assert.equal(pierreMap(conversation()).kind, 'layout');
});
test('no retroactive evidence, borrowing, stale start or assumed elevation', () => {
  const e = example();
  for (const m of [
    { height: null },
    { now: 50 },
    { who: 'rogue' },
    { origin: 'cove' },
    { walks: [] },
    { mark: { ...e.mark, at: 42 } },
    { height: { ...e.height, forMark: 'other' } },
  ]) {
    assert.equal(proposal({ ...e, ...m }).target, null);
  }
});
test('actual signed legs, not the length walked, for either ruler', () => {
  for (const mode of ['square', 'alternating']) {
    const q = example(mode);
    const intent = proposal(q);
    assert.deepEqual(intent.target, { mode: 'offset', feet: [-85, -270, 0] });
    assert.equal(intent.range, mode === 'square' ? 270 : 310);
    assert.equal(intent.basis, 'measured');
    assert.equal(intent.landing, undefined);
    assert.deepEqual(proposal({ ...q, hiddenAcid: true, refereePosition: [25, 10, 80] }), intent);
  }
});
test('a partial or conflicting baseline cannot determine an unseen perpendicular', () => {
  const q = example();
  for (const walks of [q.walks.slice(0, 1), [...q.walks, walk('clash', [2, 0], [[5, 0, 0]])]]) {
    assert.equal(proposal({ ...q, walks }).reason, 'scale');
  }
  for (const change of [
    { completed: false },
    { from: 'lost' },
    { at: 99 },
    { feet: null },
    { by: 'rogue' },
  ]) {
    const p = example();
    Object.assign(p.walks[0].steps[0], change);
    assert.equal(proposal(p).reason, 'walk');
  }
  q.walks.pop();
  q.mark.to = [53, 72];
  assert.deepEqual(proposal(q).target.feet, [20, 0, 0]);
});
test('rotated, stretched or skewed drawings can only produce the measured estimate', () => {
  const q = example();
  q.walks = [walk('south', [2, 0], [[0, 10, 0]]), walk('west', [0, 2], [[-10, 0, 0]])];
  assert.deepEqual(proposal(q).target.feet, [270, -85, 0]);
  q.walks[0] = walk('wider', [2, 0], [[20, 0, 0]]);
  q.walks[1] = walk('y', [0, 2], [[0, 10, 0]]);
  assert.deepEqual(proposal(q).target.feet, [-170, -270, 0]);
  assert.deepEqual(proposal({ ...q, comparison: true }).target.feet, [-85, -270, 0]);
});
test('separate exact-grid comparison still needs a local map, a height and range', () => {
  const q = { ...example(), walks: [], comparison: true };
  assert.equal(proposal(q).basis, 'exact-comparison');
  assert.equal(proposal({ ...q, chart: null }).status, 'unavailable');
  assert.equal(proposal({ ...q, height: null }).target, null);
  q.mark.to = [149, 82];
  assert.equal(proposal(q).range, 500);
  assert.equal(proposal({ ...q, mode: 'alternating' }).status, 'range');
});

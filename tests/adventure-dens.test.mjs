import test from 'node:test';
import assert from 'node:assert/strict';
import { depart, signal } from '../strength/adventure/dens_choice.mjs';
import { grid, line } from '../strength/adventure/grid_geometry.mjs';
import {
  track,
  solid,
  acid,
  lane,
  near,
  clear,
  door,
  zones,
  edges,
} from '../strength/adventure/dens_board.mjs';
import { chase } from '../strength/adventure/dens_foes.mjs';
import { place, passenger } from '../strength/adventure/dens_news.mjs';
import { path } from '../strength/adventure/dens_eye.mjs';
const pile = 'B13-hoard';
const news = {
  from: 'wizard',
  recipient: 'warlock',
  source: 'transaction',
  hand: [140, 110, 0],
  observed: 20,
  received: 22,
  expires: 100,
};
test('Both rulers reject the old swept corner and can afford the correction', () => {
  for (const m of ['square', 'alternating']) {
    const r = grid(m),
      a = [175, 80, 5],
      b = [160, 90, 5];
    assert.ok(!r.walk(line(a, b), { blocked: solid }));
    assert.ok(solid([160, 85, 5]));
    const z = path(a, b, r);
    assert.deepEqual(z.slice(1, -1), [
      [170, 85, 5],
      [165, 90, 5],
    ]);
    assert.equal(r.walk(z, { blocked: solid }).feet, m === 'square' ? 15 : 20);
    assert.ok(lane(r));
    assert.equal(door, 66);
    for (let i = 3; i < zones.length; i++) {
      for (const [from, to] of [
        [zones[i - 1], zones[i]],
        [zones[i], zones[i - 1]],
      ])
        assert.equal(edges.filter((e) => e.from === from && e.to === to).length, 1);
    }
  }
});
test('A sensor is not a telepathic bond and a shared message can expire', () => {
  for (const m of ['square', 'alternating']) {
    const r = grid(m);
    assert.equal(place(r, pile, 26, news), 'west');
    assert.deepEqual(passenger(r, pile, 26, news), [
      [150, 110, 0],
      [145, 110, 0],
    ]);
    for (const bad of [
      { from: 'other' },
      { recipient: 'wizard' },
      { observed: 13 },
      { observed: 23 },
      { source: null },
      { received: 27 },
      { expires: 26 },
      { hand: [150, 110, 0] },
    ]) {
      assert.equal(place(r, pile, 26, { ...news, ...bad }), 'east');
    }
    assert.equal(place(r, pile, 26, null), 'east');
    assert.equal(place(r, 'B13-entry', 26, news), 'east');
    assert.throws(() => place(r, pile, 26, { ...news, outcome: 'win' }));
  }
});
test('The first square affords a glimpse of the gate, not a view of the treasure', () => {
  assert.ok(clear([210, 50, 5], [160, 90, 0]));
  assert.ok(!clear([210, 50, 5], [155, 110, 0]));
  assert.ok(!clear([210, 50, 5], [145, 110, 0]));
  assert.ok(!clear([215, 55, 5], [160, 90, 0]));
  assert.deepEqual(
    track.flatMap((p, i) => (acid(p) ? [i] : [])),
    [32, 33, 34, 35, 36, 37, 38, 39],
  );
  assert.equal(acid([250, 125, 5]), false);
});
test('See the owl again only after actually moving along legal ground', () => {
  const p = [210, 50, 5];
  for (const m of ['square', 'alternating']) {
    const r = grid(m),
      g = [275, 105, 0];
    assert.equal(near(r, g, 2, p, 60), false);
    const last = m === 'square' ? 18 : 21;
    const to = [...track[last].slice(0, 2), 5];
    const step = chase(r, g, 2, to, 5, 40, new Set(), 'plant');
    assert.ok(!step.cut && step.feet <= 40);
    assert.equal(near(r, step.cells.at(-1), 2, p, 60), true);
    assert.equal(r.distance(p, track.at(-1)), m === 'square' ? 420 : 500);
    assert.equal(r.distance([205, 50, 5], track.at(-1)), m === 'square' ? 420 : 505);
  }
});

test('A blind companion cannot query the hidden pilot to select a route', () => {
  const hidden = signal(
    { eyes: () => false },
    {},
    new Proxy(
      {},
      {
        get() {
          throw Error('not observable');
        },
      },
    ),
  );
  assert.equal(depart('confirmed', hidden), false);
  const up = { visible: true, standing: true, free: true };
  assert.ok(depart('confirmed', up));
  assert.ok(!depart('confirmed', { ...up, standing: false }));
  assert.ok(!depart('confirmed', { ...up, free: false }));
  assert.ok(!depart('stay', up));
  assert.ok(depart('separate', hidden));
  assert.throws(() => depart('confirmed', { ...up, hp: 1 }));
  assert.throws(() => depart('confirmed', { ...up, visible: false }));
  assert.throws(() => depart('winner', up));
});

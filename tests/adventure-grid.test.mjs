import test from 'node:test';
import assert from 'node:assert/strict';
import { grid, line, modes, occupied, anchor } from '../strength/adventure/grid_geometry.mjs';
import { observer, corridor } from '../strength/adventure/grid_cove.mjs';
import { stops } from '../strength/adventure/grid_stops.mjs';

// Reference search has only the 26 legal elementary movements. It knows
// nothing about the implementation's sorted axis formula or line routine.
function search(alternate, initial, radius) {
  const result = new Map(),
    distances = new Map();
  const queue = [[0, [0, 0, 0], initial]];
  for (let cursor = 0; cursor < queue.length; cursor++) {
    const [paid, p, phase] = queue[cursor];
    const id = p.join() + ':' + phase;
    if (distances.has(id) && distances.get(id) <= paid) continue;
    distances.set(id, paid);
    result.set(p.join(), Math.min(paid, result.get(p.join()) ?? Infinity));
    for (let i = 0; i < 27; i++) {
      const q = p.map((x, k) => x + 5 * ((Math.floor(i / 3 ** k) % 3) - 1));
      if (q.some((x) => Math.abs(x) > 5 * radius)) continue;
      const n = q.filter((x, k) => x !== p[k]).length;
      if (!n) continue;
      const diagonal = alternate && n > 1;
      queue.push([paid + (diagonal && phase ? 10 : 5), q, diagonal ? 1 - phase : phase]);
    }
  }
  return result;
}

for (const mode of modes) {
  const rule = grid(mode);
  test(mode + ' agrees with a weighted 3D grid in every octant', () => {
    for (const phase of mode === 'square' ? [0] : [0, 1]) {
      const best = search(mode === 'alternating', phase, 4);
      assert.equal(best.size, 729);
      for (const [name, feet] of best) {
        const p = name.split(',').map(Number),
          o = [0, 0, 0];
        const cells = line(o, p);
        assert.deepEqual(line(p, o), [...cells].reverse());
        assert.equal(rule.walk(cells, { carry: phase }).feet, feet);
        assert.equal(rule.cost(p, o, phase).feet, feet);
        for (let k = 1; k < cells.length; k++) {
          const a = rule.walk(cells.slice(0, k), { carry: phase });
          const b = rule.walk(cells.slice(k - 1), { carry: a.carry });
          assert.equal(a.feet + b.feet, feet);
        }
      }
    }
  });
  test(mode + ' checks obstructed cells and the entire corner', () => {
    const route = line([0, 0, 0], [5, 5, 5]);
    for (let mask = 1; mask <= 7; mask++) {
      const wall = [1, 2, 4].map((x) => (x & mask ? 5 : 0));
      assert.equal(rule.walk(route, { blocked: (p) => String(p) === String(wall) }), null);
    }
    assert.equal(
      rule.walk(
        [
          [0, 0, 0],
          [0, 5, 0],
          [5, 5, 0],
        ],
        { blocked: (p) => String(p) === '5,0,0' },
      ).feet,
      10,
    );
    assert.throws(() =>
      rule.walk([
        [0, 0, 0],
        [10, 0, 0],
      ]),
    );
    assert.throws(() => rule.distance([1, 5, 0], [0, 0, 0]));
    assert.throws(() => rule.span([5, 5]));
    assert.throws(() => rule.between([], [[5, 5, 0]]));
    assert.throws(() => rule.cost([0, 0, 0], [0, 0, 0], -1));
  });
  test(mode + ' meters a real route separately from its displacement', () => {
    const lane = corridor(rule);
    const route = lane.lanes([
      ['a', 75, 94],
      ['b', 68, 89],
      ['c', 59, 85],
    ]);
    for (const [i, [id]] of route.entries()) {
      if (!i) continue;
      const from = route[i - 1][0],
        path = lane.points(from, id);
      assert.equal(path.at(-1).join(), route[i].slice(1).join());
      assert.deepEqual(lane.points(id, from), [...path].reverse());
      assert.ok(lane.passage(from, id).feet <= 30);
      assert.deepEqual(lane.passage(from, id), rule.walk(path));
    }
    assert.equal(rule.span([-215, -380, 0]), mode === 'square' ? 380 : 485);
    assert.equal(rule.span([215, 380, 0]), mode === 'square' ? 380 : 485);
    assert.equal(rule.span([500, 0, 0]), 500);
    assert.equal(rule.span([505, 0, 0]), 505);
    assert.equal(rule.span([500, 10, 0]), mode === 'square' ? 500 : 505);
  });
  test(mode + ' measures both footprints and keeps authored height', () => {
    const dragon = observer({ point: [100, 50, 40], kind: 'Adult Black Dragon' }, { size: ['H'] });
    assert.equal(dragon.length, 9);
    assert.equal(rule.between([[160, 95, 0]], dragon), mode === 'square' ? 55 : 75);
    assert.equal(rule.between(dragon, [[145, 80, 0]]), mode === 'square' ? 40 : 60);
    assert.equal(rule.between(occupied([95, 45, 0], 2), dragon), 40);
    assert.equal(rule.between(occupied([95, 45, 40], 2), dragon), 0);
    assert.equal(rule.between(occupied([95, 45, 40]), occupied([95, 45, 120])), 80);
    assert.equal(rule.between(occupied([100, 70, 0], 2), occupied([110, 80, 0], 2)), 5);
    assert.throws(() => observer({ point: [0, 0, 0], kind: 'unknown' }, { size: ['L'] }));
    assert.deepEqual(anchor([20, 7, 0]), [20, 5, 0]);
    assert.deepEqual(anchor([-2.5, -3, 2.5]), [0, -5, 5]);
  });
  test(mode + ' exposes no extra declared move and charges through first contact only', () => {
    const lane = corridor(rule),
      from = 'B13-entry',
      to = 'B13-cover';
    lane.lanes([
      [from, 32, 18],
      [to, 29, 16],
    ]);
    const links = [
      { from, to, sourceRef: 'sample' },
      { from: to, to: from, sourceRef: 'sample' },
    ];
    const cuts = stops(rule, links, lane.points);
    assert.equal(links.length, 2);
    assert.equal(
      cuts.first(from, to, () => ({ seen: false })),
      to,
    );
    const id = cuts.first(from, to, (room, point) => {
      assert.equal(room, to);
      assert.deepEqual(point, [155, 85, 0]);
      return { seen: true };
    });
    assert.equal(cuts.charge(id, 0).feet, 5);
    assert.equal(cuts.charge(id, 1).feet, mode === 'square' ? 5 : 10);
    assert.equal(cuts.edges.find((e) => e.to === id).from, from);
    assert.ok(!links.some((l) => l.to === id));
    const reverse = cuts.first(to, from, (room) => {
      assert.equal(room, to);
      return { uncertain: true };
    });
    assert.deepEqual(cuts.lookup(reverse).point, [150, 85, 0]);
  });
}
test('a new action and an independent range reset, straight steps within a turn do not', () => {
  assert.equal(grid().mode, 'square');
  assert.throws(() => grid('unknown'));
  const rule = grid('alternating');
  const path = [
    [0, 0, 0],
    [5, 5, 0],
    [20, 5, 0],
    [25, 10, 0],
  ];
  const parts = path.slice(1).map((v, i) => line(path[i], v));
  const walk = [path[0], ...parts.flatMap((p) => p.slice(1))];
  assert.equal(rule.walk(walk).feet, 30);
  assert.equal(rule.span([5, 5, 0]), 5);
  const pieces = rule.actions(walk, 25);
  assert.deepEqual(
    pieces.map((p) => rule.walk(p).feet),
    [20, 5],
  );
  assert.deepEqual(pieces[0].at(-1), pieces[1][0]);
  assert.deepEqual(rule.walk(parts[2], { carry: 1 }), { feet: 10, carry: 0 });
});

import assert from 'node:assert/strict';
import { mkdtemp, copyFile, writeFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { test, after } from 'node:test';

const dir = await mkdtemp(join(tmpdir(), 'adventure-test-'));
after(() => rm(dir, { recursive: true, force: true }));
const load = (k) => import(pathToFileURL(join(dir, 'aftermath_' + k + '.mjs')));
for (const name of ['distance', 'street', 'crown', 'aid']) {
  const path = 'aftermath_' + name + '.mjs';
  await copyFile(new URL('../strength/adventure/' + path, import.meta.url), join(dir, path));
}
await writeFile(join(dir, 'aftermath_config.mjs'), "export const mode='alternating',plan='aid';");
const { range, step } = await load('distance');
const { escapeStep, fallOnOverlap } = await load('street');
const { townCare } = await load('aid');
const { walks, distance } = await load('crown');

test('large footprints use occupied cells and a saddle is one cell above ground', () => {
  const dragon = { x: 0, y: 0, w: 3 };
  assert.equal(distance(dragon, { x: 3, y: 3, w: 1 }), 5);
  assert.equal(distance(dragon, { x: 4, y: 4, w: 1 }), 15);
  assert.equal(range({ xy: [2.5, 2.5], width: 10 }, { xy: [15, 15], width: 5 }), 15);
  assert.equal(range({ xy: [0, 0], width: 5, z: 5 }, { xy: [0, 0], width: 5 }), 5);
  assert.throws(() => range({ xy: [2.5, 0], width: 5 }, { xy: [15, 0], width: 5 }));
});

test('diagonal debt survives a straight leg, a rejection and another creature moving', () => {
  const w = walks(),
    point = (x, y) => ({ x, y, w: 1 }),
    free = () => true;
  w.begin('A');
  assert.ok(w.move('A', point(0, 0), point(1, 1), 5, free));
  assert.ok(w.move('A', point(1, 1), point(1, 2), 5, free));
  w.begin('B');
  assert.ok(w.move('B', point(7, 1), point(8, 2), 5, free));
  assert.equal(w.move('A', point(1, 2), point(2, 3), 5, free), false);
  assert.equal(
    w.move('A', point(1, 2), point(2, 3), 10, (p) => p.y !== 2),
    false,
  );
  assert.ok(w.move('A', point(1, 2), point(2, 3), 10, free));
  assert.equal(w.spent('A'), 10);
  w.begin('A');
  assert.ok(w.move('A', point(2, 3), point(3, 4), 5, free));
  assert.deepEqual(step([0, 0], [5, 5], 1, true), [20, 0]);
});

test('a blocked endpoint does not refund prior movement or buy an extra step', () => {
  const tile = (actor, [x, y]) => ({ hard: [], contacts: x === 5 && y === 5 ? [] : ['occupied'] });
  const offer = (n, c) => escapeStep({ xy: [0, 0] }, [10, 10], n, c, new Set(), tile, [10, 0]);
  assert.deepEqual(offer(5, 0).p, [5, 5]);
  assert.equal(offer(5, 1), undefined);
  assert.equal(offer(0, 0), undefined);
  const small = { m: { size: 'S' } },
    large = { m: { size: 'L' } };
  assert.equal(fallOnOverlap(small, [small]), true);
  assert.equal(fallOnOverlap(large, [small]), false);
  assert.equal(fallOnOverlap({ m: { size: 'T' } }, [large]), false);
});

function attempt({ canSee = true, stillFunded = true, advance = 5, injured = false } = {}) {
  const healer = { id: 'cleric', pc: 1, xy: [0, 0], actor: { hp: 8, bonus: true, p: { prime: 3 } } };
  const target = { id: 'rogue', pc: 3, xy: [65, 0], actor: { hp: 0, dead: false } };
  const log = [];
  const visible = {
    own: { bonus: true },
    foes: [],
    allies: [{ id: 'rogue', visible: canSee, down: true, distance: 65 }],
    spells: ['Healing Word'],
  };
  const env = {
    pcs: [healer, target],
    ids: ['cleric', 'rogue'],
    byId: new Map([['rogue', target]]),
    zone: () => 'town',
    able: (a) => a.hp > 0,
    gear: { free: () => 2 },
    normal: () => ({}),
    move(r, t, budget) {
      assert.equal(budget, 30);
      r.xy[0] += advance;
      if (injured) r.actor.hp = 0;
    },
    frame: () => ({}),
    visible: () => canSee,
    view: () => ({ spells: stillFunded ? ['Healing Word'] : [] }),
    range: (a, b) => Math.abs(a.xy[0] - b.xy[0]),
    cast() {
      log.push('paid');
      return 1;
    },
    day: { rd: [null, { sum: () => 5 }] },
    ref: (n) => n,
    own(i, id, n, source, apply) {
      apply();
    },
    life: (a) => ({ ...a }),
    healAmount(a, n) {
      a.hp += n;
      return n;
    },
    note: (e) => log.push(e),
  };
  townCare(env).call(healer, visible, 30);
  return { target, log };
}

test('an observed ally at 65 feet can be treated only after a legal move and a fresh offer', () => {
  const ok = attempt();
  assert.equal(ok.target.actor.hp, 8);
  assert.equal(ok.log[0], 'paid');
  assert.deepEqual([ok.log[1].first, ok.log[1].distance], [65, 60]);
  for (const condition of [{ canSee: false }, { advance: 0 }, { stillFunded: false }, { injured: true }]) {
    const r = attempt(condition);
    assert.equal(r.target.actor.hp, 0);
    assert.deepEqual(r.log, []);
  }
});

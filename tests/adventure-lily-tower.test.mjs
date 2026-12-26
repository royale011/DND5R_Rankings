import test from 'node:test';
import assert from 'node:assert/strict';
import {
  CONDITIONAL,
  entrance,
  visit,
  flightCheck,
  freshWindow,
  tower,
  safeToStay,
  emergency,
} from '../strength/adventure/lily_engagement.mjs';
import { BASE } from '../strength/adventure/lily_panel.mjs';
import { Recovery, HOUR, initial, watch } from '../strength/adventure/lily_recovery.mjs';
import { witness } from '../strength/adventure/lily_recheck.mjs';

const cards = Array.from({ length: 4 }, (_, i) => ({
  proof: 'member-' + i,
  levels: { Ref: 5 },
  ac: 16,
  hp: 32,
  stat: [1, 2, 2, 2, 2, 2],
  skill: Array(13).fill(2),
  trained: [],
  dice: Array(5).fill(8),
  slots: [0, 0, 0],
  pact: [0, 0],
  access: {},
  life: false,
  celestial: false,
  freeWord: false,
  mercy: false,
  silver: false,
}));

test('a sighting at night does not certify a statement, a returned key or a lasting split', () => {
  const p = (x) => visit(cards, 29, { ...CONDITIONAL, ...x });
  assert.equal(p({ coin: 19 }).reason, 'fare');
  assert.equal(p({ coin: 36 }).reason, 'no-room');
  assert.equal(p({ trust: false }).heard, 0);
  assert.equal(p({ nightContact: false }).heard, 0);
  assert.equal(p({ interrupted: true }).at, 18 * HOUR);
  assert.equal(p({ interrupted: true }).entered, 0);
  assert.equal(p({ gear: false }).reason, 'missing-gear');
  assert.equal(p({ keys: false }).entered, 0);
  assert.equal(p({ split: false }).door, 0);
  assert.equal(p({ distraction: false }).entered, 0);
});
test('every retry uses time, previous information, same lead and the same first check', () => {
  let extra = 0;
  for (let i = 0; i < 175; i++) {
    const series = [1, 3, 10].map((tries) => visit(cards, i, { ...CONDITIONAL, tries }, true));
    for (const [j, x] of series.entries()) {
      assert.equal(x.cost, 37);
      const rolls = x.trace.filter((t) => t[1] === 'tower-door');
      assert.equal(rolls.length, x.tries);
      if (j) {
        const old = series[j - 1];
        assert.equal(x.ilmar, old.ilmar);
        assert.deepEqual(
          rolls.slice(0, old.tries),
          old.trace.filter((t) => t[1] === 'tower-door'),
        );
        if (old.entered) assert.deepEqual(x, old);
      }
      if (x.entered) {
        assert.equal(x.at, 24 * HOUR + 15 * 60 + 60 + x.tries * 6 + 24);
        assert.ok(x.state.every((a) => a.prior === 24 * HOUR));
      }
    }
    extra += series[2].entered - series[0].entered;
  }
  assert.ok(extra > 0);
});
test('a shared initiative roll does not mean shared claw attacks', () => {
  const x = tower(91, 'paired');
  const kitchen = { m: { name: 'Gargoyle' }, tag: 'kitchen' };
  const door = { m: { name: 'Gargoyle' }, tag: 'sentry' };
  assert.equal(x.order(door), x.order(kitchen));
  const a = x.attack(kitchen, 2),
    b = x.attack(door, 2);
  const f = (d, k) => {
    d.swing(k);
    return [d.die(20), d.die(6), d.die(6)];
  };
  const v = f(a, 0);
  assert.notDeepEqual(v, f(b, 0));
  assert.notDeepEqual(v, f(a, 1));
  assert.deepEqual(v, f(a, 0));
});
test('reaction needs hand and contact, even if already capable of grappling', () => {
  const monk = () => ({ p: { cls: 'Monk', pb: 3, stat: [0, 4] }, hp: 25, react: true });
  let count = 0;
  for (let seed = 1; seed <= 128; seed++) {
    const a = monk();
    const once = freshWindow();
    flightCheck(once, [a], seed, 2, { rule: 'auto' });
    assert.ok(once.departed && a.react);
    const frame = freshWindow();
    flightCheck(frame, [a], seed, 2, { rule: 'auto', ready: [0] });
    assert.equal(frame.reactions, 1);
    assert.ok(!a.react);
    if (frame.held !== null) {
      count++;
      assert.equal(frame.dc, 15);
      assert.ok(frame.broken && !frame.departed);
      a.hp = 0;
      flightCheck(frame, [a], seed, 3, { rule: 'auto', ready: [0] });
      assert.ok(frame.departed && !frame.held);
    }
  }
  assert.ok(count > 0 && count < 128);
});
test('an escaped witness has no automatic consequence; a retreat still needs its own evidence', () => {
  const scene = {
    morganDown: true,
    escaped: true,
    confirmedWithdrawal: false,
    rivalsGone: true,
    otherMinionsGone: true,
    observed: true,
  };
  assert.ok(!safeToStay(scene));
  assert.ok(safeToStay({ ...scene, confirmedWithdrawal: true }));
  assert.ok(safeToStay({ ...scene, escaped: false }));
  for (const k of ['morganDown', 'rivalsGone', 'otherMinionsGone', 'observed'])
    assert.ok(!safeToStay({ ...scene, escaped: false, [k]: false }));
});
test('a dead healer never rejoins a party or becomes a second source of recovery', () => {
  const slots = cards.map(initial);
  slots[1] = { status: 'dead', proof: cards[1].proof, hp: 0, confirmed: true, at: 10 };
  const cfg = { ...watch(BASE), now: BASE.now };
  const y = new Recovery(cards, slots, cfg, 500);
  assert.deepEqual(
    y.actors.map((x) => x.id),
    ['0', '2', '3'],
  );
  const a = y.actors[1];
  a.hp = 2;
  assert.ok(y.pause('short'));
  assert.ok(a.hp > 2);
  assert.ok(y.pause('long'));
  assert.deepEqual(y.snapshot()[1], slots[1]);
  assert.ok(y.snapshot()[2].hp === 32);
  slots[1].at = y.now + 1;
  assert.throws(() => new Recovery(cards, slots, cfg, 500));
});
test('first aid cannot use a dead donor or resurrect the patient', () => {
  const a = { lay: 1, hp: 9, p: { cls: 'Paladin' }, prepared: new Set() };
  const b = { hp: 0, stable: true, failures: 1, successes: 2, p: { hp: 31 } };
  assert.ok(!emergency({ ...a, dead: true }, b, {}, 13, 0, 0, 1));
  assert.ok(!emergency(a, { ...b, dead: true }, {}, 13, 0, 0, 1));
  assert.ok(emergency(a, b, {}, 13, 0, 0, 1));
  assert.deepEqual([b.hp, b.failures, b.successes, b.stable, a.lay], [1, 0, 0, false, 0]);
});
test('the HP replay never spends one success twice or retries without room for a full backlash', () => {
  const plan = [
    [1, 'backlash', '0', 0, 4, 14],
    [2, 'hit-die', '0', 9, 9, 27],
    [3, 'destroy', '0', 0, 19],
  ];
  assert.deepEqual(witness(cards, cards.map(initial), plan).known, [0]);
  assert.throws(() => witness(cards, cards.map(initial), [plan[0], plan[2]]));
  assert.throws(() => witness(cards, cards.map(initial), [plan[2], plan[2]]));
});

test('class and custody, not the generic skill list, establish a tool opportunity', () => {
  const inventory = {
    Rogue: { trained: true, held: true, sleight: true, modifier: 7 },
    Artificer: { trained: true, held: true, sleight: true, modifier: 5 },
  };
  const member = (cls, dex, tools) => ({
    card: { levels: { [cls]: 5 }, trained: [], stat: [0, dex], skill: [0, 0, tools] },
  });
  const guard = member('Ref', 2, 2),
    rogue = member('Rogue', 4, 7),
    art = member('Artificer', 2, 5);
  for (const worker of [rogue, art]) {
    const edge = entrance([guard, worker], { inventory });
    assert.equal(edge.who, worker);
    assert.equal(edge.method, 'Tools');
    assert.ok(edge.aid);
    assert.equal(entrance([worker], { inventory, skill: false }).aid, false);
    assert.equal(entrance([worker], { inventory, returned: false }).method, 'Athletics');
  }
  assert.equal(entrance([guard], { inventory }).method, 'Athletics');
  assert.equal(entrance([rogue, art], { inventory, skill: false }).aid, true);
  assert.throws(() => entrance([member('Rogue', 4, 10)], { inventory }));
});

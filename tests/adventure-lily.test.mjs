import test from 'node:test';
import assert from 'node:assert/strict';
import {
  Recovery,
  initial,
  watch,
  HOUR,
  SUBJECTS,
  investigation,
} from '../strength/adventure/lily_recovery.mjs';
import { target, benefits, pull, resolve } from '../strength/adventure/lily_visit.mjs';
import { BASE, encounter, contact } from '../strength/adventure/lily_panel.mjs';

const maxima = (t, id, n, i, d) => d;
const card = (i, params = {}) => ({
  proof: 'receipt-' + i,
  hp: 32,
  dice: [8, 8, 8, 8, 8],
  ac: 14,
  trained: [],
  levels: { Ref: 5 },
  access: {},
  freeWord: false,
  mercy: false,
  life: false,
  celestial: false,
  silver: false,
  slots: [0, 0, 0],
  pact: [0, 0],
  stat: [0, 0, 2, 0, 3, 3],
  skill: [1, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2],
  ...params,
});
function team(params = {}, opts = {}) {
  const cards = [0, 1, 2, 3].map((i) => card(i, params[i]));
  const entry = cards.map(initial);
  return new Recovery(cards, entry, { ...watch(BASE), now: BASE.now }, 33, {
    audit: true,
    draw: maxima,
    ...opts,
  });
}
const room = {
  study: true,
  metGorba: true,
  metGlitter: false,
  metFalthrax: true,
  guardNeutral: true,
  kindConfession: false,
  gorbaSpoke: false,
  sawSylvarie: false,
  handedStory: false,
  traceChoice: 'identify',
  light: true,
};
const witnesses = { ...room, metGlitter: true, kindConfession: true, sawSylvarie: true };
const all = new Set(SUBJECTS);
const one = new Set(['Falthrax']);
const condition = { mode: 'repeat', inView: true, living: all, protectedSet: all };
test('no perfect knowledge from a tip, warning, or entering a dark room', () => {
  const v = investigation(room);
  assert.deepEqual(v.seen, [true, true, false, false]);
  assert.equal(target(v, new Set([0, 1]), true), -1);
  assert.equal(investigation({ ...room, light: false }).investigated, false);
  assert.equal(investigation({ ...room, guardNeutral: false }).quarters, false);
  assert.equal(investigation({ ...room, gorbaSpoke: true }).missingFounder, true);
  assert.equal(investigation({ ...room, gorbaSpoke: true }).seen[3], false);
  assert.throws(() => investigation({ ...room, kindConfession: true }));
  assert.deepEqual(investigation(witnesses).seen, [true, true, true, true]);
});
test('identification, recognition of a pattern and rescue have different receipts', () => {
  const info = investigation({ ...room, traceChoice: 'pattern' });
  assert.equal(target(info, new Set([0, 1]), false), -1);
  assert.equal(target(info, new Set([0, 1]), true), 2);
  const guessed = resolve(team(), info, condition);
  assert.deepEqual([guessed.final.identified, guessed.final.rescued, guessed.anonymous], [2, 4, 2]);
  const unknown = resolve(team(), info, { ...condition, inView: false });
  assert.equal(unknown.final.rescued, 2);
  assert.equal(unknown.reason, 'information');
  const a = benefits(all, one, all, one);
  assert.equal(a.lost, 9);
  assert.equal(a.equal, 3);
  assert.equal(benefits(one, all, new Set(), one).rescued, 0);
  assert.equal(benefits(all, all, all, one).equal, 12);
  assert.equal(benefits(all, all, all, one).lost, 12);
});
test('a fresh enquiry takes time and requires a reachable witness', () => {
  for (const [present, agrees, n] of [
    [false, false, 0],
    [true, false, 1],
    [true, true, 2],
  ]) {
    const w = team();
    const start = w.now;
    const found = contact(w, {
      personPresent: present,
      tellsStory: agrees,
      likeness: true,
      seek: 600,
      confirm: 60,
    });
    assert.equal(found.length, n);
    assert.equal(w.now - start, 600 + n * 60);
  }
  const w = team();
  w.limit = w.now + 659;
  assert.deepEqual(
    contact(w, { personPresent: true, tellsStory: true, likeness: true, seek: 600, confirm: 60 }),
    [],
  );
});
test('observed or reported danger and actual safety are different', () => {
  for (const k of ['coven', 'kitchen', 'staff', 'atDoor', 'knownSecure']) {
    assert.equal(watch({ ...BASE, [k]: false, provenUntil: BASE.now + 120 }).permitted, false);
  }
  assert.throws(() => watch({ ...BASE, staff: false }));
  assert.equal(watch({ ...BASE, reported: true }).permitted, true);
  const cards = team().cards;
  assert.equal(
    encounter(cards, cards.map(initial), { ...BASE, knownSecure: false }, 2, 'later').unresolved,
    true,
  );
  assert.equal(
    encounter(cards, cards.map(initial), { ...BASE, deadline: BASE.now + 59 }, 2, 'contact').unresolved,
    true,
  );
});
test('no duplicate hit die or free recharge at time zero; carry over damage, slots and mixed dice', () => {
  const w = team({
    0: {
      levels: { Fighter: 1, Bard: 2, Warlock: 2 },
      pact: [1, 2],
      slots: [3, 0, 0],
      dice: [10, 8, 8, 8, 8],
    },
  });
  const entry = w.snapshot();
  entry[0].slots[0] = 1;
  entry[0].hp = 4;
  entry[0].dice = [8, 10];
  entry[0].stock.pact = 0;
  entry[0].stock.wind = 0;
  entry[0].stock.song = 0;
  const y = new Recovery(w.cards, entry, { ...watch(BASE), now: BASE.now }, 44, { draw: maxima });
  assert.ok(y.pause('short'));
  const p = y.snapshot()[0];
  assert.equal(p.hp, 26);
  assert.deepEqual(p.dice, []);
  assert.equal(p.stock.wind, 1);
  assert.equal(p.stock.song, 0);
  assert.equal(p.stock.pact, 2);
  assert.equal(p.slots[0], 1);
  assert.ok(y.pause('short'));
  assert.equal(y.snapshot()[0].hp, 26);
  assert.ok(y.pause('long'));
  assert.equal(y.now, 24 * HOUR);
  assert.equal(y.snapshot()[0].hp, 32);
  assert.equal(y.snapshot()[0].stock.song, 3);
  assert.equal(y.snapshot()[0].slots[0], 3);
  assert.equal(y.snapshot()[0].dice.length, 5);
  assert.ok(y.pause('long'));
  assert.equal(y.now, 48 * HOUR);
  entry[0].dice = [10, 10];
  assert.throws(() => new Recovery(w.cards, entry, { ...watch(BASE), now: BASE.now }, 1));
  entry[0].dice = [];
  entry[0].proof = 'foreign';
  assert.throws(() => new Recovery(w.cards, entry, { ...watch(BASE), now: BASE.now }, 1));
});
test('safety and deadline cover the whole wait, not just its beginning', () => {
  for (const [kind, seconds] of [
    ['short', HOUR],
    ['long', 20 * HOUR],
  ]) {
    const q = team();
    q.limit = q.now + seconds - 1;
    q.actors[1].hp = 1;
    assert.ok(!q.pause(kind));
    assert.equal(q.actors[1].hp, 1);
    q.limit++;
    assert.ok(q.pause(kind));
    assert.equal(q.actors[1].hp, 32);
  }
});
test('interrupted rest and the first hour of an interrupted overnight rest', () => {
  for (const [kind, t, expected] of [
    ['short', 3599, 0],
    ['long', 3599, 0],
    ['long', 3600, 1],
    ['long', 3700, 1],
  ]) {
    const w = team();
    w.actors[2].hp = 1;
    assert.ok(!w.pause(kind, { stopAfter: t }));
    assert.equal(w.used.long, 0);
    assert.equal(w.used.short, expected);
    assert.equal(w.actors[2].hp, expected ? 32 : 1);
    assert.equal(w.actors[2].prior, 0);
    assert.equal(w.spend(6), false);
  }
});
test('one casting of Prayer, one benefit per eligible member per long rest', () => {
  const w = team({
    0: { levels: { Paladin: 5 }, slots: [4, 2, 0], access: { 'Prayer of Healing': 3 } },
  });
  const a = w.actors[0];
  a.hp = 3;
  a.dice = [];
  w.actors[2].hp = 7;
  w.actors[3].prayer = true;
  w.actors[3].hp = 3;
  assert.ok(w.prayer(a));
  assert.equal(a.hp, 19);
  assert.equal(w.actors[2].hp, 32);
  assert.equal(w.actors[3].hp, 3);
  assert.equal(w.used.hd, 3);
  assert.equal(w.used.seconds, 600);
  assert.ok(!w.prayer(a));
  assert.equal(a.slots[1], 1);
  assert.ok(w.pause('long'));
  assert.ok(w.prayer(a));
  assert.equal(w.used.prayer, 2);
  const s = team({ 0: { slots: [4, 2, 0], access: { 'Prayer of Healing': 3 } } });
  s.limit = s.now + 599;
  assert.ok(!s.prayer(s.actors[0]));
  assert.equal(s.used.magic, 0);
});
test('pact slot, named origin grant, personal and shared healing pools cannot duplicate payment', () => {
  const w = team({
    0: { levels: { Fighter: 5 }, freeWord: true, access: { 'Healing Word': 2 } },
    1: { levels: { Cleric: 5 }, life: true, slots: [1, 0, 0], access: { 'Cure Wounds': 3 } },
    2: { levels: { Warlock: 5 }, pact: [3, 2], celestial: true, access: { 'Cure Wounds': 4 } },
    3: { levels: { Paladin: 5 } },
  });
  const [f, c, b, p] = w.actors;
  f.hp = 1;
  assert.ok(w.single(f, f, 'Healing Word'));
  assert.equal(f.hp, 11);
  assert.ok(!w.single(f, f, 'Healing Word'));
  assert.equal(w.used.spellLevels, 0);
  f.hp = 1;
  assert.ok(w.single(c, f, 'Cure Wounds'));
  assert.equal(f.hp, 23);
  assert.equal(c.slots[0], 0);
  assert.ok(!w.single(c, f, 'Cure Wounds'));
  assert.ok(w.single(b, f, 'Cure Wounds'));
  assert.equal(b.stock.pact, 1);
  assert.equal(w.used.spellLevels, 4);
  p.hp = 20;
  assert.ok(w.power(p, p, 'lay'));
  assert.equal(p.stock.lay, 13);
  c.hp = 12;
  assert.ok(!w.power(c, c, 'spark'));
  assert.ok(!w.power(f, c, 'wind'));
  assert.ok(w.power(b, c, 'light'));
  assert.equal(b.stock.light, 5);
  assert.ok(w.pause('short'));
  assert.equal(b.stock.light, 5);
  assert.equal(b.stock.pact, 2);
  assert.equal(p.stock.lay, 13);
  assert.equal(f.stock.freeWord, 0);
  assert.throws(() => w.cast(f, 'Prayer of Healing', 1));
});
test('the same person cannot help themself or directly act under compulsion', () => {
  const w = team({ 0: { trained: ['Athletics'] } });
  for (const a of w.actors.slice(1)) a.cursed = true;
  const roomState = { done: new Set(), inView: true };
  assert.ok(pull(w, roomState, 0, { support: false }));
  assert.ok(!w.log.some((e) => e[1] === 'assist'));
  assert.throws(() => pull(w, roomState, 0, { support: false }));
  w.actors[0].cursed = true;
  assert.equal(resolve(w, investigation(witnesses), condition).reason, 'compelled');
});
test('Tactical Mind consumes a use only on a converted failure; damage stays on the worker', () => {
  for (const [value, cost, hp] of [
    [1, 0, 8],
    [11, 1, 32],
  ]) {
    const w = team(
      { 0: { levels: { Fighter: 5 } } },
      { draw: (_, __, n, i, d) => (d === 20 ? value : d) },
    );
    const roomState = { done: new Set(), inView: true };
    pull(w, roomState, 0, { support: true });
    assert.equal(w.actors[0].stock.wind, 3 - cost);
    assert.equal(w.actors[0].hp, hp);
    assert.equal(roomState.done.size, cost);
  }
});
test('same intervention prices both objectives and preserves the unfinished side', () => {
  const c = team().cards;
  for (let id = 0; id < 30; id++) {
    const x = encounter(c, c.map(initial), BASE, id, 'untilNight');
    const y = encounter(c, c.map(initial), BASE, id, 'later');
    assert.deepEqual(x.final, y.day);
    assert.ok(y.final.lost >= x.final.lost);
    assert.equal(y.final.lost, 8 * y.final.first + y.final.rescued);
    assert.equal(y.final.equal, 3 * y.final.rescued);
  }
});

// One game, one controller. Keep the diagnostic record out of every player's view.
// Each row compares an action (including an assignment or a resource reservation)
// before resolving it. Negative probes must cover the entire continuation.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
export const modes = ['parent', 'fixed', 'orders', 'team'];
let run;
const chooses = (m) => m === 'orders' || m === 'team';
const empowered = (m) => m === 'fixed' || m === 'team';
export function face() {
  return run.die;
}
export function begin(mode, key, initial = 0, die = 0) {
  assert(modes.includes(mode) && Number.isSafeInteger(initial) && initial >= 0);
  run = { mode, key, initial, die, remaining: empowered(mode) ? initial : 0, tests: [], paid: [] };
}
export function close() {
  assert(run);
  const { mode, key, initial, remaining, tests, paid } = run;
  const first = {};
  for (const other of modes) {
    const k = tests.findIndex((row) => row[3][other] !== row[3][mode]);
    if (k >= 0) first[other] = k;
  }
  assert.equal((empowered(mode) ? initial : 0) - paid.reduce((n, e) => n + e.cost, 0), remaining);
  if (mode === 'parent' || mode === 'orders') assert(!paid.length);
  run = null;
  return { key, mode, first, initial: empowered(mode) ? initial : 0, remaining, tests, paid };
}
function inspect(kind, at, seen, fn) {
  assert(run && Number.isSafeInteger(at) && at >= 0);
  const picks = {};
  for (const k of modes) {
    const value = fn(k);
    assert(typeof value === 'boolean' || typeof value === 'string' || Number.isInteger(value));
    picks[k] = value;
  }
  run.tests.push([kind, at, seen, picks]);
  return picks[run.mode];
}
function record(kind, at, cost, detail) {
  assert(empowered(run.mode) && cost >= 0 && cost <= run.remaining);
  run.remaining -= cost;
  run.paid.push({ kind, at, cost, left: run.remaining, ...detail });
}
// The original roll streams cannot be advanced by a new subclass die.
function d6(who, at, target, i) {
  for (let n = 0; ; n++) {
    const u = createHash('sha256')
      .update(JSON.stringify(['3A/healing-light/v1', run.key, who, at, target, i, n]))
      .digest()
      .readUInt32LE();
    if (u < 4294967292) return (u % 6) + 1;
  }
}
export function shapeAid(order, pc, view, candidates, protect) {
  if (
    pc.id !== 'cleric' ||
    order !== 'party' ||
    !view.spells.includes('Healing Word') ||
    !view.own.bonus ||
    !pc.actor.slots[0] ||
    candidates.length < 2 ||
    !candidates.some((c) => c.civil)
  )
    return order;
  // Only change plans if a visible civilian would actually be added.
  const ids = (k) => protect(k, true, candidates);
  const a = ids(order),
    b = ids('residents');
  if (!b.some((v) => !a.includes(v))) return order;
  return inspect('assign-aid', view.at, { a, b, wordSlots: pc.actor.slots[0] }, (m) =>
    chooses(m) ? 'residents' : order,
  );
}
export function restore(heal, who, patient, actor, target, rank, rolled, at) {
  if (who !== 'cleric') return heal(target, rolled);
  assert(Number.isInteger(rank) && rank > 0);
  const before = target.hp,
    own = actor.hp;
  const live = inspect('slot-heal', at, { who, patient, before, own, rank, rolled }, empowered);
  if (!live) return heal(target, rolled);
  const plus = 2 + rank,
    received = heal(target, rolled + plus);
  const self = actor !== target && received > 0 && actor.p.level >= 6 ? heal(actor, plus) : 0;
  record('life', at, 0, {
    who,
    patient,
    rank,
    rolled,
    before,
    own,
    plus,
    received,
    self,
    after: target.hp,
    now: actor.hp,
  });
  return received;
}
export function conserve(view, proposed, alternative) {
  if (!alternative || view.own.state.slots[0] < 2) return proposed;
  assert(
    proposed.rank === 2 &&
      alternative.rank === 1 &&
      proposed.target === alternative.target &&
      proposed.route === 'slot' &&
      alternative.route === 'slot',
  );
  const available = view.own.state.slots;
  // The prepared caster can cover the old minimum with a first-level slot:
  // 2 dice + 3 from Life vs 4 dice. Keep a first-level rescue in reserve too.
  const chosen = inspect(
    'reserve-second',
    view.now,
    { id: proposed.target, slots: available.slice(0, 2) },
    (m) => (chooses(m) ? 1 : 2),
  );
  return chosen === 1 ? alternative : proposed;
}
export function post(p, main) {
  const v = p.view('warlock').observation.visible.local;
  const knows = p.knowsRoad('warlock') && p.knowsRoad('rogue');
  if (!knows || !v.own.able || !p.view('rogue').observation.visible.local.own.able) return main;
  return inspect('cover-two-roads', p.now(), { knows, who: ['warlock', 'rogue'], pool: run.initial }, (m) =>
    chooses(m) && run.initial > 0 ? 'posts' : main,
  );
}
export function light(view, choice) {
  if (view.id !== 'warlock' || !view.own.able || !view.own.bonus || !run.initial || choice.kind === 'wait')
    return choice;
  const friends = view.allies
    .filter((a) => a.visible && a.down && !a.dead && a.distance <= 60)
    .sort((a, b) => a.distance - b.distance || a.id.localeCompare(b.id));
  if (!friends.length) return choice;
  const target = friends[0].id;
  const pick = inspect(
    'rescue-light',
    view.at,
    { target, distance: friends[0].distance, other: choice.bonus?.name ?? null },
    (m) => empowered(m) && (m === run.mode ? run.remaining : run.initial) > 0,
  );
  return pick ? { ...choice, bonus: { name: 'Healing Light', target } } : choice;
}
export function payLight(own, heal, r, t, view, ref, at) {
  const rank = Math.min(2, run.remaining, Math.max(1, r.actor.p.stat[5]));
  assert(r.id === 'warlock' && rank && r.actor.p.level === 11 && view && t.actor.hp === 0 && !t.actor.dead);
  own(
    r,
    'Healing Light',
    ref,
    () => {
      const faces = Array.from({ length: rank }, (_, i) => d6(r.id, at, t.id, i));
      const received = heal(
        t.actor,
        faces.reduce((a, b) => a + b, 0),
      );
      const bill = { target: t.id, faces, received, after: t.actor.hp };
      record('light', at, rank, bill);
      return bill;
    },
    'bonus',
  );
}
export function speaker(a, at) {
  const known = ['warlock', 'rogue'].map((id) => {
    const { actor } = a.party.actors.find((m) => m.id === id);
    const { mod, floor, adv } = actor.p;
    assert(!adv.Persuasion && !actor.exhaust && actor.hp > 0 && !actor.dead);
    return [id, mod.Persuasion, floor.Persuasion];
  });
  assert.deepEqual(known, [
    ['warlock', 11, 1],
    ['rogue', 6, 10],
  ]);
  // Compare a range of possible difficulties. This has no access to the actual DC.
  const total = (index, trained) => {
    const [, mod, floor] = known[index];
    let n = 0;
    for (const dc of [10, 15, 20, 25, 30])
      for (let f = 1; f <= 20; f++)
        for (let j = 1; j <= 12; j++) n += Number(Math.max(f, floor) + mod + (trained ? j : 0) >= dc);
    return n;
  };
  const base = total(0, false),
    plain = total(1, false),
    boost = total(1, true);
  assert(plain < base && boost > base);
  return inspect('speaker', at, { known, base, plain, boost }, (m) =>
    chooses(m) && run.initial ? 'rogue' : 'warlock',
  );
}
export function knack(who, sum, success, at, face) {
  if (who !== 'rogue' || success || !run.initial) return 0;
  if (!inspect('failed-check', at, { who, sum }, (m) => empowered(m) && run.initial > 0)) return 0;
  assert(Number.isInteger(face) && face >= 1 && face <= 12 && run.remaining > 0);
  return face;
}
export function payKnack(at, improved, die) {
  if (die) record('knack', at, Number(improved), { die, improved });
}

// This control needs an observed landing and/or a tested physical way up.
// No witness of an accessible roof is inferred from a hole visible on a GM map.
import assert from 'node:assert/strict';
import { grid, modes } from './grid_geometry.mjs';
import { face } from './outpost_gate.mjs';
import { walking } from './lily_walkout.mjs';

export const sites = {
  known: {},
  listed: { ordinaryOnly: true },
  banked: { banked: true },
  tall: { height: 35 },
  offset: { closer: false },
  obscured: { seen: false },
  lateAnchor: { known: false, inside: false },
  returnSoon: { shortClock: true },
  companions: { alliesOnly: true },
  noAnchor: { inside: false },
  short: { rope: 25 },
  easy: { holds: true },
  noFeather: { feather: false },
};
export function budget(coins, spare, held = false) {
  assert.ok([coins, spare].every((n) => Number.isSafeInteger(n) && n >= 0) && typeof held === 'boolean');
  // Rope, tinderbox and two torches, including a fresh light inside.
  const copper = 52 + (held ? 0 : 100);
  return { copper, pounds: 8, ok: coins >= 3800 + copper && spare >= 8 };
}

export function geometry(mode, env = {}) {
  const { height = 30, closer = true } = env;
  assert.ok(modes.includes(mode) && [30, 35].includes(height) && typeof closer === 'boolean');
  const rule = grid(mode);
  // Door front, a clear sight line from ten feet back or from one cell closer.
  const target = [0, 0, height];
  const distance = rule.distance([0, 10, 0], target);
  const move = distance > 30 && closer;
  const reach = move ? rule.distance([0, 5, 0], target) : distance;
  return { height, distance, move, reach };
}
export function available(person, way, env = {}) {
  const { holds = false, seen = true, free = true, voice = true, feather = true, hand = true } = env;
  const p = person;
  assert.ok(
    p.hp > 0 &&
      p.speed >= 30 &&
      p.slots.length === 3 &&
      [...p.slots, p.pact].every((n) => Number.isInteger(n) && n >= 0),
  );
  if (!free || (env.alliesOnly && p.seat === 0)) return [];
  if (holds) return [{ kind: 'climb', rank: 0, pool: 'none', p }];
  if (!['Sorcerer', 'Wizard', 'Warlock', 'Psion', 'Artificer'].includes(p.cls)) return [];
  if (p.cls === 'Artificer' && (!hand || !p.maverickTools)) return [];
  const out = [];
  for (const [spell, tier] of [
    ['Misty Step', 2],
    ['Fly', 3],
  ]) {
    const inherited = !env.ordinaryOnly && p.additional === spell;
    if ((!p.learned.includes(spell) && !inherited) || !p.names.includes(spell)) continue;
    if (
      tier === 2 &&
      (!seen || !(voice || p.cls === 'Psion') || way.reach > 30 || (p.cls === 'Psion' && !inherited))
    )
      continue;
    if (inherited && tier === 2 && env.banked && p.bank > 0) {
      out.push({ kind: spell, p, rank: 0, pool: 'charge' });
      continue;
    }
    if (tier === 3 && (!hand || p.cls === 'Artificer' || (p.cls !== 'Psion' && (!feather || !voice))))
      continue;
    if (p.cls === 'Warlock') {
      if (p.pact) out.push({ kind: spell, p, rank: 3, pool: 'pact' });
    } else {
      const j = p.slots.findIndex((n, i) => n && i + 1 >= tier);
      if (j >= 0) out.push({ kind: spell, p, rank: j + 1, pool: 'slot' });
    }
  }
  return out;
}
const tie = (seed, id, edge, j) => face(seed, 20, 'shrine-knot', id, edge, j);
export function trial(snapshot, mode, settings = {}, die = tie) {
  const {
    rope = 50,
    inside = true,
    outside = true,
    known = true,
    sturdy = true,
    clear = true,
    retrieved = true,
    spare = 8,
    light = true,
    canMeet = true,
    willing = true,
    until = settings.shortClock ? snapshot.when + 300 : null,
    coins = 4000,
    holds = false,
  } = settings;
  assert.ok(
    [inside, outside, known, sturdy, clear, retrieved, light, canMeet, willing, holds].every(
      (x) => typeof x === 'boolean',
    ),
  );
  assert.ok([25, 50].includes(rope) && (until === null || Number.isSafeInteger(until)));
  const way = geometry(mode, settings);
  let now = snapshot.at;
  const history = {
    start: now,
    method: null,
    actor: null,
    rank: 0,
    pact: 0,
    charge: 0,
    knots: 0,
    cast: null,
    roof: null,
    met: null,
    raised: null,
    safe: null,
    back: null,
    lit: 0,
    way,
  };
  const finish = (reason) => ({ ...history, reason, now });
  const spend = (seconds) => {
    assert.ok(Number.isInteger(seconds) && seconds > 0);
    if (until !== null && now + seconds > until) return false;
    now += seconds;
    return true;
  };
  if (!clear || !retrieved || !budget(coins, spare).ok) return finish('not-equipped');
  // After a minute with no progress, spend a further minute checking the
  // outside of the structure. A missing foothold is not a paid spell.
  if (!spend(60) || !spend(60)) return finish('approach');
  if (!outside || !sturdy || (known && !inside)) return finish('anchor');
  if (rope < Math.max(30, way.height) + 10) return finish('length');
  const actors = snapshot.people.flatMap((p) => available(p, way, settings));
  const knot = (p) => p.sleight ?? p.dex;
  actors.sort(
    (a, b) =>
      a.rank - b.rank ||
      Number(a.kind === 'Fly') - Number(b.kind === 'Fly') ||
      knot(b.p) - knot(a.p) ||
      a.p.seat - b.p.seat,
  );
  const pick = actors[0];
  if (!pick) return finish('no-ascent');
  const { p, kind, pool, rank } = pick;
  const slots = p.slots.slice();
  let pact = p.pact;
  if (!spend(kind === 'climb' ? 6 * Math.ceil((way.height * 2) / 30) : 6)) return finish('approach');
  if (pool === 'charge') {
    assert.ok(p.bank >= 1);
    history.charge = 1;
    history.bankLeft = p.bank - 1;
    history.cast = now;
  } else if (rank) {
    if (pool === 'pact') pact--;
    else slots[rank - 1]--;
    assert.ok(pact >= 0 && slots.every((n) => n >= 0));
    history.cast = now;
  }
  Object.assign(history, {
    rank,
    pact: Number(pool === 'pact'),
    actor: p.seat,
    method: kind,
    roof: now,
    slots,
    pactLeft: pact,
  });
  // The caster is now standing. This control ends Fly voluntarily. The
  // route in both directions must support an ordinary willing Medium person.
  const attach = (edge) => {
    for (let j = 0; j < 600; j++) {
      if (!spend(6)) return false;
      history.knots++;
      const n = die(snapshot.seed, p.seat, edge, j);
      assert.ok(n >= 1 && n <= 20);
      if (n + knot(p) >= 10) return true;
    }
    return false;
  };
  if (!spend(6) || !light || !spend(6)) return finish('no-light');
  if (!inside) {
    history.lit++;
    if (attach('outer') && spend(6 * Math.ceil((way.height * 2) / 30))) history.back = now;
    return finish('unconfirmed-inner');
  }
  history.lit++;
  if (!attach('inner')) return finish('inside');
  // 30 vertical feet at climbing pace, including a difficult 5-foot lip.
  // Have a clear line and a safe, previously examined landing. One climber
  // at a time; nobody is lifted or taken along by a personal teleport.
  const hole = 6 * Math.ceil((25 * 2 + 5 * 3) / 30);
  const path = walking(mode, 30);
  const stairs = 6 * (path.legs.below.length + path.legs.pool.length);
  if (!spend(hole) || !spend(6)) return finish('descent');
  history.lit++;
  // Land beside the statue. Pay for crossing ten feet of glass at half
  // speed, then the stairs and approach to T12. Verify actual contact.
  if (!spend(6 + stairs) || !spend(6) || !canMeet) return finish('unconfirmed');
  history.met = now;
  if (!willing || !spend(6 + stairs) || !spend(6)) return finish('no-return');
  // The rescuer climbs out to clear the opening and supervise the ascent.
  if (!spend(hole) || !spend(hole)) return finish('lift');
  history.raised = now;
  if (!spend(6) || !spend(6) || !attach('outer')) return finish('retie');
  const descent = 6 * Math.ceil((way.height * 2) / 30);
  if (!spend(descent)) return finish('outside');
  history.safe = now;
  if (!spend(descent)) return finish('rescuer');
  history.back = now;
  return finish('both-out');
}

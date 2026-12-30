// Test interventions on the same visit, never use the score as a policy input.
import assert from 'node:assert/strict';
import { HOUR, SUBJECTS, investigation, watch, Recovery } from './lily_recovery.mjs';

export const modes = [
  'unassisted',
  'hitDice',
  'early',
  'recoverable',
  'recovery',
  'support',
  'repeat',
  'nextDay',
];
const assisted = (a, skill) => a.card.trained.includes(skill);
const free = (a) => a.hp > 0 && !a.cursed;
const unhurt = (a) => a.hp > 24; // no-down capacity diagnostic, not concealed information for a live fight
const options = SUBJECTS;
const ranked = (team) =>
  team
    .filter(free)
    .sort((a, b) => b.card.skill[0] - a.card.skill[0] || b.hp - a.hp || Number(a.id) - Number(b.id));

// No unnamed portrait is secretly prioritized by its owner. Use their position
// in the description, conditional on an actually observed cure.
export function target(info, done, observed) {
  for (let i = 0; i < SUBJECTS.length; i++) if (info.seen[i] && !done.has(i)) return i;
  if (info.mayInfer && observed) for (const i of [1, 2, 0, 3]) if (!done.has(i)) return i;
  return -1;
}

export function benefits(freed, living, protectedSet, identified) {
  for (const set of [freed, living, protectedSet, identified])
    assert.ok(set instanceof Set && Array.from(set).every((k) => options.includes(k)));
  let rescued = 0,
    others = 0,
    first = 0;
  for (const k of options)
    if (freed.has(k) && living.has(k) && protectedSet.has(k)) {
      rescued++;
      if (k === 'Falthrax') first = 1;
      else others++;
    }
  // Twelfths: 9+1+1+1 or 3+3+3+3. Both derived after the same history.
  return {
    first,
    freed: freed.size,
    rescued,
    identified: identified.size,
    all: Number(rescued === 4),
    lost: first * 9 + others,
    equal: rescued * 3,
  };
}

function d20(who, party, a, tag, kind, skill) {
  const h = party.find((t) => t !== a && assisted(t, skill));
  const main = who.roll(tag, a, 20);
  const roll = h ? Math.max(main, who.roll(tag + '-help', a, 20)) : main;
  if (h) who.note('assist', h.id, a.id, skill);
  return (kind === 8 && a.card.silver ? Math.max(roll, 10) : roll) + a.card.skill[kind];
}

// All participants understand one another, and the enquirer has agreed to
// pursue the lead. A refusal cannot be rerolled simply by changing speakers.
export function ask(who, witness, dc) {
  const party = who.actors.filter((a) => a.hp > 0);
  const order = party
    .slice()
    .sort(
      (a, b) =>
        b.card.skill[8] + (b.card.silver ? 2.25 : 0) - a.card.skill[8] - (a.card.silver ? 2.25 : 0),
    );
  if (!order.length || !who.spend(60)) return null;
  const a = order[0];
  const n = d20(who, party, a, 'speak-' + witness, 8, 'Persuasion');
  who.note('speak', witness, a.id, n, n >= dc);
  return n >= dc;
}

function boost(who, workers, a) {
  if (who.now >= a.expires) a.inspired = 0;
  if (!a.inspired) {
    const bard = workers.find((x) => x !== a && x.stock.song);
    if (bard && who.now + 12 <= who.limit) {
      who.spend(6);
      bard.stock.song--;
      bard.rev++;
      a.inspired = bard.card.levels.Bard >= 5 ? 8 : 6;
      a.expires = who.now + HOUR;
      who.note('inspire', bard.id, a.id, a.inspired);
    }
  }
}

export function pull(who, room, subject, { support }) {
  const crew = ranked(who.actors);
  const a = crew.find(unhurt);
  assert.ok(a && subject >= 0 && subject < 4 && !room.done.has(subject));
  if (support) boost(who, crew, a);
  // Deliberately release Guidance after its next check. Each use is active,
  // with willing touch, voice, hands and tools confirmed at this quiet site.
  const canGuide = support && crew.find((b) => Object.hasOwn(b.card.access, 'Guidance'));
  const guide = canGuide && who.now + 12 <= who.limit;
  if (guide) {
    who.spend(6);
    who.note('guidance', canGuide.id, a.id);
  }
  if (!who.spend(6)) return false;
  const tag = 'portrait-' + subject;
  let total = d20(who, crew, a, tag, 0, 'Athletics');
  if (guide) {
    total += who.roll(tag + '-guide', a, 4);
    who.note('drop-guidance', canGuide.id);
  }
  if (total < 18 && support) {
    if (a.card.levels.Fighter >= 2 && a.stock.wind > 0) {
      const bonus = who.roll(tag + '-mind', a, 10);
      total += bonus;
      if (total >= 18) {
        a.stock.wind--;
        a.rev++;
      }
      who.note('tactical-mind', a.id, bonus, total >= 18);
      who.used.boost++;
    } else if (a.inspired && who.now <= a.expires) {
      total += who.roll(tag + '-song', a, a.inspired);
      a.inspired = 0;
      who.used.boost++;
    }
  }
  who.used.tried++;
  if (total >= 18) {
    room.done.add(subject);
    if (subject === 0 && room.inView) room.observed = true;
    who.note('destroy', a.id, subject, total);
  } else {
    const hit = who.roll(tag + '-backlash', a, 6, 4);
    a.hp -= hit;
    a.rev++;
    who.used.injury += hit;
    who.note('backlash', a.id, subject, total, hit, a.hp);
    assert.ok(a.hp > 0);
  }
  return true;
}

// All controls share the same supported path until its resources run out.
// No repeated search for better dice: heal/rest only if nobody can safely pull.
export function resolve(
  who,
  info,
  { mode, inView, living, protectedSet, follow = null, groupFirst = true },
) {
  assert.ok(modes.includes(mode) && typeof inView === 'boolean');
  const room = { done: new Set(), inView, observed: false };
  assert.ok(info.investigated || !info.seen.some(Boolean), 'no investigation');
  info = { ...info, seen: info.seen.slice() };
  let followed = false;
  const identified = new Set(options.filter((k, i) => info.seen[i]));
  const ritual = mode !== 'unassisted' && mode !== 'hitDice';
  const support = ['support', 'repeat', 'nextDay', 'early', 'recoverable'].includes(mode);
  const hours =
    mode === 'unassisted' ? 0 : ['recovery', 'support', 'hitDice'].includes(mode) ? 1 : Infinity;
  let beforeLong = null;
  let reason = 'open';
  // One possible hour consumes real HD or replenishes a real ability.
  // Unused HD support a further hour. The before-night condition also
  // checks for an expended class ability that the next hour can restore.
  let today = 0;
  for (;;) {
    if (!followed && follow && room.observed && info.seen.some((x) => !x)) {
      followed = true;
      // Only after receiving the first confirmation. No knowledge of the
      // hidden witnesses or how many people will be saved reaches the player.
      const found = follow(who);
      for (const key of found) {
        const i = SUBJECTS.indexOf(key);
        assert.ok(i >= 1, 'unproven witness');
        info.seen[i] = true;
        identified.add(key);
      }
    }
    const which = target(info, room.done, room.observed);
    if (which < 0) {
      reason = room.done.size === 4 ? 'all' : 'information';
      break;
    }
    const crew = ranked(who.actors);
    if (!crew.length) {
      reason = 'compelled';
      break;
    }
    if (crew.some(unhurt)) {
      if (!pull(who, room, which, { support })) {
        reason = 'window';
        break;
      }
      continue;
    }
    if (who.limit - who.now < 6) {
      reason = 'window';
      break;
    }
    if (mode === 'early' && today === 0 && crew.some((a) => a.dice.length) && who.pause('short')) {
      today++;
      continue;
    }
    if (
      ritual &&
      groupFirst &&
      who.actors.filter((a) => !a.prayer && a.hp < a.card.hp).length >= 2 &&
      who.actors.some((a) => who.prayer(a))
    )
      continue;
    if (ritual && who.treat(crew[0])) continue;
    if (ritual && who.actors.some((a) => who.prayer(a))) continue;
    const hasDice = crew.some((a) => a.hp < a.card.hp && a.dice.length > 0);
    if (today < hours && hasDice && who.pause('short')) {
      today++;
      continue;
    }
    // While waiting for the first lawful overnight rest, a real rechargeable
    // option may still be worth another hour after the last Hit Die is gone.
    if (
      (mode === 'recoverable' || mode === 'nextDay') &&
      who.renewable(crew) &&
      who.now + HOUR <= Math.max(...who.actors.map((a) => a.prior + 16 * HOUR)) &&
      who.pause('short')
    ) {
      today++;
      continue;
    }
    if (mode === 'nextDay' && !beforeLong) {
      const snap = { at: who.now, done: new Set(room.done), used: { ...who.used } };
      if (who.pause('long')) {
        today = 0;
        beforeLong = snap;
        continue;
      }
    }
    reason = Number.isFinite(who.limit) ? 'window' : 'further-care';
    break;
  }
  const score = (set) =>
    benefits(new Set([...set].map((i) => options[i])), living, protectedSet, identified);
  const final = score(room.done);
  if (beforeLong) beforeLong.result = score(beforeLong.done);
  return {
    final,
    day: beforeLong?.result ?? final,
    spent: { ...who.used },
    beforeLong,
    reason,
    at: who.now,
    anonymous: [...room.done].filter((i) => !info.seen[i]).length,
  };
}

export function play(cards, entry, site, seed, info, conditions, extras) {
  const safety = watch(site);
  assert.ok(safety.permitted, 'no safe room');
  const session = new Recovery(cards, entry, { ...safety, now: site.now }, seed, extras);
  const evidence = investigation(info);
  const end = resolve(session, evidence, conditions);
  return { ...end, snapshot: session.snapshot(), trace: session.log };
}

// A short, visible opportunity between entering the kitchen and first contact.
// No cooperation from a victim under compulsion. Audible casting is a separate control.
import assert from 'node:assert/strict';
import { Recovery } from './lily_recovery.mjs';
import { pull } from './lily_visit.mjs';

// A separate caster can spend their action without displacing an available
// assistant. Never create proficiency or a hand from another role.
export function availableGuide(crew, actor) {
  const active = crew.filter((b) => b !== actor && b.hp > 0 && !b.cursed);
  const canAid = (b) => b.card.trained.includes('Athletics');
  const support = active.filter(canAid);
  return active.find(
    (b) => Object.hasOwn(b.card.access, 'Guidance') && (!support.length || support.some((c) => c !== b)),
  );
}

export function entry({ floor, ward, upstairs, questions, known, seen, light, reachable }) {
  assert.ok(
    [floor, ward, upstairs, questions, known, seen, light, reachable].every(
      (t) => typeof t === 'boolean',
    ),
  );
  const trigger = ward && (upstairs || questions);
  return { trigger, canStudy: floor && !trigger && known && seen && light && reachable };
}

export function advance(cards, intro, seed, opts) {
  const { actions, move, checkMind, route } = opts;
  assert.ok(intro.entered === 1 && intro.heard && intro.state.length === 4);
  assert.ok(entry(route).canStudy && Number.isSafeInteger(move) && move >= 6 && move % 6 === 0);
  assert.ok(Number.isInteger(actions) && actions >= 0 && actions <= 3 && typeof checkMind === 'boolean');
  const party = new Recovery(
    cards,
    intro.state,
    { now: intro.at, permitted: true, until: Infinity },
    seed,
    { audit: true },
  );
  // The group has seen the dwarf in T16. The players inspect the artwork,
  // rather than learning who is depicted from the referee's index.
  party.spend(move);
  party.spend(6);
  party.note('study-T17');
  const room = { done: new Set(), observed: false, inView: false };
  const attempts = [];
  for (let i = 0; i < actions; i++) {
    if (room.done.size) break;
    const eligible = party.actors.filter((a) => a.hp > 24 && !a.cursed);
    if (!eligible.length) break;
    const now = party.now,
      marker = party.log.length;
    const actor = eligible.sort(
      (a, b) => b.card.skill[0] - a.card.skill[0] || b.hp - a.hp || Number(a.id) - Number(b.id),
    )[0];
    const source = opts.audible ? availableGuide(party.actors, actor) : undefined;
    let cast = 0;
    if (source) {
      if (room.guide?.id !== source.id || room.guide.actor !== actor.id) {
        room.guide = { id: source.id, actor: actor.id };
        party.note('guidance', source.id, actor.id);
        cast = 1;
      }
    }
    // Single active effect. Nobody carries it into combat or receives the
    // bonus from an old target. The caster cannot be the actor taking damage.
    if (!source) room.guide = null;
    assert.ok(pull(party, room, 0, { support: false, martial: checkMind, early: source }));
    assert.equal(party.now, now + 6);
    const events = party.log.slice(marker);
    const last = events.at(-1);
    const who = party.actors.find((x) => x.id === last[2]);
    assert.equal(who, actor);
    if (source) assert.ok(!events.some((e) => e[1] === 'assist' && e[2] === source.id));
    assert.ok(who && ['backlash', 'destroy'].includes(last[1]));
    let mind = 0;
    if (
      checkMind &&
      !events.some((e) => e[1] === 'tactical-mind') &&
      last[1] === 'backlash' &&
      who.card.levels.Fighter >= 2 &&
      who.stock.wind > 0
    ) {
      // The early-crisis adapter inserts Tactical Mind at failure, before
      // damage. It must never refund a rolled backlash here.
      throw new Error('unresolved martial action');
    }
    if (events.some((e) => e[1] === 'tactical-mind')) mind = 1;
    attempts.push({
      who: who.id,
      cast,
      guided: Number(!!source),
      aid: events.some((e) => e[1] === 'assist'),
      mind,
      loss: last[1] === 'backlash' ? last[5] : 0,
    });
  }
  const cutoff = intro.at + move + 6 + 6 * actions;
  assert.ok(party.now <= cutoff);
  // If the opening has time left, the study holds the contact round fixed.
  // No free recovery or reconnaissance.
  party.spend(cutoff - party.now);
  return {
    clock: party.now,
    snapshot: party.snapshot(),
    released: room.done.has(0),
    costs: party.used.injury,
    tries: attempts,
    counters: Array.from(party.counters),
    log: party.log,
  };
}

export function apply(day, advance) {
  assert.equal(day.party.length, 4);
  let paid = 0;
  for (const [i, actor] of day.party.entries()) {
    const p = advance.snapshot[i];
    assert.ok(p.hp > 0 && p.hp <= actor.hp);
    const uses = advance.tries.filter((t) => t.who === String(i) && t.mind === 1 && t.loss === 0).length;
    if (uses) {
      assert.ok(actor.wind >= uses && actor.wind - uses === p.stock.wind);
      actor.wind -= uses;
    }
    paid += actor.hp - p.hp;
    actor.hp = p.hp;
  }
  assert.equal(paid, advance.costs);
}

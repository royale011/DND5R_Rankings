// One pre-agreed head count at the bend. Every input comes from that
// character's current view or their own prior decision.
import assert from 'node:assert/strict';
export const methods = Object.freeze([
  'prior',
  'observe',
  'medic',
  'volunteer',
  'buddy',
  'patrol',
  'carry',
  'combined',
  'vigil',
]);
export function muster(policy) {
  assert.ok(methods.includes(policy));
  const looking = new Map();
  const turns = new Map(),
    sorties = new Map(),
    seenInside = new Set();
  const order = ['cleric', 'wizard', 'warlock', 'rogue'];
  return function choose(v, base, log) {
    if (['prior', 'observe', 'vigil'].includes(policy) || !v.own.able) return base;
    const { id, at, point } = v;
    if (point > 20) seenInside.add(id);
    const here = v.allies.filter((a) => a.visible && !a.dead && !a.down);
    const earlier = turns.get(id);
    const branch = sorties.get(id);
    const hurt = v.allies
      .filter((x) => x.visible && x.down && !x.dead && !x.carriedBy && x.id !== id)
      .sort((a, b) => a.distance - b.distance || a.id.localeCompare(b.id))[0];
    // One action has already been proposed by the standard policy. Keep
    // proposed aid, an ally already held, and a means of opening the door.
    if (v.rescue.passenger && ['combined', 'carry'].includes(policy) && v.phase === 'entry' && !v.door.blocked) {
      return { ...base, goal: 20, main: 'Dash', bonus: null, target: null };
    }
    if (
      v.rescue.passenger ||
      v.rescue.carriedBy ||
      ['Cure Wounds', 'stabilize', 'lift', 'unbar'].includes(base.main)
    )
      return base;
    const word = v.spells.includes('Healing Word') && v.own.bonus;
    // Give a visible injury priority when the old meeting instruction
    // has actually stalled. Never carry someone IN for an entrance point.
    if (
      ['carry', 'combined'].includes(policy) &&
      point >= 90 &&
      v.phase === 'entry' &&
      hurt &&
      base.main === 'wait' &&
      !v.foes.length
    ) {
      const prior = looking.get(id);
      looking.set(id, { at, point, patient: hurt.id });
      if (prior?.point === point && prior.patient === hurt.id && at - prior.at <= 6) {
        if (hurt.reachable && hurt.sameZone && hurt.loadMode) {
          log({ action: 'aid-before-meeting', id, target: hurt.id });
          return { ...base, main: 'lift', goal: 20, patient: hurt.id, bonus: null, target: null };
        }
        if (!hurt.reachable && !v.door.blocked && hurt.point < point) {
          log({ action: 'approach-injury', id, target: hurt.id });
          return { ...base, goal: Math.max(20, hurt.point + 5), main: 'Dodge', target: null };
        }
      }
    }
    if (policy === 'carry') return base;
    if (!branch) {
      if (point > 20 || !seenInside.has(id) || v.phase !== 'retreat') return base;
      if (earlier === undefined) {
        turns.set(id, at);
        return base;
      }
      if (at - earlier < 12 || v.allies.every((x) => x.visible)) return base;
      const leading = order.find((k) => here.some((x) => x.id === k));
      // A designated medic, a present volunteer, or a two-person check.
      const roster = ['medic', 'combined'].includes(policy)
        ? ['cleric']
        : policy === 'buddy'
          ? order.filter((k) => here.some((x) => x.id === k)).slice(0, 2)
          : [leading];
      if (!roster.includes(id)) return base;
      if (['medic', 'combined'].includes(policy) && !word && !v.spells.includes('Cure Wounds')) return base;
      sorties.set(id, { at, done: false });
      log({
        action: 'head-count',
        id,
        first: earlier,
        observed: here.map((x) => x.id),
        missing: v.allies.filter((x) => !x.visible).map((x) => x.id),
      });
      return { ...base, goal: 25, main: 'Dodge', bonus: null, target: null };
    }
    if (branch.done) return base;
    // The scout observes from the next stretch. No coordinates of missing
    // people, forced awareness of a closed gate, or second excursion on failure.
    if (point <= 20 || at - branch.at >= 36) {
      branch.done = true;
      return base;
    }
    if (hurt && word && hurt.distance <= 60) {
      log({ action: 'visible-healing-offer', id, target: hurt.id });
      return { ...base, main: 'Dodge', target: null, goal: 20, bonus: { name: 'Healing Word', target: hurt.id } };
    }
    if (hurt && word && hurt.distance > 60 && !v.door.blocked)
      return {
        ...base,
        goal: Math.min(hurt.point - 5, point + v.own.speed),
        main: 'Dodge',
        target: null,
        bonus: null,
      };
    if (hurt && hurt.approach !== null && hurt.loadMode) return base;
    if (policy === 'patrol' && !hurt && !v.foes.length && point < 50 && at - branch.at <= 6)
      return { ...base, goal: 50, main: 'Dodge', target: null, bonus: null };
    branch.done = true;
    return base;
  };
}

// Player input: only people seen in range, a real spell offer and the agreed
// priority. No exact target HP, future attacks, points or affected dice.
import assert from 'node:assert/strict';

export function protect(order, available, candidates) {
  assert.ok(['without', 'party', 'residents'].includes(order) && typeof available === 'boolean');
  const keys = new Set();
  for (const r of candidates) {
    assert.equal(Object.keys(r).sort().join(','), 'civil,feet,id');
    assert.ok(typeof r.civil === 'boolean' && typeof r.id === 'string' && !keys.has(r.id));
    assert.ok(Number.isFinite(r.feet) && r.feet >= 0 && r.feet <= 30);
    keys.add(r.id);
  }
  if (!available || order === 'without' || candidates.length < 2) return [];
  const rank = (r) => Number(r.civil !== (order === 'residents'));
  return [...candidates]
    .sort((a, b) => rank(a) - rank(b) || a.feet - b.feet || (a.id < b.id ? -1 : 1))
    .slice(0, 3)
    .map((r) => r.id);
}

// Referee checks each proposed target again before paying. A given caster
// attempts one preventive cast in this short scene; no stacking, prebuff,
// advance warning or additional rest. Leave the real grants on the actor.
export function bindAid({ order, data, offer, byId, own, range, clear, cast, now }) {
  const castBy = new Set(),
    boosted = new Set();
  function eligible(pc, r) {
    return (
      r &&
      (r.pc !== undefined || r.job === 'civilian') &&
      !boosted.has(r.id) &&
      r.actor.hp > 0 &&
      !r.actor.dead &&
      (pc === r || clear(pc, r)) &&
      range(pc, r) <= 30
    );
  }
  return function tryAid(pc, view, choice) {
    if (
      order === 'without' ||
      castBy.has(pc.id) ||
      !view.spells.includes('Aid') ||
      !view.foes.length ||
      choice.kind !== 'turn' ||
      choice.main === 'Disengage' ||
      choice.main === 'douse' ||
      choice.bonus ||
      choice.main === 'Spare the Dying'
    )
      return false;
    const menu = view.allies
      .filter((t) => t.visible && !t.dead && !t.down && eligible(pc, byId.get(t.id)))
      .map((t) => ({ id: t.id, civil: t.id.startsWith('civil-'), feet: t.distance }));
    const targets = protect(order, offer(pc.pc, 'Aid'), menu);
    if (!targets.length) return false;
    const group = targets.map((id) => byId.get(id));
    assert.ok(
      group.every((r) => eligible(pc, r)) && group.length <= 3 && new Set(group).size === group.length,
    );
    const rank = cast(pc.pc, 'Aid');
    assert.ok([2, 3].includes(rank));
    const grant = 5 * (rank - 1);
    const at = now();
    own(pc.pc, pc.id, 'Aid', data.spells.Aid.sourceRef, () => {
      const changes = group.map((r) => {
        const a = r.actor;
        const start = [a.hp, a.p.hp];
        a.p.hp += grant;
        a.hp += grant;
        boosted.add(r.id);
        return [r.id, ...pc.xy, ...r.xy, range(pc, r), ...start, a.hp, a.p.hp];
      });
      castBy.add(pc.id);
      return { rank, grant, changes, menu, expires: at + 28800, displaced: choice.main };
    });
    assert.ok(castBy.has(pc.id));
    return true;
  };
}

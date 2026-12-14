// Read-only observer. Called *after* the legacy verifier, outside the policy.
import assert from 'node:assert/strict';
export function observe({ game, party, end, people, original, coveDay, fireAt }) {
  const seat = game.party.actors.find((m) => m.id === 'warlock');
  const kind = seat.actor.p.cls;
  assert.ok(['Ref', 'Warlock'].includes(kind));
  if (kind === 'Ref') {
    assert.equal(seat.sourceInventory.length, 0);
    assert.equal(seat.actor.p.hp, 62);
    assert.deepEqual([seat.actor.p.mod.Persuasion, seat.actor.prepared.size, seat.actor.slots.length], [2, 0, 0]);
    assert.ok(!original.spells.some((c) => c[0] === seat.id));
    assert.ok(coveDay.plans.every((p) => p.id !== seat.id || p.offer === null));
  }
  const checks = end
    .filter((e) => e.adapterId === 'rally')
    .map((e) => {
      const { faces, floor, modifier, total, skill } = e.information.find((x) => x.roll).roll;
      assert.equal(skill, 'Persuasion');
      assert.equal(faces.length, 1);
      assert.equal(total, Math.max(faces[0], floor) + modifier);
      assert.equal(e.channel, 'main');
      return [faces[0], floor, modifier];
    });
  assert.ok(checks.length <= 1);
  const exits = people.map((id) => {
    const step = end.findIndex(
      (e) =>
        e.at >= fireAt && e.changes.some((c) => c.id === id && c.from !== 'fire-safe' && c.at === 'fire-safe'),
    );
    if (step < 0) return null;
    const e = end[step];
    assert.ok(e.effects.some((x) => x.kind === 'transfer' && x.ids.includes(id)));
    return [step, e.actorId, e.at];
  });
  const { stocks, spells, book, rest, relief, at } = original;
  return {
    kind,
    checks,
    exits,
    stocks,
    spells,
    book,
    rest,
    at,
    relief,
    fireAt,
    offers: coveDay.plans.map((p) => [p.id, p.at, p.zone, p.offer?.pay ?? null]),
    sales: coveDay.purchase.balance,
    crew: party.map((id) => {
      const a = game.party.actors.find((m) => m.id === id);
      return [id, a.identity, a.selection, a.actor.hp];
    }),
  };
}

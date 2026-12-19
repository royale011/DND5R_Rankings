import assert from 'node:assert/strict';
export function support(api, attack, foes) {
  const {
    ticket,
    pay,
    unit,
    able,
    visible,
    space,
    members,
    stopped,
    log,
    arrangement: { options: o },
  } = api;
  const used = new Set();
  function blast(id, ctx) {
    if (id !== 'Warlock' || !o.blast || !able(id) || !ctx.main()) return false;
    const target = foes()
      .filter((f) => visible(id, f, 120))
      .sort((a, b) => space.distance(id, a) - space.distance(id, b))[0];
    if (!target) return false;
    const a = unit(id),
      m = members.get(id);
    const invocation = m.sourceInventory.find(
      (g) => g.resource === 'Agonizing Blast' && g.acquisition?.cantrip === 'Eldritch Blast|XPHB',
    );
    const q = ticket(id, 'Eldritch Blast', 0, 'cantrip');
    assert.ok(q && invocation && a.p.level === 19 && q.t.cost.channel === 'main', 'unproved cantrip');
    ctx.spendMain('Eldritch Blast');
    if (stopped(id)) {
      log('cast-interrupted', { id, spell: 'Eldritch Blast' });
      return true;
    }
    pay(id, q);
    const bonus = a.p.stat[5];
    log('blast', {
      id,
      target,
      bonus,
      pb: a.p.pb,
      beams: 4,
      feet: space.distance(id, target),
      source: invocation.sourceRef.sourceId,
    });
    for (let i = 0; i < 4 && able(target); i++)
      attack(id, target, 'Eldritch Blast', a.p.pb + bonus, [[1, 10, bonus, 'force']], {
        ranged: true,
        shield: true,
      });
    return true;
  }
  function blink(id) {
    if (!o.blink || used.has(id) || !['Wizard', 'Warlock'].includes(id) || !unit(id).bonus || !able(id))
      return;
    const a = unit(id),
      from = space.copy(id);
    if (!a.prepared.has('Misty Step') || from.zone !== 'F1') return;
    // Same straight, visible arm only. The far room never supplies a landing.
    const points = [];
    if (from.x < -1) for (let x = from.x + 1; x <= -1; x++) points.push({ ...from, x });
    else if (Math.abs(from.x) <= 1) for (let y = from.y + 1; y <= 0; y++) points.push({ ...from, y });
    const dest = points.reverse().find((p) => space.dist(p, from) <= 30 && space.canLand(id, p));
    if (!dest || space.dist(dest, from) < 15) return;
    const q = ticket(id, 'Misty Step');
    if (!q) return;
    assert.equal(q.t.cost.channel, 'bonus');
    used.add(id);
    if (stopped(id)) {
      a.bonus = false;
      log('cast-interrupted', { id, spell: 'Misty Step' });
      return;
    }
    pay(id, q);
    assert.ok(!a.bonus);
    space.blink(id, dest);
    log('blink', { id, from, to: space.copy(id), feet: space.dist(from, dest), rank: q.t.cost.slotRank });
  }
  return { blast, blink };
}

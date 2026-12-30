// Conditional sensitivity only. No intentional killing. The decision to
// approach a casualty is independent of the answer given by its spirit.
import assert from 'node:assert/strict';
export function recall(api, D, L, ids) {
  const {
    dragon,
    space,
    visible,
    able,
    unit,
    ticket,
    pay,
    stopped,
    log,
    clock,
    arrangement: { options },
  } = api;
  let declined = false;
  function help(id, ctx, dodge) {
    const priest = id === 'Cleric';
    if (
      declined ||
      !dragon.dead ||
      dragon.bonds !== 'bound' ||
      !ctx.main() ||
      !able(id) ||
      (!priest && id !== 'Wizard') ||
      !visible(id, D, 60)
    )
      return false;
    const route = priest ? 'intervention' : 'wish';
    if (options.recovery !== 'combined' && options.recovery !== route) return false;
    const spell = priest ? 'Revivify' : 'Resurrection';
    const age = clock() - dragon.died;
    if (priest && age >= 60) return false;
    const rank = priest ? 3 : 7;
    if (!ticket(id, spell, rank, route)) return false;
    const start = space.copy(id),
      left = ctx.remaining(),
      debt = space.walk.initial(id);
    const seats = ids.filter((t) => t !== id).map((t) => [t, space.copy(t), !!unit(t).dead]);
    const pass = seats.filter((t) => !t[2]).map((t) => t[0]);
    const path = space.contact(id, D, pass, left);
    const first = space.walk.records.length,
      copy = path.slice();
    // The current central route never enters either lich's reach. Require
    // a different binding if a changed board enables a hostile interruption.
    for (const f of L)
      if (able(f)) {
        for (const p of [start, ...path]) assert.ok(space.dist(p, space.copy(f)) > 5);
      }
    ctx.walk(() => copy.shift(), pass);
    const steps = space.walk.records.slice(first);
    assert.equal(steps.length, path.length);
    const to = space.copy(id),
      feet = space.distance(id, D);
    log('approach-body', {
      id,
      target: D,
      start,
      seats,
      left,
      debt,
      steps,
      after: ctx.remaining(),
      to,
      feet,
      age,
    });
    if (feet !== 5) {
      ctx.spendMain('Dodge');
      dodge.add(id);
      return true;
    }
    assert.ok(visible(id, D, 5) && age >= 0);
    const q = ticket(id, spell, rank, route);
    assert.ok(
      q &&
        q.t.cost.duration === 6 &&
        q.t.cost.channel === 'main' &&
        q.t.cost.rank === rank &&
        q.t.cost.slotRank === (priest ? null : 9),
    );
    const a = unit(id);
    const before = [a.slots[8], !!a.di];
    ctx.spendMain(priest ? 'Divine Intervention' : 'Wish');
    // The non-slot feature is used when invoking it, even if its spell
    // fizzles. The slot used for Wish is spent only on resolution.
    if (priest) pay(id, q);
    const stoppedCast = stopped(id);
    if (!priest && !stoppedCast) pay(id, q);
    const after = [a.slots[8], !!a.di];
    const accepted = stoppedCast ? null : options.acceptReturn;
    if (accepted === false) declined = true;
    if (accepted) dragon.revive(priest ? 1 : dragon.p.hp, priest ? 0 : 4);
    log('return-attempt', {
      id,
      route,
      spell,
      rank,
      age,
      feet,
      before,
      after,
      stopped: stoppedCast,
      accepted,
      hp: dragon.hp,
      penalty: dragon.ordeal,
      free: dragon.bonds === 'unbound',
    });
    return true;
  }
  return { help };
}

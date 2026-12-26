// The caller identifies a failed check. The decision does not inspect the
// margin to the DC, the number of remaining targets or future damage.
import assert from 'node:assert/strict';
const phases = ['intro', 'search', 'trust', 'help', 'door'];
export function book(option) {
  const table = {
    old: [],
    door: ['door'],
    earlier: phases.slice(0, -1),
    mind: phases,
    open3: [],
    open10: [],
    together: phases,
    reserve: phases,
    delegate: phases,
    team: phases,
    team3: phases,
    team10: phases,
    last: phases,
    keep: phases,
  };
  assert.ok(Object.hasOwn(table, option));
  const stats = Object.fromEntries(
    phases.flatMap((k) => [
      [k + 'Roll', 0],
      [k + 'Spent', 0],
    ]),
  );
  let actor = null;
  return {
    stats,
    // Prospective die only for a worker who could use it. Never infer the
    // unknown DC. A nonzero resource opportunity cost is a contrast.
    extra(a, phase) {
      assert.ok(phases.includes(phase));
      if (!['delegate', 'team', 'team3', 'team10', 'last', 'keep'].includes(option)) return 0;
      if (option === 'delegate' && phase !== 'door') return 0;
      if (!a || a.hp <= 0 || !(a.card.levels.Fighter >= 2 && a.stock.wind > 0)) return 0;
      if (option === 'last' && phase !== 'intro' && a.stock.wind <= 1) return 0;
      return option === 'keep' && phase !== 'intro' ? 2.75 : 5.5;
    },
    get payer() {
      return actor;
    },
    attempts: ['open10', 'team10'].includes(option)
      ? 10
      : ['open3', 'together', 'reserve', 'team3', 'last'].includes(option)
        ? 3
        : 1,
    test(c, a, phase, total, dc) {
      assert.ok(phases.includes(phase) && Number.isSafeInteger(total) && Number.isSafeInteger(dc));
      if (
        total >= dc ||
        !table[option].includes(phase) ||
        a.hp <= 0 ||
        !(a.card.levels.Fighter >= 2 && a.stock.wind > 0)
      )
        return total;
      if (['reserve', 'last'].includes(option) && phase !== 'intro' && a.stock.wind <= 1) return total;
      const die = c.roll('mind-' + phase, a, 10);
      stats[phase + 'Roll']++;
      if (total + die >= dc) {
        a.stock.wind--;
        a.rev++;
        stats[phase + 'Spent']++;
        if (phase === 'door') actor = a.id;
      }
      c.note('tactical-mind', phase, a.id, die, total + die >= dc);
      return total + die;
    },
  };
}

export function settle(day, opening) {
  for (let i = 0; i < 4; i++) {
    const a = day.party[i];
    const entry = opening.snapshot[i];
    if (!opening.prepaid[i]) continue;
    assert.ok(a.wind === entry.stock.wind + opening.prepaid[i]);
    a.wind = entry.stock.wind;
  }
}

// Standalone timing and target rules for the B6 continuation. They know no
// scores, prepared spells, party assignments, future rolls or surrender policy.
import assert from 'node:assert/strict';
const HOUR = 3600;

export function fallenTarget(from, visible) {
  // The same set of visibly living actors used by the cave's targeting.
  // An inactive actor is eligible only when nobody is still fighting.
  if (visible.some((x) => x.acting)) return null;
  const range = (x) => Math.hypot(from[0] - x.xy[0], from[1] - x.xy[1]);
  return visible.filter((x) => x.down).sort((a, b) => range(a) - range(b) || a.i - b.i)[0] ?? null;
}

export function recoveryClock(actors, roll) {
  const tickets = actors.map(() => null),
    episodes = actors.map(() => 0);
  const eligible = (a) => !a.dead && a.stable && a.hp === 0;
  function observe(now) {
    assert.ok(Number.isInteger(now) && now >= 0);
    const events = [];
    for (const [i, a] of actors.entries()) {
      if (!eligible(a)) {
        if (tickets[i]) events.push({ type: 'cancel', i, at: now, ...tickets[i] });
        tickets[i] = null;
      } else if (!tickets[i]) {
        const episode = ++episodes[i],
          hours = roll(i, episode);
        assert.ok(Number.isInteger(hours) && hours >= 1 && hours <= 4);
        tickets[i] = { episode, hours, origin: now, due: now + hours * HOUR };
        events.push({ type: 'start', i, at: now, ...tickets[i] });
      }
    }
    return events;
  }
  function wake(now, heal) {
    const events = [];
    for (const [i, a] of actors.entries()) {
      const t = tickets[i];
      if (!t || t.due > now) continue;
      assert.ok(eligible(a) && t.due === now, 'skipped or cancelled recovery');
      tickets[i] = null;
      heal(a);
      assert.ok(a.hp === 1 && !a.dead && !a.stable && a.prone, 'invalid recovery');
      events.push({ type: 'wake', i, at: now, ...t });
    }
    return events;
  }
  return {
    observe,
    wake,
    next: () => Math.min(...tickets.map((t) => t?.due ?? Infinity)),
    ticket: (i) => (tickets[i] ? { ...tickets[i] } : null),
  };
}

// Only the chosen T3 route. A party has heard movement, and a guard has
// observed a hostile incursion; there is no inferred location behind a wall.
import assert from 'node:assert/strict';
import { sequence, routes } from './lily_relay.mjs';
const logs = routes();
export function plan(mode, lag, space) {
  assert.ok(
    ['square', 'alternating'].includes(mode) && [0, 1].includes(lag) && [15, 20, 25].includes(space),
  );
  const chosen = logs[mode].find(
    (z) =>
      z.place === 30 &&
      z.stair === 30 &&
      z.fly &&
      z.closed &&
      z.run &&
      z.lag === lag &&
      z.move === 1 &&
      z.travel === 3,
  );
  assert.equal(chosen.sentry, 3);
  assert.equal(chosen.received, 2);
  assert.equal(sequence(30, false, true, 'reader').turn, 2);
  const need = space - 5;
  const sentryWalk = chosen.trace.at(-1)[1];
  const morganWalk = chosen.reply.at(-1)[1];
  assert.ok(sentryWalk + need <= 120 && morganWalk + need <= 60);
  return {
    start: chosen.sentry,
    arrives: 1 + chosen.morgan - chosen.sentry,
    guardDash: sentryWalk + need > 60,
    hagDash: morganWalk + need > 30,
  };
}
const plans = new Map();
for (const mode of ['square', 'alternating'])
  for (const lag of [0, 1])
    for (const space of [15, 20, 25]) plans.set([mode, lag, space].join('/'), plan(mode, lag, space));

export function incoming(foes, mode, space) {
  assert.deepEqual(
    foes.map((z) => z.tag),
    ['Morgan', 'kitchen', 'sentry'],
  );
  const [hag, , watch] = foes,
    hp = hag.hp;
  assert.ok(hp > 0);
  // Same participation mask as the existing escape handling. The guard's
  // active target list must NEVER contain the offsite hag. Restore her once.
  hag.hp = 0;
  let pending = true,
    meeting,
    entered = 0,
    guardRush = 0,
    hagRush = 0,
    lag = 0;
  return {
    phase(id, r) {
      if (!meeting) {
        assert.ok(Number.isInteger(hag.order) && Number.isInteger(watch.order));
        // The engine breaks an initiative tie in actor order, Morgan first.
        // If Morgan has already acted when the message comes she moves next round.
        lag = Number(hag.order >= watch.order);
        meeting = plans.get([mode, lag, space].join('/'));
        assert.ok(meeting);
      }
      if (!pending) return;
      assert.ok(hag.hp === 0);
      if (id === 16 && r === meeting.arrives) {
        hag.hp = hp;
        pending = false;
        entered = r;
      }
    },
    move(e, r) {
      if (e === watch && r === 1 && meeting.guardDash) {
        guardRush++;
        return true;
      }
      if (e !== hag) return false;
      assert.ok(!pending && r >= entered);
      if (r === entered && meeting.hagDash) {
        hagRush++;
        return true;
      }
      return false;
    },
    end() {
      return !pending && !foes.some((e) => e.hp > 0);
    },
    receipt() {
      assert.ok(meeting && guardRush <= 1 && hagRush <= 1);
      return { absent: Number(pending), lag, entered, guardRush, hagRush };
    },
  };
}
// Only sort the current, visible candidate list for party targeting. Never
// reorder the encounter, change enemy rolls or choose by future flight.
export function focus(style, tie) {
  assert.ok(['kitchen', 'sentry', 'hold'].includes(style));
  let previous = null;
  const choices = [];
  return {
    choose(active, turn) {
      assert.ok(active.length && active.every((e) => e.hp > 0));
      const designated = style === 'hold' ? previous : style;
      const target = active.find((e) => e.tag === designated);
      if (!target && style === 'hold') {
        const key = (e) => tie(e.tag);
        active.sort((a, b) => key(a) - key(b) || a.tag.localeCompare(b.tag, 'en'));
      } else if (target) active.unshift(...active.splice(active.indexOf(target), 1));
      previous = active[0].tag;
      if (previous !== choices.at(-1)?.[1]) choices.push([turn, previous]);
      return false;
    },
    get plan() {
      return choices.slice();
    },
  };
}

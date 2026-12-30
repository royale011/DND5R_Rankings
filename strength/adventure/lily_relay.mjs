// CM maps 7.1 and 7.2, ground floor cell numbers count east and south.
// The stair length is a paired input, not a projection through a ceiling.
import assert from 'node:assert/strict';
import { grid, modes } from './grid_geometry.mjs';

export function report({ at, seen, arrived, acknowledged, common, code, observed, visibleNow }) {
  assert.ok(
    [seen, arrived, acknowledged, common, code, observed, visibleNow].every(
      (x) => typeof x === 'boolean',
    ),
  );
  assert.ok(Number.isSafeInteger(at) && at >= 0);
  const signal = seen && arrived && acknowledged;
  const alarm = signal && (common || code);
  return { at, alarm, investigate: signal, detail: signal && common && observed, current: visibleNow };
}
export function eye({ carried, samePlane, action, inSight }) {
  assert.ok([carried, samePlane, action, inSight].every((x) => typeof x === 'boolean'));
  return carried && samePlane && action && inSight;
}
export function shared({
  ready,
  ranges,
  slots,
  spent,
  spell,
  sees,
  understands,
  hears,
  targetFeet,
  charmable,
}) {
  assert.ok([ready, sees, understands, hears, charmable].every((x) => typeof x === 'boolean'));
  assert.ok(
    Array.isArray(ranges) && ranges.length === 3 && ranges.every((x) => Number.isFinite(x) && x >= 0),
  );
  assert.ok(['Suggestion', 'Dominate Person'].includes(spell));
  const caps = [4, 3, 3, 3, 2, 1];
  assert.ok(
    [slots, spent].every(
      (xs) =>
        Array.isArray(xs) &&
        xs.length === 6 &&
        xs.every((n, i) => Number.isInteger(n) && n >= 0 && n <= caps[i]),
    ),
  );
  assert.ok(spent.every((n, i) => n <= slots[i]));
  assert.ok(Number.isFinite(targetFeet) && targetFeet >= 0);
  if (
    !ready ||
    !sees ||
    !charmable ||
    ranges.some((d) => d > 30) ||
    targetFeet > 60 ||
    (spell === 'Suggestion' && (!understands || !hears || targetFeet > 30))
  )
    return [];
  const minimum = spell === 'Suggestion' ? 2 : 5;
  return slots.flatMap((n, i) => (i + 1 >= minimum && n > spent[i] ? [i + 1] : []));
}
const point = (x, y) => [5 * x, 5 * y, 0];
const outside = [
  [25, 15],
  [25, 16],
  [24, 17],
  [23, 18],
  [22, 19],
  [21, 20],
  [20, 20],
  [19, 20],
  [18, 20],
  [18, 21],
];
// Only a chosen traversable path. Never optimize by walking through the wall.
// Both T7 thresholds are crossed orthogonally. The tower door was left open.
export function path(place) {
  assert.ok([30, 34].includes(place));
  const steps = [...outside];
  for (let y = 22; y <= place; y++) steps.push([18, y]);
  return steps.map(([x, y]) => point(x, y));
}

export function legs(place, stair, fly, closed, run) {
  const outside = path(place);
  const foyer = [point(25, 14), point(25, 13), point(25, 12)];
  assert.ok([20, 30, 40].includes(stair) && [fly, closed, run].every((x) => typeof x === 'boolean'));
  // Count ascent along the winding path independently. Vertical rise and
  // exact pitch aren't specified. Both sides pay the full selected stair.
  // The third coordinate below is distance ALONG stairs, never an altitude for spells.
  const steps = Array.from({ length: stair / 5 }, (_, i) => [125, 60, 5 * (i + 1)]);
  const route = [...outside, ...outside.slice().reverse().slice(1), ...foyer, ...steps];
  const out = outside.length - 1;
  return { route, out, door: closed ? [10, 18] : [], fly, run };
}

// Fixed routes in a clear corridor. Closed doors were unlocked, and stay
// open after passage. First object interaction per turn is available.
// The earliest return uses a brief agreed signal. Carry the remaining movement
// after that signal, including the alternating-diagonal debt.
export function traversal(mode, route, speed, dash, doors) {
  const ruler = grid(mode);
  let i = 0;
  const trace = [];
  while (i < route.length - 1) {
    let carry = 0,
      paid = 0,
      opened = 0;
    const start = i;
    while (i + 1 < route.length) {
      const use = opened + Number(doors.includes(i + 1));
      const edge = ruler.walk([route[i], route[i + 1]], { carry });
      if (use > 2 || paid + edge.feet > speed * (1 + Number(dash && use < 2))) break;
      paid += edge.feet;
      carry = edge.carry;
      opened = use;
      i++;
    }
    assert.ok(i > start);
    trace.push([i, paid, opened]);
  }
  return trace;
}
export function windows(sentry, morgan, travel, move) {
  assert.ok([sentry, morgan, travel, move].every((x) => Number.isInteger(x) && x > 0));
  const study = travel + move + 1;
  // An arrival and a check in the same round have no established order.
  const left = (t) => Math.max(0, t - study - 1);
  const bound = (t) => Math.max(0, t - study);
  return {
    study,
    first: Math.min(sentry, morgan),
    joint: Math.max(sentry, morgan),
    firstTries: left(Math.min(sentry, morgan)),
    firstTie: bound(Math.min(sentry, morgan)),
    jointTries: left(Math.max(sentry, morgan)),
    jointTie: bound(Math.max(sentry, morgan)),
  };
}
export function routes() {
  const runs = {};
  for (const mode of modes) {
    const out = (runs[mode] = []);
    for (const place of [30, 34])
      for (const stair of [20, 30, 40])
        for (const fly of [true, false])
          for (const closed of [true, false])
            for (const run of [true, false])
              for (const lag of [0, 1]) {
                const { route, out: turn, door } = legs(place, stair, fly, closed, run);
                const trace = traversal(mode, route, fly ? 60 : 30, true, door);
                const received = trace.findIndex(([n]) => n >= turn) + 1;
                const reply = traversal(mode, route.slice(turn), 30, run, []);
                // lag=0: Morgan has not taken her turn yet; lag=1: she has.
                const morgan = received - 1 + lag + reply.length;
                const sentry = trace.length;
                // The party is just inside T13 when the sentry departs.
                const approach = traversal(mode, route.slice(2 * turn + 1), 30, false, []);
                for (const travel of new Set([approach.length, 3]))
                  for (const move of [1, 2]) {
                    out.push({
                      place,
                      stair,
                      fly,
                      closed,
                      run,
                      lag,
                      travel,
                      move,
                      received,
                      sentry,
                      morgan,
                      ...windows(sentry, morgan, travel, move),
                      trace,
                      reply,
                      approach,
                    });
                  }
              }
  }
  return runs;
}

// A clear single-file lane. Each position is one paid 5-foot step on
// a route, not a line of sight between the two map projections. One real
// unoccupied side square is required before the follower can pass.
export function sequence(stair, far, brisk, order) {
  assert.ok([20, 30, 40].includes(stair) && [far, brisk].every((x) => typeof x === 'boolean'));
  assert.ok(['solo', 'reader', 'partner'].includes(order));
  const landing = stair + 10,
    inside = landing + 15,
    work = inside + (far ? 20 : 5);
  let lead = 0,
    other = -5,
    cleared = false,
    studied = false,
    completed = false;
  const trace = [];
  for (let turn = 1; turn <= 10; turn++) {
    const acts = order === 'solo' ? ['lead'] : order === 'reader' ? ['lead', 'other'] : ['other', 'lead'];
    for (const id of acts) {
      const alone = order === 'solo',
        first = id === 'lead';
      if (first && cleared) continue;
      const start = first ? lead : other;
      const goal = first ? (alone ? work : inside + 5) : studied ? work : inside - 5;
      const limit = first || cleared ? goal : Math.min(goal, lead - 5);
      const necessary = first && !studied ? inside : goal;
      const dash = brisk && start + 30 < necessary && limit > start + 30;
      const dest = Math.min(limit, start + (dash ? 60 : 30));
      assert.ok(dest >= start);
      let step = dash ? 'dash' : 'move';
      if (first) {
        lead = dest;
        if (!studied && dest >= inside && !dash) {
          studied = true;
          step = 'identify';
        }
        if (!alone && dest === goal && studied) cleared = true;
      } else {
        other = dest;
        assert.ok(cleared || other + 5 <= Math.min(lead, inside));
      }
      // Once identified, an audible brief instruction is possible. No free
      // Help from the reader on their Study turn, no hold across initiative.
      if ((!first || alone) && studied && dest === work && step === 'move') {
        completed = true;
        step = 'attempt';
      }
      trace.push([turn, id, start, dest, step]);
      if (completed) return { turn, trace };
    }
  }
  throw Error('incomplete approach');
}

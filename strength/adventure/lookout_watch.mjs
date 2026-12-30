// B6 only. A guard knows the point they saw or heard about. No one gets a
// traveller's earlier itinerary, cover roll, inventory or intended next step.
import assert from 'node:assert/strict';
import { stream } from './contest_rounds.mjs';
import { lane } from './bearing_lane.mjs';
import { track, clear } from './dens_board.mjs';
import { route, segment, west } from './treasury_floor.mjs';
import { returnPost, profiles } from './dens_guards.mjs';

const EYES = 'vault-assassin/0',
  MAGE = 'vault-mage/0';
const groups = profiles.filter((g) => g.role.startsWith('vault-'));
const fixed = Object.fromEntries(groups.flatMap((g) => g.people.map((x) => [x.id, x.point])));
export const inSight = (p, i) => i >= 51 && i <= 74 && clear(p, track[i]);
const seat = (k) => k.split('/')[0];
export function sequence(seed) {
  const roll = stream(seed);
  const target = 1 + roll('bearing/alarm/hero', 20);
  const scores = groups.map((g) => [g.role, g.mod + roll('dens/join/' + g.role, 20)]);
  // The sighting is during a turn in progress. Finish this turn, then
  // visit the lower initiatives followed by the higher ones of the next round.
  const order = [...scores].sort((a, b) => b[1] - a[1]);
  const ring = [...order.filter((x) => x[1] < target), ...order.filter((x) => x[1] >= target)];
  return {
    target,
    scores,
    ring: ring.flatMap(([role]) => groups.find((g) => g.role === role).people.map((v) => v.id)),
  };
}
function approach(m, id, positions, known) {
  const origin = positions[id],
    friends = Object.entries(positions)
      .filter(([k]) => k !== id)
      .map(([, p]) => p);
  const goal = known >= 66 ? west : track[Math.max(56, known)];
  // The north end of the vault is reached at 56. Don't enter the dark cave.
  const path = route(m, origin, goal, { floor: 'around', occupied: friends });
  if (!path) return null;
  const part = segment(m, path, 30, 'around', friends);
  assert.ok(!part.cells.some((p) => friends.some((q) => String(p) === String(q))));
  positions[id] = part.cells.at(-1);
  return part;
}
// One cry and one radius for all listeners. Use the open passage,
// never a ruler straight through the cavern wall.
export function cry(rule, seed, from, volume) {
  const roll = stream(seed);
  const ds = [roll('lookout/call', 6), roll('lookout/call', 6)];
  const radius = (ds[0] + ds[1]) * { local: 0, voice: 10, shout: 50 }[volume];
  assert.ok(Number.isSafeInteger(radius));
  const path = route(rule, from, west, { floor: 'around' });
  assert.ok(path);
  const listeners = [];
  for (const role of profiles.filter((x) => x.role.startsWith('cave-'))) {
    for (const p of role.people) {
      let best = null;
      for (let j = 80; j <= 101; j++) {
        if (!lane(p.point, track[j], j)) continue;
        const feet = rule.walk(path.concat(track.slice(67, j + 1))).feet;
        const carry = rule.walk(path.concat(track.slice(67, j + 1))).carry;
        const price = feet + rule.cost(track[j], p.point, carry).feet;
        if (!best || price < best[1]) best = [j, price];
      }
      assert.ok(best);
      listeners.push([p.id, ...best, best[1] <= radius]);
    }
  }
  return { from, path, ds, radius, listeners };
}
export function lookout(h, form, world, traveler = 'wizard') {
  const { clock, rule, seed } = h;
  const cfg = h.situation.lookout;
  const order = sequence(seed);
  let initial = null,
    expiry = null,
    current = null,
    alarm = null,
    backAt = 0;
  const windows = [];
  function prepare(first) {
    assert.equal(initial, null);
    const history = first.visit;
    const home = returnPost(rule, { first: { prior: first } }, clock());
    const inspected = history.turns.find(
      (v) => v.action === 'search' && v.phase === 'out' && String(v.cells.at(-1)) === '305,230,0',
    );
    // A recent unexplained opening is a reason to check magic, not a
    // grant of knowledge of the missing sapphire. A habitual watch is a control.
    const prior = history.cue && inspected && first.log.opened && !history.alarm;
    const prep = cfg.prep === 'always' || (cfg.prep === 'door' && prior);
    const last = Math.max(0, ...history.assignments.map((x) => x.due), ...home.map((x) => x.at));
    initial = {
      home,
      prior: !!prior,
      inspect: inspected ? [inspected.id, inspected.at] : null,
      at: clock(),
      cast: null,
    };
    if (prep) {
      // Reserve one turn to pass on the observation. Never retroactively
      // cast from knowledge that a particular creature is going to appear.
      initial.cast = cfg.prep === 'always' ? 600 * Math.floor(clock() / 600) : last + 12;
      expiry = initial.cast + 600;
    }
  }
  function seen(i, dir, dc) {
    assert.ok(initial);
    if (current || alarm || windows.some((x) => x.dir === dir)) return;
    assert.ok(dc <= 16 && inSight(fixed[EYES], i));
    // First sight at an opening. The witness cannot see into darkness.
    current = { at: clock(), i, dir, dc, observer: EYES, trail: [i] };
  }
  function along(i) {
    if (current && current.trail.at(-1) !== i && inSight(fixed[EYES], i)) current.trail.push(i);
  }
  function close(s, i) {
    if (!current) return false;
    const w = current;
    current = null;
    const end = clock(),
      due = s.session.nextOwnTurnAt(traveler);
    assert.ok(end === w.at && due === end + 6 && backAt <= end);
    assert.ok(!initial.cast || initial.cast <= end);
    const position = structuredClone(fixed),
      fromDark = w.i === 51 && w.trail[1] === 52;
    const repeat = windows.some(
      (v) =>
        fromDark && v.i >= 66 && v.trail.at(-1) < 66 && v.observer === w.observer && end - v.at <= 600,
    );
    const direct = w.dc <= 14 ? w.trail.filter((j) => inSight(fixed[MAGE], j)).at(-1) : null;
    w.direct = direct ?? null;
    const last = w.trail.at(-1);
    let signal = null;
    w.turnEnd = i;
    w.fromDark = fromDark;
    w.repeat = repeat;
    w.turns = [];
    const reveal = cfg.detect === 'inclusive' || form.wizard || form.canHide();
    function check(id, at) {
      const pos = position[id],
        row = {
          id,
          at,
          from: pos,
          known: null,
          motion: null,
          see: false,
          feet: null,
          action: null,
          aid: null,
        };
      w.turns.push(row);
      if (id !== EYES && signal === null && !(id === MAGE && direct)) return;
      const observer = id === EYES;
      const known = inSight(pos, i) ? i : observer ? last : (signal ?? direct);
      row.known = known;
      if (observer) {
        signal = known;
        row.aid = known;
      }
      // Only a responding observer or mage moves. A blocked line is not
      // a free update of the last known square.
      if (!observer && id !== MAGE) return;
      const range = inSight(pos, i) ? rule.distance(pos, track[i]) : null;
      if (cfg.mobile && (range === null || (!observer && range > 30)))
        row.motion = approach(rule, id, position, known);
      row.see = inSight(position[id], i);
      if (row.see) row.feet = rule.distance(position[id], track[i]);
      if (observer) {
        if (!row.see) {
          row.action = 'look-at-opening';
          return;
        }
        row.action = 'search';
        // Search is an opportunity to assess unusual behaviour. The
        // generous control gives that assessment every benefit of the doubt.
        if (cfg.infer === 'positive' || (cfg.infer === 'repeat' && repeat))
          row.reason = repeat ? 'repeat' : 'behaviour-control';
      } else if (!expiry || at >= expiry) {
        row.action = 'cast';
        expiry = at + 600;
      } else if (row.see && row.feet <= 30) {
        // Mage Armor is already present. Sensing magic in the room is
        // insufficient. This observer must actually spend the Magic action.
        row.action = 'aura';
        if (reveal) row.reason = 'visible-aura';
      } else row.action = 'watch';
      if (row.reason)
        alarm = {
          at,
          id,
          reason: row.reason,
          remaining: order.ring.slice(w.turns.length),
          positions: structuredClone(position),
          call: cry(rule, seed, position[id], cfg.sound),
        };
    }
    w.before = expiry;
    for (const id of order.ring) {
      const at = order.scores.find((x) => x[0] === seat(id))[1] >= order.target ? due : end;
      if (at > clock()) s.session.advanceTo(at);
      world(() => check(id, at));
      if (alarm) break;
    }
    w.after = expiry;
    windows.push(w);
    // Only an undisturbed later pass can reuse the regular posts. Check
    // the time to return rather than placing anyone instantly at home.
    backAt = Math.max(...w.turns.map((z) => z.at + (z.motion ? 6 : 0)));
    return !!alarm;
  }
  return {
    prepare,
    seen,
    along,
    close,
    decision: () => alarm,
    report: () => structuredClone({ initial, order, windows, alarm }),
  };
}

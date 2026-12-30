// Map 7.1 cell indices start at (39,63) with 64px pitch. Map 7.2 starts at
// (41,49) with 70px pitch. The stair lines use walking distance, NOT altitude.
import assert from 'node:assert/strict';
import { grid, modes } from './grid_geometry.mjs';
import { face } from './outpost_gate.mjs';

const center = ([x, y]) => [x * 5, y * 5, 0];
const fromDoor = [
  [25, 15],
  [25, 16],
  [24, 17],
  [23, 18],
  [22, 19],
  [21, 20],
];
for (let x = 20; x >= 11; x--) fromDoor.push([x, 20]);
for (let y = 19; y >= 14; y--) fromDoor.push([11, y]);
const path = [[25, 12], [25, 13], [25, 14], ...fromDoor];
const glass = [
  [11, 14],
  [11, 13],
  [11, 12],
  [11, 11],
  [11, 10],
  [10, 10],
  [10, 9],
  [10, 8],
  [10, 7],
];
const room = [
  [19, 6],
  [20, 6],
  [20, 7],
  [21, 7],
];
const pool = [
  [9, 3],
  [9, 4],
];
export function walking(mode, stairs, covered = false) {
  assert.ok(modes.includes(mode) && [20, 30, 40].includes(stairs) && typeof covered === 'boolean');
  const route = grid(mode);
  const line = (points, speed) => {
    const cells = points.map(center);
    const trace = route.actions(cells, speed).map((group) => route.walk(group).feet);
    assert.ok(trace.every((t) => t <= speed));
    return trace;
  };
  const stair = Array.from({ length: 1 + stairs / 5 }, (_, i) => [i, 0]);
  // Regroup at landings; the route is available only with clear passage
  // and room to regroup. No movement carried through an intervening stop.
  const legs = {
    room: line(room, 30),
    down: line(stair, 30),
    grounds: line(path, 30),
    glass: line(glass, covered ? 30 : 15),
    below: line(stair, 30),
    pool: line(pool, 30),
    out: line(pool.toReversed(), 30),
    up: line(stair, 30),
    back: line(glass.toReversed(), 15),
  };
  const rounds = (...keys) => 6 * keys.reduce((total, k) => total + legs[k].length, 0);
  const reach = rounds('room', 'down', 'grounds');
  const meet = 6 + rounds('glass', 'below', 'pool') + 6;
  const escort = 6 + rounds('out', 'up', 'back');
  return { legs, reach, meet, escort };
}

export function supplies({ coins, held, retrieved, spare, fire }) {
  assert.ok(
    [coins, spare].every((q) => Number.isSafeInteger(q) && q >= 0) &&
      [held, retrieved, fire].every((x) => typeof x === 'boolean'),
  );
  // Copper pieces and pounds. A separate pre-departure purchase condition.
  const charge = held ? 0 : 51;
  const enough = coins >= 3800 + charge && spare >= 2;
  return { canLeave: enough, paid: enough ? charge : 0, ready: enough && retrieved && fire };
}

export function crewAt(people, when) {
  assert.ok(people.length === 4 && Number.isInteger(when));
  const crew = [];
  for (const [id, p] of people.entries()) {
    if (p === null) continue;
    const [hp, skill, help, spell, wind, fighter, song, bard, inspiration, until, speed] = p;
    assert.ok(hp > 0 && speed >= 30 && [skill, wind, inspiration, until, song].every(Number.isInteger));
    assert.ok([help, spell, fighter].every((n) => n === 0 || n === 1) && wind >= 0 && song >= 0);
    crew.push({
      id,
      hp,
      skill,
      trained: !!help,
      spell: !!spell,
      wind: fighter ? wind : 0,
      song,
      bard,
      inspiration: until > when ? inspiration : 0,
      until,
    });
  }
  assert.ok(crew.length > 0);
  return crew;
}
function candidates(crew, a) {
  const helpers = crew.filter((t) => t !== a && t.trained);
  const dedicated = crew.find(
    (t) => t !== a && t.spell && (!helpers.length || helpers.some((b) => b !== t)),
  );
  const guide = dedicated ?? crew.find((t) => t.spell);
  return { a, helper: helpers.find((h) => h !== dedicated), guide, dedicated };
}
export function chooseCrew(crew, spend) {
  assert.ok(crew.length && typeof spend === 'boolean');
  const rating = ({ a }) => a.skill + (spend && a.wind ? 5.5 : 0);
  return crew
    .map((a) => candidates(crew, a))
    .sort(
      (a, b) =>
        rating(b) - rating(a) ||
        Number(!!b.helper) - Number(!!a.helper) ||
        b.a.hp - a.a.hp ||
        a.a.id - b.a.id,
    )[0];
}
const trialDie = (seed, tag, id, t, faces) => face(seed, faces, 'T11', tag, id, t);
export function force(people, when, seed, { spend = false, guest = false, draw = trialDie } = {}) {
  assert.ok([spend, guest].every((s) => typeof s === 'boolean'));
  const crew = crewAt(people, when);
  const result = {
    seconds: 0,
    tries: 0,
    casts: 0,
    helped: 0,
    mind: 0,
    wind: 0,
    given: 0,
    used: 0,
    possible: false,
    opened: false,
    local: false,
    actor: -1,
  };
  let expires = 0,
    rolls = [0, 0, 0, 0, 0],
    pending = null;
  const plan = chooseCrew(crew, spend);
  result.best = plan.a.skill;
  result.canGuide = !!plan.guide;
  // This bound only identifies a zero-probability path for recording.
  // Nobody's choice is made using a hidden difficulty or a future die.
  result.possible = plan.a.skill + (plan.guide ? 4 : 0) >= 0;
  while (result.seconds < 3600) {
    // Try one minute with the original crew before requesting help.
    if (guest && plan.a.skill < 0 && result.seconds === 60) {
      result.seconds += 6;
      crew.push({
        id: 4,
        hp: 4,
        skill: 0,
        trained: false,
        spell: false,
        wind: 0,
        song: 0,
        bard: 0,
        inspiration: 0,
        until: 0,
      });
      continue;
    }
    const { a, helper, guide, dedicated } = crew.at(-1).id === 4 ? chooseCrew(crew, spend) : plan;
    const clock = when + result.seconds;
    if (a.until <= clock) a.inspiration = 0;
    // Preserve limited resources when there is no further danger. A separate
    // policy budgets a personal boost or asks for one inspiration before trying.
    if (spend && !a.wind && !a.inspiration && !result.given) {
      const donor = crew.find((v) => v !== a && v.song > 0);
      if (donor) {
        donor.song--;
        result.given++;
        result.seconds += 6;
        a.inspiration = donor.bard >= 5 ? 8 : 6;
        a.until = clock + 3606;
        continue;
      }
    }
    if (guide && (clock >= expires || pending !== a.id)) {
      result.casts++;
      expires = clock + 60;
      pending = a.id;
      if (!dedicated) {
        result.seconds += 6;
        continue;
      }
    }
    result.actor = a.id;
    result.local ||= a.id === 4;
    result.seconds += 6;
    const roll = (tag, faces) => {
      const x = draw(seed, tag, a.id, rolls[a.id], faces);
      assert.ok(Number.isInteger(x) && x >= 1 && x <= faces);
      return x;
    };
    const die = roll('check', 20);
    let total = (helper ? Math.max(die, roll('help', 20)) : die) + a.skill;
    if (helper) {
      result.helped++;
      assert.notEqual(dedicated?.id, helper.id);
    }
    if (guide) total += roll('guidance', 4);
    if (total < 20 && spend) {
      if (a.wind > 0) {
        result.mind++;
        total += roll('mind', 10);
        if (total >= 20) {
          a.wind--;
          result.wind++;
        }
      } else if (a.inspiration && a.until > clock) {
        total += roll('song', a.inspiration);
        a.inspiration = 0;
        result.used++;
      }
    }
    result.tries++;
    rolls[a.id]++;
    if (total >= 20) {
      result.opened = true;
      return result;
    }
    // A provably ineffective repeat can be stopped for the audit only
    // when there is no future policy change. It never grants an opening.
    if (!result.possible && !guest && (!spend || (!a.wind && !a.inspiration && result.given)))
      return result;
  }
  return result;
}

export function finish(path, start, forced, { clear, light, contact, willing, deadline = null }) {
  assert.ok([clear, light, contact, willing].every((t) => typeof t === 'boolean'));
  assert.ok(Number.isInteger(start) && start >= 0 && (deadline === null || Number.isInteger(deadline)));
  const limit = deadline ?? Infinity;
  const res = { atDoor: null, open: null, met: null, safe: null };
  if (!clear || start + path.reach > limit) return res;
  res.atDoor = start + path.reach;
  if (!forced.opened || res.atDoor + forced.seconds > limit) return res;
  res.open = res.atDoor + forced.seconds;
  if (!light || !contact || res.open + path.meet > limit) return res;
  res.met = res.open + path.meet;
  if (willing && res.met + path.escort <= limit) res.safe = res.met + path.escort;
  return res;
}

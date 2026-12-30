// A return through the vault and beneath the plank. Retain the open doors
// and finish the earlier investigator's walk using the same floor graph.
import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import { route, segment } from './treasury_floor.mjs';
import { stream } from './contest_rounds.mjs';
import { track, door, cove, toFeet, clear, source } from './dens_board.mjs';
const coast = JSON.parse(readFileSync(new URL('./treasury_approach.json', import.meta.url)));
const posts = [
  [52, 53],
  [52, 54],
  [53, 54],
  [54, 54],
  [54, 53],
  [55, 53],
  [54, 52],
].map(toFeet);
const groups = [
  ['vault-pirate', posts.slice(0, 4), 5, 11, 2, 5, 20, 60, 1, 4, 3, 'physical'],
  ['vault-mage', posts.slice(4, 6), 2, 14, 3, 6, 120, 120, 3, 8, 3, 'force'],
  ['vault-assassin', posts.slice(6), 10, 16, 3, 7, 80, 320, 1, 8, 4, 'poison'],
  ['cave-pirate', coast.pirates.map(toFeet), 5, 11, 2, 5, 20, 60, 1, 4, 3, 'physical'],
  ['cave-captain', coast.pier.map(toFeet), 7, 15, 3, 7, 30, 90, 2, 10, 4, 'physical'],
  ['cave-crocodile', [toFeet(coast.crocodile)], -1, 10, 1, 8, 5, 5, 3, 10, 5, 'physical'],
];
const profiles = groups.map(
  ([name, cells, mod, passive, attacks, bonus, normal, range, n, sides, add, type], i) => ({
    role: name,
    index: 7 + i,
    mod,
    passive,
    people: cells.map((point, k) => ({
      id: name + '/' + k,
      post: name.split('-')[0],
      point,
      name,
      attacks,
      bonus,
      normal,
      range,
      n,
      sides,
      add,
      type,
      hp: 1,
      ac: 1,
      pc: false,
      station: true,
    })),
  }),
);
export function returnPost(rule, previous, now) {
  const log = previous.first.prior.visit;
  const moves = [];
  for (const job of log.assignments) {
    assert.ok(job.state === 'back' || job.state === 'home');
    if (job.state === 'home') continue;
    let pos = log.turns.findLast((x) => x.id === job.id).cells.at(-1);
    const friends = posts.filter((p) => String(p) !== String(job.origin));
    for (let at = job.due; String(pos) !== String(job.origin); at += 6) {
      assert.ok(at <= now && moves.length < 8);
      const path = route(rule, pos, job.origin, { floor: 'around' });
      const leg = segment(rule, path, 30, 'around', friends);
      assert.ok(leg.feet > 0);
      pos = leg.cells.at(-1);
      moves.push({ at, who: job.id, ...leg });
    }
  }
  return moves;
}
export function watchExit(h, access, rider, trace, position) {
  const b = access.current,
    unit = () => b().by(rider),
    a = () => unit().actor,
    cfg = h.situation.dens;
  const random = stream(h.seed);
  let tried = false,
    dc = null,
    turn = null,
    glow = false;
  const entered = new Set(),
    roster = [],
    roles = structuredClone(profiles);
  function visible(guard, index) {
    if (guard.post === 'vault') return index >= 45 && index <= door && clear(guard.point, track[index]);
    // Same ground lane as the Guide. No sight through the north bend or
    // through the rock east of the last lit stretch.
    return index >= 80 && index < 111;
  }
  function cue(post, i, why, who) {
    if (entered.has(post)) return;
    entered.add(post);
    const group = roles.filter((v) => v.role.startsWith(post + '-'));
    const arrivals = group.map(({ role, mod, index }) => {
      const die = random('dens/join/' + role, 20);
      return { role, mod, index, die, total: die + mod };
    });
    roster.push(...arrivals);
    trace('alert', { post, i, why, who, arrivals });
    dc = null;
  }
  function observe(i, torch) {
    if (i < 42 || i === cove || !unit().hp) return;
    if (torch && i >= 42 && i < 47) glow = true;
    for (const row of roles) {
      const post = row.people[0].post;
      if (entered.has(post)) continue;
      for (const v of row.people) {
        if (!visible(v, i) || (!torch && i < 51)) continue;
        const point = h.rule.distance(v.point, unit().point);
        const focus = cfg.posts === 'posted' || (cfg.posts === 'light' && glow && post === 'vault');
        const noise =
          5 *
          (random('quiet/' + v.id + '/' + i + '/1', 6) + random('quiet/' + v.id + '/' + i + '/2', 6));
        const found =
          dc === null
            ? 'visible'
            : focus
              ? 'watch'
              : row.passive >= dc && point <= noise
                ? 'heard'
                : null;
        if (found) {
          cue(post, i, found, v.id);
          break;
        }
      }
    }
    if (i === 111) trace('entrance', { i, hidden: dc !== null, warning: dc === null });
  }
  const hide = h.action(
    'dens-hide',
    source,
    (o) => {
      if (
        tried ||
        rider !== o.actorId ||
        turn !== rider ||
        !h.channelFree(rider, 'main') ||
        position() !== 45
      )
        return [];
      const t = unit();
      if (
        b().foes.some((v) => v.hp && b().eyes(v, t)) ||
        roles.some((group) => group.people.some((v) => visible(v, 45)))
      )
        return [];
      return [{}];
    },
    () => {
      const r = a(),
        power = r.p.cls === 'Barbarian' && r.rageOn;
      const mod = r.p.mod.Stealth + (power ? r.p.stat[0] - r.p.stat[1] : 0);
      const bias = Number(!!power) - Number(!!unit().densPoison);
      const ds = Array.from({ length: bias ? 2 : 1 }, () => random('dens/cover', 20));
      return {
        ok: true,
        apply: true,
        payload: { mod, bias, ds, total: mod + (bias > 0 ? Math.max(...ds) : Math.min(...ds)) },
      };
    },
    (ctx, { payload: result }) => {
      tried = true;
      dc = result.total >= 15 ? result.total : null;
      trace('hide', { ...result, key: ctx.actionId, dc });
    },
  );
  function act(v) {
    const t = unit(),
      i = position(),
      rule = h.rule;
    if (!t.hp || !visible(v, i) || t.escaped) return;
    const feet = rule.distance(v.point, t.point);
    // This post defence does not pursue beyond the room. The crocodile
    // stays at the pool edge. An active interception is a separate case.
    if (feet > v.range) {
      trace('out-of-range', { id: v.id, i, feet });
      return;
    }
    for (let k = 0; k < v.attacks && t.hp; k++) {
      trace('volley', { id: v.id, i, point: v.point, feet, long: feet > v.normal, k });
      b().swing(v, t, v.name, v.bonus, v.n, v.sides, v.add, {
        ranged: true,
        far: feet > v.normal,
        venom: v.type === 'poison',
        blunt: v.type !== 'force',
      });
    }
  }
  return {
    observe,
    act,
    hide,
    hideNow: () => !tried && position() === 45 && cfg.posts !== 'run',
    active: (id) => {
      turn = id;
    },
    orders: () => roster,
    groups: () => Object.fromEntries(roles.map((v) => [v.role, v.people])),
    visible,
    report: () => ({ tried, dc, glow, roster }),
  };
}

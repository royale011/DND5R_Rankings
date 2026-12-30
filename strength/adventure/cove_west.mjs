// Local room and party state for one conditional path to the first gem.
import assert from 'node:assert/strict';
import { isDeepStrictEqual as equal } from 'node:util';
import { visit, passable } from './cove_routes.mjs';
import { attention } from './cove_attention.mjs';
import { rule } from './grid_rule.mjs';

const W = 'warlock',
  G = 'rogue',
  spell = 'Invisibility';
const points = visit(['shore', 'west', 'vault']);
const names = new Map([
  ['75,94', 'cove'],
  ['68,89', 'B1'],
  ['48,82', 'B2'],
  ['47,49', 'west-bank'],
  ['48,49', 'west-opening'],
  ['60,46', 'B6-door'],
  ['61,46', 'side-opening'],
  ['63,46', 'B6-room'],
]);
const path = points.map(([x, y], i) => names.get([x / 5, y / 5].join(',')) ?? 'track-' + i);
export const lane = Object.freeze(path);
const index = (z) => lane.indexOf(z);
const door = index('B6-door'),
  start = index('west-bank'),
  lip = index('west-opening');
export const westCost = (a, b, debt) =>
  index(a) >= 0 && index(b) >= 0 ? rule.cost(points[index(a)], points[index(b)], debt) : null;
export function westMap(coords, paths) {
  assert.ok(new Set(lane).size === points.length && passable(rule, points));
  for (let i = paths.length - 1; i >= 0; i--)
    if (paths[i].slice(0, 2).some((z) => /^B[1-9]/.test(z))) paths.splice(i, 1);
  for (const [i, z] of lane.entries()) {
    coords[z] = points[i];
    if (i) paths.push([lane[i - 1], z, rule.distance(points[i - 1], points[i])]);
  }
}
export function westRoom(h) {
  const {
    seed,
    mode,
    member,
    at,
    able,
    clock,
    action,
    operation,
    channelFree,
    leaseFor,
    objectChannels,
    clean,
    hidden,
    guards,
    alarm,
    stop,
    opened,
  } = h;
  const room = attention({ seed, table: mode.table, rule, guards, screen: mode.screen });
  const cast = () => member(W).actor;
  let veil = null,
    west = false,
    picks = 0,
    outbound = true,
    halted = false;
  const mapLog = [];
  const sideOf = (i) =>
    i <= lip + (mode.table === 'wider' ? 5 : 4)
      ? 'west'
      : i >= door + 2
        ? 'inside'
        : i >= door - 2
          ? 'lock'
          : 'cross';
  const price = (id) => {
    const m = member(id);
    return m.sourceInventory
      .filter((g) => g.resource === spell && g.families?.includes('slot') && m.actor.prepared.has(spell))
      .flatMap((g) => {
        const claim = { spell, route: 'slot', grantId: g.grantId };
        return m.io
          .enumerate({ actorId: id, claim }, m.io.snapshot())
          .filter((d) => d.cost.rank === 2 && d.cost.duration === 6 && d.cost.channel === 'main')
          .map(() => ({ target: G, claim: { ...claim, rank: 2 } }));
      });
  };
  const options = (o) =>
    mode.veil &&
    !veil &&
    o.actorId === W &&
    at(W) === 'cove' &&
    at(G) === 'cove' &&
    able(W) &&
    able(G) &&
    !cast().con &&
    leaseFor(W) &&
    channelFree(W, 'main')
      ? price(W)
      : [];
  const cover = operation('west-veil', 'XPHB:Invisibility', {
    propose: options,
    precheck(o, d) {
      assert.ok(options(o).some((t) => equal(t, clean(d))));
      return {
        channel: 'main',
        duration: 0,
        occupancy: 0,
        turn: leaseFor(W).token,
        payment: { timing: 'start', claim: d.claim },
      };
    },
    resolve(ctx) {
      assert.ok(ctx.paid && cast().con === spell && ctx.attempt.target === G && at(G) === at(W));
      return { ok: true, apply: true };
    },
    apply(ctx) {
      hidden.delete(W);
      veil = {
        who: W,
        to: G,
        at: clock(),
        until: clock() + 3600,
        grant: ctx.attempt.claim.grantId,
        token: ctx.actionId,
      };
    },
  });
  function magic() {
    return !!veil && clock() < veil.until && able(W) && cast().con === spell;
  }
  const open = action(
    'west-open',
    'DrDe-BtS:2bb',
    (o) =>
      o.actorId === G && at(G) === 'west-bank' && !west && able(G)
        ? objectChannels(o).map((channel) => ({ channel }))
        : [],
    () => ({ ok: true, apply: true }),
    () => {
      west = true;
    },
  );
  const valid = (e) => {
    const a = index(e.from),
      b = index(e.to);
    if (a < 0 || b < 0) return true;
    if (Math.min(a, b) === start) return west;
    if (Math.min(a, b) === door) return opened();
    return true;
  };
  function state(i) {
    return {
      at: clock(),
      point: points[i],
      area: sideOf(i),
      magic: magic(),
      dc: hidden.get(G)?.dc ?? null,
    };
  }
  function found(method) {
    if (halted) return;
    hidden.delete(G);
    halted = true;
    stop(method);
  }
  function begin(id) {
    const i = index(at(id));
    if (id !== G || !west || i < 0 || halted) return;
    if (room.respond(state(i))) found('B6');
  }
  function commit(id, d, token) {
    if (id !== G || halted) return;
    const i = index(at(id));
    if (i < 0) return;
    const op = d.adapterId;
    mapLog.push([clock(), i, op, token, d.channel]);
    if (op === 'move' && ['B1', 'B2'].includes(at(G))) {
      // Conditional outside approach: a glimpse, no posted watch or
      // earlier alert. Same hidden roll at both stations, no free re-hide.
      const passive = at(G) === 'B1' ? 13 : 15;
      const score = hidden.get(G)?.dc;
      if (score === undefined || score <= passive) {
        found(at(G));
        return;
      }
    }
    if (i < start || !west) return;
    if (op === 'take') outbound = false;
    const key = {
      'west-open': 'west',
      unlock: 'pick',
      'open-door': 'swing',
      take: 'lift',
      move: 'step',
    }[op];
    if (!key) return;
    const noise =
      key === 'pick' ? 'lock/' + ++picks : key === 'step' ? (outbound ? 'enter' : 'leave') : key;
    room.commit({ ...state(i), key, noise });
    if (room.alarmed()) found('B6');
  }
  return {
    begin,
    commit,
    valid,
    adapters: [cover, open],
    report: () => ({ veil, west, opened: opened(), mapLog, ...room.report(), contact: alarm() }),
  };
}

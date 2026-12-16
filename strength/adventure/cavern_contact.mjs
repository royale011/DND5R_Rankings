import assert from 'node:assert/strict';
import { decide, speak } from './cavern_choice.mjs';
import { stream } from './contest_rounds.mjs';
import { profiles } from './dens_guards.mjs';
import { cove, track, clear } from './dens_board.mjs';
import { lane } from './bearing_lane.mjs';
import { route, west } from './treasury_floor.mjs';

const W = 'wizard';
export function listeners(rule, origin, i, post) {
  // Project a call down to the traversed corridor, then follow the same
  // established passage to the west door. Count the vertical leg once.
  const drop = Array.from({ length: origin[2] / 5 }, (_, n) => [
    origin[0],
    origin[1],
    origin[2] - 5 * n,
  ]);
  const along = (j) => drop.concat(track.slice(i, j + 1));
  const home = rule.walk(along(cove)).feet;
  const guards = [];
  for (const v of profiles.flatMap((g) => g.people)) {
    let feet = Infinity;
    if (v.post === 'vault') {
      const p = post[v.id] ?? v.point;
      const leg = route(rule, p, west, { floor: 'around' });
      feet = rule.walk(along(66).concat(leg.slice(0, -1).reverse())).feet;
    } else {
      for (let j = 80; j <= 101; j++) {
        if (!lane(v.point, track[j], j)) continue;
        const w = rule.walk(along(j));
        feet = Math.min(feet, w.feet + rule.cost(track[j], v.point, w.carry).feet);
      }
    }
    assert.ok(Number.isFinite(feet));
    guards.push([v.id, feet]);
  }
  return { home, guards };
}

export function response(h, form, watch, here, point, heading, turn, finished) {
  const { rule, seed, clock, leaseFor, able, channelFree } = h;
  const options = h.situation.cavern,
    actor = form.actor,
    roll = stream(seed);
  const records = [];
  const lease = () => leaseFor(W);
  let peak = 0,
    last = 0,
    saw = null,
    length = 0,
    current = null,
    call = null;

  function traverse(i, feet, guards) {
    length += heading() === -1 ? feet : -feet;
    if (heading() === -1 && i >= 51 && i <= 74) {
      const p = point();
      if (guards.some((x) => rule.distance(x, p) <= 120 && clear(x, p))) saw = length;
    }
  }
  const climb = h.action(
    'cavern-rise',
    'project:observed-exit',
    (o) =>
      o.actorId === W &&
      heading() === -1 &&
      here() === 30 &&
      lease() &&
      form.active() &&
      lease().movement - lease().moved >= 5
        ? [{ channel: 'movement' }]
        : [],
    () => ({ ok: true, apply: true }),
    (ctx) => {
      const p = point();
      assert.ok(p[2] === 5 && watch.clearance([...p.slice(0, 2), 10]));
      lease().moved += 5;
      current.rise = ctx.actionId;
      turn();
      assert.deepEqual(point(), [p[0], p[1], 10]);
    },
  );
  const cry = h.action(
    'cavern-cry',
    'XPHB:Communicating',
    (o) =>
      o.actorId === W && here() <= 45 && lease() && !lease().uttered && form.active() && able(W) && !call
        ? [{ channel: 'free' }]
        : [],
    () => ({ ok: true, apply: true }),
    (ctx) => {
      const source = point(),
        i = here();
      const ds = [roll('tabletop/deep-call', 6), roll('tabletop/deep-call', 6)];
      const range = 50 * (ds[0] + ds[1]);
      const measured = listeners(rule, source, i, {});
      call = { at: clock(), id: ctx.actionId, source, i, ds, range, ...measured };
      lease().uttered = true;
    },
  );
  function start() {
    const wave = watch.log.slice(last);
    last = watch.log.length;
    const loss = wave.reduce(
      (s, x) => s + (x.hit ? x.hit.before + x.hit.buffer - x.hit.after - x.hit.temp : 0),
      0,
    );
    peak = Math.max(peak, loss);
    const view = {
      hp: actor.hp,
      buffer: actor.temp,
      charges: actor.wild,
      boost: form.moon ? 30 : 10,
      loss,
      peak,
      homeward: heading() === 1,
      seen: saw,
      path: Math.max(0, length),
      marked: finished(),
    };
    const choice = decide(view, options);
    current = { at: clock(), from: here(), view, choice, renew: null, rise: null };
    records.push(current);
  }
  function act(v, atEnd = false) {
    if (!current || current.at !== clock()) start();
    const find = (id) => v.attempts.find((d) => d.adapterId === id);
    const q = current.choice;
    if (q.renew && !current.renew) {
      if (!current.accepting) {
        const d = find('wing-shift');
        assert.ok(d && channelFree(W, 'bonus'));
        current.accepting = true;
        return d;
      }
      const a = form.read().state;
      assert.ok(a.at === clock() && a.wild[0] === current.view.charges && a.wild[1] === a.wild[0] - 1);
      current.renew = a.id;
      delete current.accepting;
    }
    if (q.retreat && heading() !== 1) {
      const step = find(climb.id);
      assert.ok(step);
      return step;
    }
    if (
      !call &&
      speak({
        mode: options.call,
        known: saw !== null,
        injured: peak > 0,
        urgent: q.urgent,
        urgentBefore: current.view.hp + current.view.buffer <= peak,
        returning: heading() === 1,
        near: saw !== null && length - saw <= 120,
        atEnd,
      })
    ) {
      // The public signal is offered through the registered turn adapter.

      const d = find(cry.id);
      assert.ok(d);
      return d;
    }
    return undefined;
  }
  return {
    adapters: [climb, cry],
    traverse,
    act,
    call: () => call,
    read: () => structuredClone({ records, call }),
  };
}

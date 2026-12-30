import assert from 'node:assert/strict';
import { stream } from './contest_rounds.mjs';
import { cove, zones, track } from './dens_board.mjs';
import { profiles } from './dens_guards.mjs';
import { lane } from './bearing_lane.mjs';
import { route, west } from './treasury_floor.mjs';
import { notebook, receipt } from './signal_messages.mjs';
export const M = 111,
  S = 'wizard',
  G = 'rogue',
  P = 'warlock',
  H = 'cleric',
  ref = 'project:2D-scout-call';
export const party = [S, G, P, H];
export function hail(h) {
  const { clock, at, able, rule, seed } = h,
    cfg = h.situation.signal;
  const journal = notebook(cove, M),
    die = stream(seed);
  let chart = null,
    order = null,
    cue = null;
  const home = () => party.every((id) => able(id) && at(id) === 'cove');
  function meeting(name, ready, commit) {
    return h.operation(name, ref, {
      propose: (o) => (o.actorId === G && !h.leaseFor(G) && home() && ready() ? [{}] : []),
      precheck(o) {
        assert.ok(this.propose(o).length);
        return { channel: 'exclusive', duration: 6, payment: null };
      },
      resolve: () => ({ ok: true, apply: true }),
      apply: commit,
    });
  }
  const choose = meeting(
    'signal-plan',
    () => !chart,
    (ctx) => {
      chart = { at: clock(), id: ctx.actionId };
    },
  );
  const agree = meeting(
    'signal-agree',
    () => !!chart && !order && h.holder('B6-gem') === G,
    (ctx) => {
      const shared = journal.pass(clock(), ctx.actionId);
      assert.deepEqual(
        shared.offset,
        track[M].map((v, k) => v - track[cove][k]),
      );
      order = {
        ...shared,
        party: party.slice(),
        receiver: cfg.responder,
        limit: clock() + 300,
        consent: cfg.consent,
      };
    },
  );
  function record(idx, id, token) {
    if (!chart || order || id !== G || idx < 1 || idx > cove - M) return;
    journal.observe(id, idx, clock(), token, track[cove - idx + 1], track[cove - idx]);
  }
  function distanceTo(i, v, guards) {
    if (v.post === 'vault') {
      const origin = guards[v.id];
      const leg = route(rule, origin, west, { floor: 'around' });
      if (i < 66) return rule.distance(origin, track[i]);
      return rule.walk(leg.concat(track.slice(67, i + 1))).feet;
    }
    let d = Infinity;
    for (let j = 80; j <= 101; j++) {
      if (!lane(v.point, track[j], j)) continue;
      const walk = rule.walk(track.slice(Math.min(i, j), Math.max(i, j) + 1));
      d = Math.min(d, walk.feet + rule.cost(track[j], v.point, walk.carry).feet);
    }
    return d;
  }
  function send(i, warning, id) {
    assert.ok(
      !cue && order && warning && able(S) && at(S) === zones[i] && h.leaseFor(S) && i >= 51 && i < cove,
    );
    const hit = [die('lookout/own-signal', 6), die('lookout/own-signal', 6)];
    const radius = 50 * (hit[0] + hit[1]);
    const reach = rule.walk(track.slice(i)).feet;
    const readings = [];
    for (const friend of [P, H, G]) {
      assert.equal(at(friend), 'cove');
      readings.push({
        ...receipt(friend, reach <= radius && able(friend), clock(), { key: true }),
        feet: reach,
      });
    }
    for (const listener of profiles.flatMap((p) => p.people)) {
      const feet = distanceTo(i, listener, warning.positions);
      const understands = cfg.intercept && !listener.id.includes('crocodile');
      readings.push({
        ...receipt(listener.id, feet <= radius, clock(), { intercept: understands }),
        feet,
      });
    }
    cue = { id, at: clock(), i, hit, radius, readings };
  }
  return {
    choose,
    agree,
    record,
    send,
    cue: () => cue,
    order: () => order,
    understood: (id) => cue?.readings.find((r) => r.listener === id)?.content === 'meet',
    report: () => structuredClone({ chart, course: journal.read(), order, cue }),
  };
}

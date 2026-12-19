import assert from 'node:assert/strict';
import { isDeepStrictEqual as same } from 'node:util';
import { B, home, stone } from './vigil_knowledge.mjs';
const source = 'XPHB:5etools-src/data/actions.json#/action/35';
const rageRef = 'XPHB:5etools-src/data/class/class-barbarian.json#/classFeature/25';
const giftRef = 'XPHB:5etools-src/data/class/class-bard.json#/classFeature/28';

export function schedule(order) {
  const list = order.map((x) => x.role);
  const pilot = list.indexOf('pilot'),
    passenger = list.indexOf('second');
  assert.ok(pilot >= 0 && passenger >= 0);
  // One more wait after agreement. Choose the last passenger turn before
  // the pilot, even if the passenger has higher initiative on the same tick.
  return { offset: passenger < pilot ? 6 : 0, wait: 6 };
}
export function canReact(pledge, turn, now, can, visible, close) {
  return !!pledge && pledge.trigger === turn && now === pledge.until && can && visible && close;
}
export function window(h, access, mate, events, attempt) {
  const { clock, at, member, able, action, operation, channelFree } = h;
  const a = (id) => member(id).actor;
  const which = h.situation.grasp;
  let armed = null,
    ticket = null,
    setup = null,
    transit = false;
  const { wrench, opportunity, give } = attempt;
  const homePair = () => [B, mate].every((k) => at(k) === home && able(k));
  const ok = { ok: true, apply: true };
  const focus = action(
    'grasp-before',
    rageRef,
    (o) => {
      if (!setup || !homePair() || o.actorId !== mate || !channelFree(mate, 'bonus')) return [];
      const u = a(mate);
      return which.rage &&
        u.p.cls === 'Barbarian' &&
        u.p.speed === 40 &&
        !u.rageOn &&
        !u.con &&
        u.bonus &&
        u.rages > 0
        ? [{ channel: 'bonus' }]
        : [];
    },
    () => ok,
    (ctx) => {
      const u = a(mate);
      assert.ok(!u.bonus && u.rages > 0);
      const b = access.current().by(mate);
      u.rageOn = true;
      b.rageEnd = setup.turn + 1;
      events.push({
        op: 'rage',
        at: clock(),
        id: ctx.actionId,
        who: mate,
        before: u.rages,
        after: --u.rages,
      });
    },
  );
  const prepare = action(
    'grasp-ready',
    source,
    (o) =>
      setup && homePair() && o.actorId === mate && !armed && a(mate).react && channelFree(mate, 'main')
        ? [{ item: stone }]
        : [],
    () => ok,
    (ctx) => {
      armed = {
        op: 'ready',
        at: clock(),
        who: mate,
        id: ctx.actionId,
        trigger: setup.trigger,
        until: setup.until,
        local: setup.turn,
        cue: 'on-arrival-visible-in-reach',
        use: which.ready,
      };
      events.push(armed);
    },
  );
  const inspire = action(
    'grasp-brief',
    giftRef,
    (o) => {
      if (!transit || !which.song || !homePair() || o.actorId !== B || !channelFree(B, 'bonus'))
        return [];
      const bard = a(B);
      return bard.inspire &&
        bard.p.inspire === 10 &&
        bard.bonus &&
        member(B).sourceInventory.some(
          (x) => x.resource === 'Bardic Inspiration' && x.sourceRef.sourceId === giftRef,
        )
        ? [{ channel: 'bonus', target: mate }]
        : [];
    },
    () => ok,
    (ctx) => {
      const bard = a(B);
      const v = {
        op: 'inspire',
        who: B,
        to: mate,
        at: clock(),
        id: ctx.actionId,
        before: bard.inspire,
        after: --bard.inspire,
      };
      assert.ok(!bard.bonus && v.after >= 0);
      give(v);
      events.push(v);
    },
  );
  function triggered() {
    const chance = opportunity();
    return (
      which.ready &&
      canReact(
        armed,
        access.current().round,
        clock(),
        a(mate).react && able(mate),
        !!chance,
        chance?.steps.length === 0,
      )
    );
  }
  const trigger = operation('grasp-trigger', source, {
    propose: (o) =>
      o.actorId === mate && ticket && triggered() ? [{ item: stone, opportunityId: ticket }] : [],
    precheck(o, d) {
      assert.ok(this.propose(o).some((t) => same(t, h.clean(d))));
      return {
        channel: 'reaction',
        release: 'grasp:visible-on-arrival',
        duration: 0,
        occupancy: 0,
        payment: null,
      };
    },
    resolve(ctx) {
      assert.ok(ctx.actorId === mate && ctx.opportunity.id === ticket && triggered());
      const result = wrench.resolve(ctx);
      result.payload.reaction = { note: armed.id, ticket, at: clock() };
      return result;
    },
    apply(ctx, r) {
      assert.ok(ctx.opportunity.id === ticket && a(mate).react);
      a(mate).react = false;
      wrench.apply(ctx, r);
    },
  });
  function prime(s, d, start, epoch) {
    const { offset, wait } = schedule(d.release().order);
    const until = clock() + wait,
      turn = epoch.round + (until - start) / 6;
    const stage = () => {
      setup = { turn: turn - Number(!offset), trigger: turn, until };
      const now = clock();
      s.sceneTurn(mate, (v) =>
        [focus, prepare].map((op) => v.attempts.find((q) => q.adapterId === op.id)).find(Boolean),
      );
      assert.ok(armed && clock() === now);
      setup = null;
    };
    d.advance();
    if (!offset) stage();
    s.session.advanceTo(until);
    if (offset) stage();
    transit = true;
  }
  function resolve(s) {
    if (!transit) return;
    transit = false;
    if (!triggered()) return;
    ticket = 'on-arrival/' + armed.id;
    s.session.declareOpportunity({
      actorId: mate,
      id: ticket,
      at: clock(),
      until: clock() + 1,
      sourceRef: source,
    });
    const proposal = s.view(mate).attempts.find((v) => v.adapterId === trigger.id);
    assert.ok(proposal);
    s.execute(mate, proposal);
    assert.ok(!a(mate).react);
    ticket = null;
  }
  return { prime, resolve, inspire, adapters: [focus, prepare, inspire, trigger] };
}

// Effects use actor IDs. Targeting and dice must not use the spelling
// of either participant's name to identify the returning passenger.
export function tieRole(a, b, policy) {
  if (!a.pc || !b.pc || ![a.role, b.role].includes('second')) return a.id.localeCompare(b.id);
  assert.ok(['pilot', 'second'].includes(policy));
  return Number(b.role === policy) - Number(a.role === policy);
}
export function pairing(name) {
  return name.replaceAll(/\bcleric\b/g, 'wizard');
}

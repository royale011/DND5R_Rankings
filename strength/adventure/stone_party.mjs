// All new actions use the same turn, transfer, custody and payment authorities
// as the original scene. The reviewed script supplies one-use offers. A player
// cannot submit arbitrary transfers, invent triggers or pick private DCs.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
export const REF = 'project:1E-stone-tooth-v1';
export const TEST = ['tests/test_adventure_stone_tooth.py', 'tests/adventure-stone.test.mjs'];
export const gear = JSON.parse(readFileSync(new URL('./trail_gear.json', import.meta.url)));
const rules = JSON.parse(readFileSync(new URL('./trail_rules.json', import.meta.url)));
export const source = (k) => rules[k].ref;

export function transfer(ctx, id, from, to) {
  const moved = new Set([id]);
  for (;;) {
    const count = moved.size;
    for (const p of ctx.positions) if (moved.has(p.holder)) moved.add(p.id);
    if (moved.size === count) break;
  }
  const loads = ctx.positions
    .filter((p) => moved.has(p.id))
    .map((p) => ({ id: p.id, units: p.kind === 'item' ? 0 : 1 }));
  assert.equal(loads.filter((p) => p.units).length, 1);
  return { kind: 'transfer', mode: 'movement', edgeId: from + '>' + to, from, to, ids: [id], capacity: 1, loads };
}

export function partyIO({ party, session, edition, ids }) {
  const member = (id) => party.actors.find((m) => m.id === id);
  const state = (id) => member(id).io.snapshot().state;
  const at = (id) => session().position(id).at;
  const pending = new Map();
  let serial = 0,
    opportunity = null;
  const adapters = ['step', 'spell', 'fall'].map((name) => ({
    id: 'trail-' + name,
    edition,
    sourceRef: REF,
    testRefs: TEST,
    propose(o) {
      const task = pending.get(o.actorId);
      return task?.kind === name ? [task.offer] : [];
    },
    precheck(o, d) {
      const task = pending.get(o.actorId);
      assert.ok(task?.kind === name && task.at === o.now && !task.begun);
      assert.deepEqual(d, { ...task.offer, adapterId: 'trail-' + name });
      return task.plan;
    },
    begin(ctx) {
      pending.get(ctx.actorId).begun = true;
      return { ok: true };
    },
    resolve(ctx) {
      const task = pending.get(ctx.actorId);
      assert.ok(task.begun && (!task.plan.payment || ctx.paid));
      return {
        ok: true,
        apply: !!task.commit,
        effects: task.effects?.(ctx) ?? [],
        information: [{ sourceRef: task.ref, action: task.offer.action }],
      };
    },
    apply(ctx) {
      pending.get(ctx.actorId).commit(ctx);
    },
  }));

  function issue(id, task) {
    const s = session();
    assert.ok(!s.nativeActive && !pending.has(id));
    task.offer = { ...task.offer, serial: ++serial };
    pending.set(id, { ...task, at: s.now });
    const d = s.view(id).attempts.find((x) => x.adapterId === 'trail-' + task.kind);
    assert.ok(d);
    const [q] = s.quotes(id, d);
    assert.ok(q, 'missing legal offer for ' + task.offer.action);
    const action = s.start(q);
    return { action, id, until: s.now + q.duration };
  }
  function finish(jobs) {
    const s = session();
    s.advanceTo(Math.max(...jobs.map((q) => q.until)));
    const audit = s.audit();
    return jobs.map(({ action, id }) => {
      pending.delete(id);
      const event = audit.findLast((e) => e.actionId === action);
      assert.equal(event.type, 'completion', event.reason);
      return event;
    });
  }
  function step(who, action, duration, ref, effects, commit, channel = 'exclusive') {
    return finish(
      who.map((id) =>
        issue(id, {
          kind: 'step',
          offer: { action },
          ref,
          effects,
          commit,
          plan: { channel, duration, payment: null },
        }),
      ),
    );
  }
  function move(who, to, duration, ref, action, commit) {
    const from = at(who[0]);
    assert.ok(who.every((id) => at(id) === from));
    return step(who, action, duration, ref, (ctx) => [transfer(ctx, ctx.actorId, from, to)], commit);
  }
  function turn(id) {
    const s = session();
    const t = s.nextOwnTurnAt(id);
    s.scheduleOwnTurn({ actorId: id, at: t, sourceRef: REF });
    s.advanceTo(t);
    assert.ok(s.currentTurn(id));
  }

  function fallTrigger(id, req) {
    return (
      id === 'wizard' &&
      opportunity !== null &&
      opportunity.at === session().now &&
      req.attempt?.opportunityId === opportunity.id &&
      req.attempt?.target === opportunity.target
    );
  }
  function cast(spell, target) {
    const reaction = spell === 'Feather Fall',
      s = session();
    const id = reaction ? 'wizard' : 'cleric',
      m = member(id);
    const kind = reaction ? 'fall' : 'spell',
      route = spell === 'Guidance' ? 'cantrip' : 'slot';
    assert.ok(ids.includes(target) && state(target).hp > 0);
    if (reaction) assert.ok(opportunity?.target === target && opportunity.at === s.now);
    else {
      assert.ok(['Guidance', 'Enhance Ability'].includes(spell) && at(id) === at(target));
      turn(id);
    }
    const offer = { action: spell, target, ...(reaction ? { opportunityId: opportunity.id } : {}) };
    for (const g of m.sourceInventory.filter((g) => g.resource === spell && g.families?.includes(route))) {
      const claim = { spell, route, grantId: g.grantId };
      const req = { actorId: id, adapterId: 'trail-' + kind, attempt: offer, claim };
      const [q] = m.io.enumerate(req, m.io.snapshot());
      if (!q) continue;
      const { rank, duration, channel } = q.cost;
      assert.equal(channel, reaction ? 'reaction' : 'main');
      const before = state(id);
      const [event] = finish([
        issue(id, {
          kind,
          offer,
          ref: source(spell),
          plan: { channel, duration, payment: { timing: 'start', claim: { ...claim, rank } } },
        }),
      ]);
      const after = state(id);
      assert.ok(event.payment.paid);
      if (rank > 0) assert.equal(before.slots[rank - 1] - after.slots[rank - 1], 1);
      if (reaction) assert.ok(!after.reaction);
      else assert.equal(after.con, spell);
      return { id, target, spell, at: event.at, event: event.id, rank };
    }
    return null;
  }
  function slowFall(target, range, visible) {
    if (target !== 'wizard' && (!visible || range > 60)) return null;
    const s = session();
    assert.equal(s.nextOwnTurnAt('wizard'), s.now);
    turn('wizard');
    const at = s.now;
    opportunity = {
      id: 'fall-' + ++serial,
      at,
      until: at + 1,
      actorId: 'wizard',
      target,
      sourceRef: source('Feather Fall'),
    };
    s.declareOpportunity(opportunity);
    try {
      return cast('Feather Fall', target);
    } finally {
      opportunity = null;
    }
  }

  // No overland travel, spells or other activity can overlap these intervals.
  // Advance only to a real boundary and withhold recovery on contact.
  function rest(kind, cut, replace) {
    const s = session(),
      r = party.rests;
    assert.ok(ids.every((id) => at(id) === 'forest' && state(id).hp > 0));
    const start = s.now;
    const before = balances();
    for (const id of ids) r.begin(id, kind);
    const end = r.nextBoundary(ids[0]);
    assert.ok(ids.every((id) => r.nextBoundary(id) === end));
    s.advanceTo(Math.min(cut, end));
    if (cut <= end) {
      for (const id of ids) r.abandon(id);
      return { kind, start, at: s.now, interrupted: true, before, after: balances() };
    }
    const events = [];
    for (const id of ids) {
      const receipt = r.finish(id);
      assert.equal(receipt.status, 'finished');
      const k = r.apply(receipt.recovery);
      assert.equal(k.status, 'applied');
      events.push(k.event.id);
      if (id === 'cleric' && replace) {
        assert.equal(k.event.kind, 'long-rest');
        const m = member(id),
          names = m.access().ordinaryPrepared;
        assert.ok(names.includes('Command') && !names.includes('Enhance Ability'));
        m.prepare(
          k.event,
          names.map((x) => (x === 'Command' ? 'Enhance Ability' : x)),
        );
        assert.ok(m.access().ordinaryPrepared.includes('Enhance Ability'));
      }
    }
    return { kind, start, at: s.now, events, replace, before, after: balances() };
  }
  function balances() {
    return ids.map((id) => {
      const x = state(id);
      return {
        id,
        hp: x.hp,
        hd: x.hd,
        dead: !!x.dead,
        slots: x.slots.slice(0, 2),
        arrows: x.inventory.arrows,
        ready: x.prepared.includes('Enhance Ability'),
        con: x.con,
        at: at(id),
      };
    });
  }
  return { at, member, state, step, move, turn, cast, slowFall, rest, balances, adapters, fallTrigger };
}

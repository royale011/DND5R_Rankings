// After actual clearance only. A quiet watch, not a rest. A waiting party
// receives no slot or item refill and does not know a patient's wake roll.
import assert from 'node:assert/strict';
import { scoped, windowOf, ledger } from './draw_scopes.mjs';
import { healAmount } from './f2-original.mjs';
import { ids, D, real } from './icecrown_geometry.mjs';
const holder = 'Rogue';
const names = Array.from({ length: 4 }, (_, i) => 'life-crystal-' + (i + 1));
export function handover() {
  let h, space, plan, slow;
  const journal = [],
    waiting = new Map(),
    prone = new Set(),
    checks = [];
  const member = (t) => h.party.actors.find((x) => x.id === t);
  const a = (t) => member(t).actor;
  const alive = (t) => !a(t).dead && a(t).hp > 0;
  const custody = () => names.map((k) => h.session.position(k).holder);
  const position = () => ids.map((t) => [t, space.copy(t)]);
  const health = () => ids.map((t) => [t, a(t).hp, !!a(t).dead, !!a(t).stable, !!a(t).di, [...a(t).slots]]);
  const free = (t) => member(t).io.snapshot().state.inventory.freeHand;
  const log = (kind, extra) => journal.push({ kind, at: h.session.now, ...extra });
  function offer(id) {
    const cleric = id === 'Cleric';
    if (!cleric && id !== 'Wizard') return null;
    const spell = cleric ? 'Raise Dead' : 'Resurrection',
      route = cleric ? 'intervention' : 'wish';
    const m = member(id);
    if (!cleric && h.frost.journal.some((e) => e.kind === 'wish-attempt' && e.strain)) return null;
    for (const g of m.sourceInventory.filter((g) => g.resource === spell && g.families.includes(route))) {
      const claim = { grantId: g.grantId, spell, route, rank: cleric ? 5 : 7 };
      const [q] = m.io.enumerate({ actorId: id, claim }, m.io.snapshot());
      if (q?.cost.channel === 'main' && q.cost.duration === 6 && q.cost.slotRank === (cleric ? null : 9))
        return claim;
    }
    return null;
  }
  function check(t) {
    assert.ok(t === D || ids.includes(t));
    assert.equal(space.zone(t), real);
    assert.ok(
      h.frost.monsters.every((e) => e.hp === 0) &&
        h.frost.dragon.hp > 0 &&
        h.frost.dragon.bonds === 'unbound',
    );
  }
  const adapter = {
    id: 'local-handover',
    sourceRef: '5etools-src/data/adventure/adventure-icc.json#F2',
    edition: 'cleared-hall-v1',
    testRefs: ['tests/test_adventure_rescue.py'],
    propose: () => [],
    precheck(obs, v) {
      assert.ok(
        alive(obs.actorId) && obs.actorId === plan.id && v.kind === plan.kind && !h.session.nativeActive,
      );
      check(plan.id);
      check(plan.target);
      const quote = v.kind === 'recall' ? offer(plan.id) : null;
      if (v.kind === 'recall') assert.ok(quote && plan.target === holder && a(holder).dead);
      return { channel: 'main', duration: 6, payment: quote ? { timing: 'start', claim: quote } : null };
    },
    begin: () => ({ ok: true }),
    resolve(ctx) {
      const { id, target, kind } = plan;
      check(id);
      check(target);
      if (kind === 'receive') {
        const feet = space.distance(id, target);
        assert.ok(id !== target && feet === 5 && free(id) && h.frost.visible(id, target, 5));
        assert.ok((target === D || (alive(target) && free(target))) && custody().every((t) => t === target));
        return {
          ok: true,
          apply: true,
          effects: names.map((entityId) => ({
            kind: 'custody',
            entityId,
            fromHolder: target,
            toHolder: id,
            at: real,
          })),
        };
      }
      if (kind === 'recall') assert.ok(ctx.paid && space.distance(id, target) === 5 && a(target).dead);
      return { ok: true, apply: true };
    },
    world(ctx) {
      const id = ctx.attempt.patient;
      assert.ok(waiting.get(id) === ctx.now && a(id).stable && !a(id).dead && a(id).hp === 0);
      return { ok: true, apply: true };
    },
    apply(ctx) {
      const patient = ctx.attempt.patient;
      if (patient) {
        waiting.delete(patient);
        assert.equal(healAmount(a(patient), 1), 1);
        log('wake', { id: patient, hp: a(patient).hp });
        return;
      }
      const { kind, id, target } = plan;
      if (kind === 'walk') {
        const seats = ids.filter((t) => t !== id).map((t) => [t, space.copy(t), !!a(t).dead]);
        const pass = seats.filter((t) => slow || !t[2]).map((t) => t[0]),
          start = space.copy(id);
        space.walk.begin(id);
        const stand = prone.delete(id) ? Math.floor(a(id).p.speed / 2) : 0;
        const left = a(id).p.speed - stand;
        let remaining = left;
        const path = space.contact(id, target, pass, left);
        const first = space.walk.records.length;
        for (const step of path) {
          assert.ok(space.move(id, step.x, step.y, remaining, pass));
          remaining -= space.walk.spent(id);
        }
        const steps = space.walk.records.slice(first);
        log('walk', {
          id,
          owner: id,
          target,
          start,
          seats,
          stand,
          left,
          debt: 0,
          steps,
          after: remaining,
          to: space.copy(id),
          feet: space.distance(id, target),
        });
        return;
      }
      if (kind === 'recall') {
        const cost = ctx.plan.payment.claim;
        const who = a(target);
        if (plan.willing) {
          who.dead = false;
          who.stable = false;
          who.successes = 0;
          who.failures = 0;
          assert.ok(healAmount(who, cost.route === 'wish' ? who.p.hp : 1));
          prone.add(target);
          who.special.returnPenalty = 4;
        }
        log('recall', {
          id,
          target,
          spell: cost.spell,
          route: cost.route,
          willing: plan.willing,
          from: space.copy(id),
          to: space.copy(target),
          feet: space.distance(id, target),
          nowHp: who.hp,
          penalty: who.special.returnPenalty ?? 0,
        });
        return;
      }
      assert.equal(kind, 'receive');
      log('receive', {
        id,
        target,
        contact: [space.copy(target), space.copy(id)],
        feet: space.distance(id, target),
        items: names,
      });
    },
  };
  function take(id, target, kind, willing = true) {
    plan = { id, target, kind, willing };
    const [quote] = h.session.quotes(id, { adapterId: adapter.id, kind });
    assert.ok(quote);
    const t = h.session.now;
    const token = h.session.start(quote);
    h.session.advanceTo(t + 6);
    const receipt = h.session.audit().find((e) => e.actionId === token && e.type === 'completion');
    assert.ok(receipt, 'missing completion ' + kind);
    checks.push([t, h.session.now, kind, id, target, token]);
  }
  function meet(id, target) {
    const ticks = new Set();
    while (space.distance(id, target) > 5) {
      const here = JSON.stringify(space.copy(id));
      if (ticks.has(here)) return false;
      ticks.add(here);
      take(id, target, 'walk');
    }
    return true;
  }
  function continueHall(host, policy, crossing) {
    h = host;
    space = h.frost.space;
    const before = h.resolution(),
      initial = health(),
      places = position();
    if (
      !before.dragon.alive ||
      !before.chamber.allDefeated ||
      before.dragon.bonds !== 'unbound' ||
      before.delivered
    )
      return null;
    const frames = h.frost.journal.filter((e) => e.kind === 'roster');
    const anchor = frames.at(-1).at;
    const current = custody();
    assert.ok(new Set(current).size === 1);
    assert.ok(!h.session.nativeActive && h.session.now === anchor);
    assert.ok(initial.every((r) => r[1] > 0 || r[2] || r[3]));
    if (h.frost.paused) h.frost.endClear();
    const start = h.session.now;
    slow = crossing;
    space.elf();
    space.walk.rubble(
      (p) => slow && ids.some((t) => a(t).dead && space.copy(t).x === p.x && space.copy(t).y === p.y),
    );
    windowOf(h.day, 'encounter', 0, 'quiet');
    for (const [i, m] of h.party.actors.entries()) {
      const who = m.actor;
      if (!who.stable || who.dead || who.hp > 0) continue;
      const id = m.id;
      prone.add(id);
      let j = frames.length - 1;
      while (j && frames[j - 1].crew[i][2]) j--;
      const hours = scoped(h.day, h.day.rd[i], 'recovery', id).die(4);
      const due = frames[j].at + hours * 3600;
      assert.ok(due > start);
      waiting.set(id, due);
      h.session.schedule({ at: due, adapterId: adapter.id, patient: id, sourceRef: 'XPHB:29#stable' });
      log('stable', { id, since: frames[j].at, due, hours });
    }
    // Reassess only after a real wake. No fixed 24-round deadline in F2.
    let outcome = 'no-recipient',
      recipient = null;
    for (let turn = 0; turn <= ids.length; turn++) {
      const source = custody()[0];
      let candidate = alive(holder) ? holder : null;
      if (!candidate && a(holder).dead && policy === 'delegate') {
        candidate = ids.find((t) => alive(t) && t !== source && free(t)) ?? null;
      }
      if (candidate && source !== candidate && (source === D || alive(source)) && free(candidate)) {
        recipient = candidate;
        log('appointed', { id: recipient, source });
        if (!meet(recipient, source)) {
          outcome = 'blocked';
          break;
        }
        take(recipient, source, 'receive');
        assert.ok(custody().every((t) => t === recipient));
        outcome = 'received';
        break;
      }
      if (a(holder).dead && ['accept', 'refuse'].includes(policy)) {
        const payer = ['Cleric', 'Wizard'].find((id) => alive(id) && offer(id));
        if (payer) {
          if (!meet(payer, holder)) {
            outcome = 'blocked-recall';
            break;
          }
          take(payer, holder, 'recall', policy === 'accept');
          if (a(holder).dead) {
            outcome = 'declined';
            break;
          }
          continue;
        }
      }
      if (!waiting.size) break;
      h.session.advanceTo(Math.min(...waiting.values()));
    }
    assert.deepEqual(h.session.assessment().executionFaults, []);
    const words = ledger(h.day).filter(([k]) => k[2] === 'quiet');
    return {
      initial,
      crossing,
      places,
      current,
      start,
      policy,
      journal,
      checks,
      words,
      outcome,
      recipient,
      end: h.session.now,
      team: health(),
      final: position(),
      custody: custody(),
    };
  }
  return { adapter, continueHall };
}

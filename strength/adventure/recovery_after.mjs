// Referee operations after a verified lull. Individuals move between real
// session zones. Terminal only: do not resume the old front-door coordinates
// once this branch takes custody of a party member.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { transfer } from './stone_party.mjs';
import { binding } from './mountain_turns.mjs';
import { credit } from './recovery_credit.mjs';
const sources = JSON.parse(readFileSync(new URL('./recovery_sources.json', import.meta.url)));
function ref(k) {
  const [name, ptr] = sources[k];
  return '5etools-src/data/' + name + '#' + ptr;
}
const HOUR = 3600;
const mass = [145, 150, 140, 125]; // exact expedition fixture in mountain_return
const terms = Object.freeze({
  hold: null,
  low: 500,
  ten: 1000,
  high: 2500,
  donor: 500,
  noDeal: 500,
  dark: null,
  lit: null,
  repeat: 500,
  delayed: 500,
});
export const plans = Object.freeze(Object.keys(terms));

export function aftercare({ env, io, field, incident, zones, edges }) {
  const { ids, session, npc, gear } = env;
  zones.push('pen6');
  for (const [from, to] of [
    ['cave5', 'pen6'],
    ['pen6', 'cave5'],
  ])
    edges.push({ id: from + '>' + to, from, to, feet: 30, sourceRef: ref('pen') });
  let active = false;
  function run(plan, wait) {
    const s = session(),
      state = npc.status(),
      start = s.now;
    assert.ok(!active && !s.nativeActive && Object.hasOwn(terms, plan) && state.stopReason === 'await-recovery');
    assert.ok(ids.every((id) => io.at(id) === 'outside' || !io.state(id).hp));
    active = true;
    const log = [],
      prisoners = [],
      released = [],
      deposited = [];
    const records = { start, plan, prisoners, released, deposited, log, paid: 0, proof: [] };
    field.open(records);
    const releaseTrips = plan === 'repeat';
    const startCash = field.balance();
    const witnesses = ids
      .map((id, i) => ({
        id,
        i,
        point: npc.point(id),
        in: io.at(id),
        x: io.state(id),
        observers: npc.observers(id),
      }))
      .filter((p) => p.x.stable && !p.x.dead && p.x.hp === 0 && p.point > 20);
    const actors = ids.filter((id) => io.at(id) === 'outside' && io.state(id).hp > 0);
    const deadline = npc.recoveryDue();
    assert.ok(witnesses.length && deadline > start);
    const positions = new Map(state.npcs.map((x) => [x.id, x.point[0]]));
    const guards = state.npcs.filter((n) => n.hp > 0);
    const custody = new Map(),
      station = new Map();
    let barred = state.door.barred;
    const bridge = state.ropes.every((n) => n > 0);
    function finish(stop) {
      field.signOff();
      assert.equal(startCash - field.balance(), records.paid);
      assert.deepEqual(s.assessment().executionFaults, []);
      return {
        ...records,
        stop,
        through: s.now,
        deadline,
        bridge,
        barred,
        guards: [...station].map(([guard, at]) => [guard, at, io.at(guard)]),
        held: [...custody.keys()],
        final: io.balances(),
        cash: field.balance(),
      };
    }

    function event(name, seconds, source, detail, action = () => {}, effects = () => []) {
      const end = s.now + seconds;
      // Before a scheduled awakening, never finish a later scripted action.
      if (end >= deadline) return false;
      incident.schedule(
        end,
        ref(source),
        name,
        (ctx) => {
          action();
          log.push({ at: ctx.now, action: name, ...detail });
        },
        effects,
      );
      s.advanceTo(end);
      assert.deepEqual(s.assessment().executionFaults, []);
      return true;
    }
    function move(guard, to, x, feet, patient = null) {
      const from = io.at(guard);
      assert.ok(!patient || (from === io.at(patient) && custody.get(patient) === guard));
      assert.ok(guards.some((n) => n.id === guard));
      if ([from, to].includes('bridge')) assert.ok(bridge);
      const cost = 6 * Math.max(1, Math.ceil(feet / 30));
      const movers = patient ? [guard, patient] : [guard];
      const detail = { guard, from, to, x, feet, patient };
      const ok = event(
        'escort-step',
        cost,
        to === 'pen6' ? 'pen' : 'rift',
        detail,
        () => {
          positions.set(guard, x);
          station.set(guard, x);
        },
        (ctx) => (from === to ? [] : movers.map((id) => transfer(ctx, id, from, to))),
      );
      if (ok) assert.ok(movers.every((m) => io.at(m) === to));
      return ok;
    }
    function unbar(id) {
      if (!barred) return true;
      assert.ok(io.at(id) === 'fort' && Math.abs(positions.get(id) - 90) <= 5);
      return event('unbar', 6, 'entry', { guard: id }, () => {
        barred = false;
      });
    }
    function reach(id, p) {
      const zone = io.at(id);
      if (zone === 'archers-north') {
        if (!move(id, 'secret-route', 95, 20) || !move(id, 'fort', 95, 25)) return false;
      } else if (zone === 'archers-south') {
        if (!move(id, 'fort', 95, 45)) return false;
      } else if (zone === 'east') {
        assert.ok(bridge);
        if (!move(id, 'bridge', 139, 10) || !move(id, 'fort', 95, 45)) return false;
      } else if (zone === 'pen6') {
        if (
          !move(id, 'cave5', 170, 30) ||
          !move(id, 'east', 145, 25) ||
          !move(id, 'bridge', 139, 10) ||
          !move(id, 'fort', 95, 45)
        )
          return false;
      } else assert.equal(zone, 'fort');
      if (p.in === 'ramp' && !unbar(id)) return false;
      return move(id, p.in, p.point, Math.ceil(Math.abs(p.point - positions.get(id)) + 10));
    }
    function toCell(id, p) {
      // Structural crossing in a quiet interval. If the bridge is absent or
      // under fire, these receipts do not apply.
      if (p.in === 'ramp' && !move(id, 'fort', 95, Math.ceil(105 - p.point), p.id)) return false;
      if (
        !move(id, 'bridge', 110, 25, p.id) ||
        !move(id, 'east', 145, 35, p.id) ||
        !move(id, 'cave5', 170, 25, p.id)
      )
        return false;
      const bag = io.state(p.id).inventory.carried.filter((item) => s.position(item).holder === p.id);
      for (const item of bag) {
        if (
          !event(
            'store-gear',
            6,
            'cache',
            { guard: id, patient: p.id, item },
            () => deposited.push(item),
            () => [{ kind: 'custody', entityId: item, fromHolder: p.id, toHolder: null, at: 'cave5' }],
          )
        )
          return false;
        assert.equal(io.at(item), 'cave5');
      }
      if (!move(id, 'pen6', 200, 30, p.id)) return false;
      if (!event('lock-pen', 6, 'pen', { guard: id, patient: p.id }, () => prisoners.push(p.id))) return false;
      return true;
    }
    // The slit is not an exit. A guard must actually see a fallen party
    // member, then use a known route to reach that side of the door.
    records.observations = witnesses.map((p) => [p.id, p.in, p.point, p.observers]);
    if (!state.alarm) return finish('no-alarm');
    if (!event('hold-posts', plan === 'delayed' ? 3600 : 60, 'watch', {})) return finish('wake-during-watch');
    for (const p of witnesses) {
      const watcher =
        guards.find(
          (n) =>
            p.observers.includes(n.id) && n.zone.startsWith('archers') && ![...custody.values()].includes(n.id),
        ) ??
        guards.find(
          (n) =>
            p.observers.includes(n.id) &&
            n.zone === 'east' &&
            bridge &&
            ((releaseTrips && bridge) || ![...custody.values()].includes(n.id)),
        );
      if (!watcher) continue;
      const id = watcher.id;
      if (!reach(id, p)) return finish('wake-before-reach');
      const burden = mass[p.i] + gear.weight(p.id) + 40;
      assert.ok(io.at(id) === p.in && positions.get(id) === p.point && io.state(p.id).stable);
      if (burden > 16 * 15) return finish('load-unbound');
      if (!event('take-charge', 6, 'capacity', { guard: id, patient: p.id, burden }, () => custody.set(p.id, id)))
        return finish('wake-before-pickup');
      if (bridge && !toCell(id, p)) return finish('wake-before-cell');
    }
    if (!custody.size) return finish('no-confirmed-access');
    if (!bridge) return finish('west-side-hold');
    if (prisoners.length !== witnesses.length) return finish('partial-custody');
    if (plan === 'lit' || plan === 'dark') {
      // No change of preparation, rest, gear retrieval or permission to
      // cross the rest of the complex is implied by an escape from the pen.
      const schedule = npc.service().next;
      const ordered = prisoners.slice().sort((a, b) => schedule[a] - schedule[b]);
      records.wakes = [];
      for (const id of ordered) {
        wait(Math.max(s.now, schedule[id]));
        assert.equal(io.at(id), 'pen6');
        assert.ok(io.state(id).hp === 1 && !io.state(id).stable);
        const known = io.state(id).prepared.includes('Misty Step');
        const event = known ? io.blinkFromPen(id, plan === 'lit') : null;
        records.wakes.push({ id, at: schedule[id], prepared: known, spell: event });
        if (event) {
          custody.delete(id);
          records.outOfCell = id;
          return finish('outside-pen-not-safe');
        }
      }
      return finish('in-pen-no-confirmed-exit');
    }
    if (terms[plan] === null) return finish('in-pen');
    if (!actors.length) return finish('no-contact-outside');
    // A separate parley condition. The defenders are willing to send a
    // messenger back west. No guaranteed tariff or treaty in the book.
    const lead = actors[0],
      first = prisoners[0],
      speaker = custody.get(first);
    const amount = terms[plan] * prisoners.length;
    if (!reach(speaker, { in: 'ramp', point: 25 })) return finish('wake-before-demand');
    if (s.now + 12 >= deadline) return finish('wake-before-talk');
    const offer = plan === 'donor' ? null : io.step([lead], 'seek-terms', 6, ref('pen'))[0];
    if (
      !event('heard-demand', 6, 'pen', {
        guard: speaker,
        lead: offer ? lead : null,
        prisoners: [...prisoners],
        amount,
        offer: offer?.id ?? null,
      })
    )
      return finish('wake-before-talk');
    if (plan === 'noDeal') return finish('refused');
    if (plan !== 'donor' && amount > field.balance()) return finish('unaffordable');
    if (s.now + 1212 >= deadline) return finish('insufficient-window');
    let ticket = null;
    if (plan === 'donor') {
      // Negative control only. An unconnected third party arranges and
      // pays for everything; no resources or negotiation from a party member.
      if (!event('outside-payment', 1212, 'pen', { channel: 'outside', amount }))
        return finish('wake-before-payment');
    } else {
      const outbound = io.move([lead], 'forest', 600, ref('hill'), 'return-for-payment')[0];
      ticket = io.step([lead], 'collect-party-purse', 6, ref('hill'))[0];
      const back = io.move([lead], 'outside', 600, ref('hill'), 'bring-payment')[0];
      if (
        !event(
          'exchange',
          6,
          'pen',
          { lead, amount, channel: 'party', outbound: outbound.id, money: ticket.id, back: back.id },
          () => {
            field.charge(amount);
            records.paid = amount;
          },
        )
      )
        return finish('wake-before-payment');
    }
    const paid = s.now;
    if (
      !move(speaker, 'fort', 95, 70) ||
      !move(speaker, 'bridge', 110, 15) ||
      !move(speaker, 'east', 145, 35) ||
      !move(speaker, 'cave5', 170, 25) ||
      !move(speaker, 'pen6', 200, 30)
    )
      return finish('waiting-for-delivery');
    for (const patient of prisoners) {
      const guard = custody.get(patient);
      if (io.at(guard) === 'outside') {
        if (
          !move(guard, 'ramp', 75, 60) ||
          !move(guard, 'fort', 95, 20) ||
          !move(guard, 'bridge', 110, 15) ||
          !move(guard, 'east', 145, 35) ||
          !move(guard, 'cave5', 170, 25) ||
          !move(guard, 'pen6', 200, 30)
        )
          return finish('waiting-for-delivery');
      }
      if (!event('unlock', 6, 'pen', { guard, patient })) return finish('waiting-for-delivery');
      for (const [to, x, length] of [
        ['cave5', 170, 30],
        ['east', 145, 25],
        ['bridge', 139, 10],
        ['fort', 95, 45],
        ['ramp', 80, 15],
        ['outside', 15, 65],
      ]) {
        if (!move(guard, to, x, length, patient)) return finish('waiting-for-delivery');
      }
      if (
        !event('release', 6, 'pen', { guard, patient, lead }, () => {
          custody.delete(patient);
          released.push(patient);
        })
      )
        return finish('waiting-for-delivery');
      const proof = {
        cause: plan === 'donor' ? 'outside' : 'ransom',
        helper: ticket ? lead : null,
        patient,
        paidBy: ticket ? lead : null,
        charge: ticket?.id ?? null,
        at: paid,
        deliveredAt: s.now,
        escapedAt: s.now,
        alive: !io.state(patient).dead,
        safe: io.at(patient) === 'outside',
        accepted: true,
        custodyEnded: !custody.has(patient),
        cost: amount,
      };
      records.proof.push({ ...proof, earned: credit(ids, proof) });
    }
    return finish('physically-released');
  }
  return Object.freeze({ run, started: () => active });
}

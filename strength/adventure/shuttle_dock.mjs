// One continuous, prearranged evacuation with a maximum of two sorties.
// Only the outside party's local state goes to a launch decision.
import assert from 'node:assert/strict';
import { faces } from './reach_contact.mjs';
import { stream } from './contest_rounds.mjs';
import { gems } from './harbor.mjs';
const W = 'wizard',
  G = 'cleric',
  base = 'cove';
const positions = { wizard: [380, 465, 0], cleric: [375, 465, 0] };
const berths = [
  [380, 470, 0],
  [375, 470, 0],
];
const main = 'main';
export const choices = ['hold', 'rush', 'relay', 'secure'];

export function launch({ plan, ready, remaining, booked, urgent, handOff, canSpend, deadline }) {
  assert.ok(choices.includes(plan));
  if (!booked || !ready || remaining < 2 || !deadline || plan === 'hold') return 'stay';
  if (plan === 'secure' && urgent) return 'help';
  if (plan !== 'rush' && handOff && canSpend) return 'give';
  return 'return';
}

export function bindShuttle(h, { step, world, current, rally }) {
  const { member, clock, at, able, day, rule, action, channelFree, seed, holder } = h;
  const actor = (id) => member(id).actor;
  const patient = (id) => [
    actor(id).hp,
    !!actor(id).dead,
    !!actor(id).stable,
    actor(id).failures,
    actor(id).successes,
  ];
  const medicine = stream(seed);
  const plan = h.situation.shuttle;
  assert.ok(choices.includes(plan));
  const entry = { plan, terms: null, dock: [], orders: [], permits: [], landings: [] };
  const b = () => current();
  let active = null,
    job = null,
    pending = false,
    positionsByID = { ...positions },
    line = [];
  const guests = new Map(),
    used = new Set();
  const scheduled = () => entry.terms !== null;
  const tick = (id) => clock() + '/' + id;
  const moving = (id) => rally.report().trips.some((x) => x.by === id);
  const available = (id) => at(id) === base && able(id) && !moving(id);
  const local = (id) => at(id) === base && !moving(id);
  const needs = (id) => local(id) && !actor(id).hp && !actor(id).stable && !actor(id).dead;
  const untended = () => [...guests.keys()].find(needs);
  const items = (id) => gems.filter((k) => holder(k) === id);
  const changed = (kind, args) => entry.dock.push({ kind, at: clock(), ...args });
  function order() {
    const guard = {
      id: G,
      role: 'guard',
      face: faces(seed, 'guard'),
      mod: actor(G).p.stat[1],
      index: 5,
    };
    guard.total = guard.face + guard.mod;
    return [
      ...b()
        .order.filter((x) => ['pilot', 'guide', 'second'].includes(x.role))
        .map((x) => ({ ...x, id: { pilot: 'warlock', guide: 'rogue', second: W }[x.role] })),
      guard,
    ].sort((a, b) => b.total - a.total || a.index - b.index);
  }
  function initiate(v, permits, mission, token) {
    if (scheduled() || plan === 'hold' || v.ids.length !== 2 || permits.length !== 2) return;
    const other = permits.find((x) => x.who !== v.ids[1]);
    assert.ok(
      other &&
        permits.every(
          (x) =>
            x.caster === W &&
            x.to === positions.wizard.join(',') &&
            x.episode === mission.decided &&
            x.at <= clock(),
        ),
    );
    // No health, occupancy or future die from the unobserved chamber.
    line = order();
    entry.terms = {
      start: clock(),
      first: v.ids[1],
      other: other.who,
      id: token,
      episode: mission.decided,
      order: line,
      round: b().reveal().round,
      slots: [...actor(W).slots],
      hp: actor(W).hp,
    };
    entry.permits = structuredClone(permits);
    pending = true;
  }
  function receive(id, permit, token) {
    const dest = berths[guests.size];
    assert.ok(
      dest &&
        permit.who === id &&
        permit.episode === entry.terms.episode &&
        permit.caster === W &&
        permit.to === positions.wizard.join(',') &&
        !actor(id).dead &&
        !guests.has(id),
    );
    assert.ok(
      rule.distance(positions.wizard, dest) <= 5 &&
        Object.values(positionsByID).every((p) => rule.distance(p, dest) > 0),
    );
    positionsByID[id] = dest;
    const data = { id, token, when: clock(), state: patient(id), grant: permit.action, point: dest };
    guests.set(id, data);
    entry.landings.push(data);
    for (const who of line) {
      used.add(tick(who.id));
      if (who.id === W) break;
    }
  }
  function reachable(id, who) {
    return (
      active === id &&
      available(id) &&
      guests.has(who) &&
      local(who) &&
      rule.distance(positionsByID[id], positionsByID[who]) <= 5
    );
  }
  const help = action(
    'shuttle-aid',
    'XPHB:stabilizing-a-character',
    (o) =>
      job === 'help' && channelFree(o.actorId, main) && reachable(o.actorId, untended())
        ? [{ patient: untended() }]
        : [],
    (ctx) => {
      const who = ctx.attempt.patient;
      assert.ok(needs(who) && reachable(ctx.actorId, who));
      return {
        ok: true,
        apply: true,
        payload: {
          face: medicine('shore/medicine/' + ctx.actorId + '/' + who, 20),
          mod: actor(ctx.actorId).p.mod.Medicine,
        },
      };
    },
    (ctx, r) => {
      const id = ctx.attempt.patient,
        a = actor(id),
        before = patient(id);
      if (r.payload.face + r.payload.mod >= 10) {
        a.stable = true;
        a.failures = a.successes = 0;
      }
      changed('medicine', {
        by: ctx.actorId,
        id,
        before,
        after: patient(id),
        action: ctx.actionId,
        ...r.payload,
      });
      rally.refresh();
    },
  );
  const take = action(
    'shuttle-take',
    'project:2D-agreed-contingency',
    (o) =>
      job === 'collect' && active === o.actorId && channelFree(active, main) && h.freeHand(active)
        ? gems
            .filter(
              (k) =>
                guests.has(holder(k)) &&
                reachable(active, holder(k)) &&
                !actor(holder(k)).hp &&
                day.canLoad(active, k),
            )
            .map((item) => ({ from: holder(item), item }))
        : [],
    (ctx) => ({
      ok: true,
      apply: true,
      effects: [
        {
          kind: 'custody',
          entityId: ctx.attempt.item,
          fromHolder: ctx.attempt.from,
          toHolder: ctx.actorId,
          at: base,
        },
      ],
    }),
    (ctx) => {
      h.refresh();
      changed('collect', {
        by: ctx.actorId,
        item: ctx.attempt.item,
        from: ctx.attempt.from,
        action: ctx.actionId,
      });
      rally.refresh();
    },
  );
  function perform(s, id, kind) {
    const old = clock();
    active = id;
    job = kind;
    step(s, id, (v) => {
      if (kind !== 'give')
        return v.attempts.find(
          (x) => x.adapterId === (kind === 'help' ? 'shuttle-aid' : 'shuttle-take'),
        );
      const options = v.attempts.filter((x) => x.adapterId === 'give' && x.target === G);
      return (
        options.find((x) => x.channel === 'free') ?? options.find((x) => x.channel === main) ?? null
      );
    });
    active = job = null;
    assert.equal(clock(), old);
  }
  function process(s, id) {
    if (!scheduled() || !local(id) || used.has(tick(id))) return;
    used.add(tick(id));
    if (guests.has(id)) {
      if (needs(id)) {
        const a = actor(id),
          n = entry.terms.round + (clock() - entry.terms.start) / 6;
        const die = medicine(n + '/' + id + '/' + id + '/death', 20),
          before = patient(id);
        world(() => {
          a.deathSave({ die: () => die });
          changed('death', { by: id, die, before, after: patient(id), round: n });
        });
        if (a.hp) rally.refresh();
      }
      return;
    }
    if (!available(id) || s.session.nextOwnTurnAt(id) > clock()) return;
    if (untended()) perform(s, id, 'help');
    else if (
      gems.some((k) => guests.has(holder(k)) && !actor(holder(k)).hp) &&
      (id === G || !available(G))
    )
      perform(s, id, 'collect');
  }
  function next(s, u) {
    if (!scheduled() || u.id !== W || !pending || used.has(tick(W))) return false;
    if (!available(W)) return false;
    const remaining = actor(W)
      .slots.slice(3)
      .reduce((a, n) => a + n, 0);
    const give = items(W);
    const check = {
      plan,
      ready: available(W) && actor(W).prepared.has('Dimension Door'),
      booked: entry.permits.some((v) => v.who === entry.terms.other),
      urgent: !!untended(),
      remaining,
      handOff: give.length > 0,
      canSpend: available(G) && !entry.given && rule.distance(positions.wizard, positions.cleric) <= 5,
      deadline: clock() + 6 < h.nightAt,
    };
    const choice = launch(check);
    entry.orders.push({ at: clock(), choice, check, give });
    if (choice === 'help') {
      process(s, W);
      return false;
    }
    if (choice === 'give') {
      used.add(tick(W));
      perform(s, W, 'give');
      entry.given = { at: clock(), offered: give, passed: give.filter((k) => holder(k) === G) };
      rally.refresh();
      return false;
    }
    pending = false;
    if (choice === 'stay') return false;
    used.add(tick(W));
    entry.launch = clock();
    return true;
  }
  function collision(u) {
    assert.ok(scheduled() && u.id === W && u.escaped && at(W) === base);
    entry.collision = { at: clock(), state: patient(W) };
    if (!u.hp && !actor(W).dead) guests.set(W, entry.collision);
    rally.refresh();
  }
  function canSend() {
    if (!scheduled()) return true;
    if (untended()) return false;
    if (pending && items(W).length) return false;
    return true;
  }
  function finish(s) {
    if (!scheduled()) return;
    for (let i = 0; i <= 12; i++) {
      for (const w of line) process(s, w.id);
      if (!untended() && !gems.some((k) => guests.has(holder(k)) && !actor(holder(k)).hp)) break;
      if (i === 12 || clock() + 6 >= h.nightAt) break;
      s.session.advanceTo(clock() + 6);
    }
    assert.ok(!untended());
    entry.end = clock();
    for (const g of guests.values()) g.end = patient(g.id);
  }
  return {
    adapters: [help, take],
    initiate,
    receive,
    scheduled,
    next,
    process,
    collision,
    canSend,
    finish,
    waiting: () => pending,
    seat: () => order().find((x) => x.id === G),
    log: () => structuredClone(entry),
  };
}

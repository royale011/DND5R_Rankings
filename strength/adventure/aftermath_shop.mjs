// All movement through a passage uses the established straight 20-foot legs.
// The party is in adjacent stations only within the SAME room. No messages
// or spell targets pass between the two rooms or around a passage corner.
import assert from 'node:assert/strict';
import { plan } from './aftermath_config.mjs';
export function care(c, state, tools) {
  const { at, able, member, dice, inventory, roster } = c;
  const { baseAdapter, openMain } = tools;
  const { free, prone, logAt, stop, healAmount } = state;
  const actor = (id) => member(id).actor;
  const attempted = new Map(),
    carrying = new Map(),
    progress = new Map();
  function subject(id) {
    return carrying.get(id);
  }
  function carried(id) {
    return [...carrying].find(([, p]) => p === id)?.[0];
  }
  function drop(id, why) {
    const patient = subject(id);
    if (patient) {
      logAt('set-down', { id, patient, why, room: at(id) });
      carrying.delete(id);
    }
  }
  function sync() {
    for (const [id, t] of carrying)
      if (!able(id) || actor(t).dead || actor(t).hp || at(id) === stop)
        drop(id, at(id) === stop ? 'safety' : 'condition');
  }
  const safe = (id) => at(id) === stop && !actor(id).dead && (actor(id).hp > 0 || actor(id).stable);
  function inReach(id, t) {
    return (
      id !== t &&
      able(id) &&
      at(id) === at(t) &&
      ['13', '11c', 'passage-13', 'passage-11c', stop].includes(at(id)) &&
      Math.abs((progress.get(id) ?? 0) - (progress.get(t) ?? 0)) <= 5 &&
      !c.blockedSight[at(id)]?.includes(t)
    );
  }
  function candidates(o) {
    const id = o.actorId;
    return c.phase === 'segment' && c.active === id && able(id) && !subject(id) && plan !== 'leave'
      ? roster.filter((t) => inReach(id, t) && !actor(t).dead && actor(t).hp === 0 && !carried(t))
      : [];
  }
  const spell = (name, channel) => {
    const choices = (o) => {
      const id = o.actorId;
      const targets = candidates(o);
      if (!targets.length || ['mundane', 'carry'].includes(plan) || !free(id, channel)) return [];
      const m = member(id);
      return m.sourceInventory
        .filter((g) => g.resource === name && g.families?.includes('slot'))
        .flatMap((g) => {
          const claim = { spell: name, grantId: g.grantId, route: 'slot' };
          return m.io
            .enumerate({ actorId: id, claim }, m.io.snapshot())
            .filter((x) => x.cost.channel === channel && x.cost.duration === 6)
            .flatMap((x) => targets.map((t) => ({ ...claim, target: t, rank: x.cost.rank })));
        });
    };
    return {
      ...baseAdapter(name === 'Mass Heal' ? 'help-mass' : 'help-' + channel, name),
      propose: choices,
      precheck(o, { adapterId, ...d }) {
        assert.ok(
          choices(o).some(
            (x) =>
              x.target === d.target &&
              x.grantId === d.grantId &&
              x.spell === d.spell &&
              x.rank === d.rank &&
              x.route === d.route,
          ),
        );
        return {
          duration: 0,
          channel,
          occupancy: 0,
          payment: {
            timing: 'completion',
            claim: { spell: name, rank: d.rank, grantId: d.grantId, route: 'slot' },
          },
        };
      },
      resolve(ctx) {
        const { target, rank } = ctx.attempt;
        assert.ok(ctx.paid && inReach(ctx.actorId, target) && !actor(target).hp && !actor(target).dead);
        if (name === 'Mass Heal') {
          // Equal shares at the same station, no knowledge of exact missing HP.
          const allies = roster.filter(
            (t) => t === ctx.actorId || (!actor(t).dead && inReach(ctx.actorId, t)),
          );
          const amount = Math.floor(700 / allies.length);
          return { ok: true, apply: true, payload: { rolls: [], amount, allies } };
        }
        const rolls = name === 'Healing Word' ? Array.from({ length: rank * 2 }, () => dice.die(4)) : [];
        const amount = rolls.length
          ? rolls.reduce((a, b) => a + b, 0) + actor(ctx.actorId).p.prime
          : 70 + 10 * (rank - 6);
        return { ok: true, apply: true, payload: { rolls, amount } };
      },
      apply(ctx, { payload }) {
        const { target, rank } = ctx.attempt;
        const portions = (payload.allies ?? [target]).map((t) => {
          const a = actor(t),
            before = a.hp;
          const gained = healAmount(a, payload.amount);
          if (!before && gained) prone.add(t);
          if (gained && name === 'Mass Heal')
            for (const key of ['blinded', 'deafened', 'poisoned']) if (a[key]) a[key] = false;
          return [t, before, gained, a.hp, a.p.hp, at(t)];
        });
        const restored = portions.find((x) => x[0] === target)[2];
        assert.ok(restored > 0);
        prone.add(target);
        logAt('aid-heal', {
          id: ctx.actorId,
          room: at(target),
          target,
          rank,
          spell: name,
          action: ctx.actionId,
          restored,
          portions,
          ...payload,
        });
      },
    };
  };
  const aid = (key, select, apply) => ({
    ...baseAdapter(key, null),
    propose(o) {
      if (!openMain(o.actorId)) return [];
      return candidates(o)
        .filter((t) => select(o.actorId, t))
        .map((target) => ({ target }));
    },
    precheck(o, d) {
      assert.ok(this.propose(o).some((x) => x.target === d.target));
      return { channel: 'main', duration: 0, occupancy: 0, payment: null };
    },
    resolve: () => ({ ok: true, apply: true }),
    apply(ctx) {
      apply(ctx.actorId, ctx.attempt.target, ctx.actionId);
    },
  });
  const tried = (id, t) => attempted.get(id)?.has(t);
  const help = aid(
    'aid-check',
    (id, t) => !tried(id, t),
    (id, target, action) => {
      const die = dice.die(20),
        mod = actor(id).p.mod.Medicine,
        success = die + mod >= 10;
      if (success) Object.assign(actor(target), { stable: true, failures: 0, successes: 0 });
      if (!attempted.has(id)) attempted.set(id, new Set());
      attempted.get(id).add(target);
      logAt('aid-check', { id, room: at(id), target, die, mod, success, action });
    },
  );
  function load(id, target) {
    const weight = [145, 150, 140, 126][roster.indexOf(target)];
    const capacity = 15 * state.strength[id];
    return { weight, capacity, drag: weight > capacity };
  }
  const lift = aid(
    'aid-lift',
    (id, t) => {
      const weight = load(id, t);
      return (
        at(id) !== stop &&
        (plan === 'carry' || (['rescue', 'mass'].includes(plan) && !weight.drag) || tried(id, t)) &&
        !carrying.has(t) &&
        !progress.get(t) &&
        !progress.get(id) &&
        inventory.forActor(id).read().held.length === 0 &&
        weight.weight <= 2 * weight.capacity
      );
    },
    (id, target, action) => {
      carrying.set(id, target);
      logAt('aid-lift', { id, target, action, room: at(target), ...load(id, target) });
    },
  );
  function pace(id, normal) {
    const t = subject(id);
    return t && load(id, t).drag ? Math.min(normal, 5) : normal;
  }
  function begin(id) {
    sync();
    for (const t of roster) if (inReach(id, t) && able(t)) attempted.get(id)?.delete(t);
  }
  function step(id, feet, available) {
    const old = progress.get(id) ?? 0;
    const spent = Math.min(feet - old, available);
    assert.ok(spent > 0 && spent % 5 === 0);
    const target = subject(id);
    const reached = old + spent === feet;
    for (const who of [id, target].filter(Boolean)) progress.set(who, reached ? 0 : old + spent);
    logAt('aid-route', { id, target, room: at(id), old, spent, available, feet, reached });
    return { target, reached, spent };
  }
  return {
    sync,
    begin,
    pace,
    step,
    safe,
    subject,
    progress,
    adapters: [
      help,
      lift,
      ...(plan === 'mass' ? [spell('Mass Heal', 'main')] : []),
      spell('Healing Word', 'bonus'),
      spell('Heal', 'main'),
    ],
  };
}

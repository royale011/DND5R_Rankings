// Only use sightings and personal actions for decisions. The authority
// rechecks life, position, hands, payment and occupancy at execution.
import { plan } from './aftermath_config.mjs';

export function townCare(env) {
  const {
    pcs,
    ids,
    byId,
    zone,
    able,
    gear,
    view,
    range,
    data,
    move,
    visible,
    own,
    ref,
    cast,
    day,
    life,
    healAmount,
    note,
    frame,
  } = env;
  const patientOf = new Map(),
    tried = new Map(),
    leaving = new Set();
  const bodyMass = [145, 150, 140, 125];
  const heldBy = (id) => [...patientOf].find(([, q]) => q === id)?.[0] ?? null;
  const patient = (r) => byId.get(patientOf.get(r.id));
  function release(r, reason) {
    const t = patient(r);
    if (!t) return;
    patientOf.delete(r.id);
    note({ action: 'aid-set-down', id: r.id, target: t.id, point: [...t.xy], reason });
  }
  function check() {
    for (const r of pcs) {
      const t = patient(r);
      if (!t) continue;
      if (!able(r.actor) || t.actor.dead || t.actor.hp > 0 || zone(t) === 'south-safe')
        release(r, zone(t) === 'south-safe' ? 'safety' : 'condition');
    }
  }
  function load(r, t) {
    const capacity = data.qualified[data.picks[r.pc]].strength * 15;
    const weight = gear.weight(r.id) + gear.weight(t.id) + bodyMass[t.pc];
    return { capacity, weight, drag: weight > capacity };
  }
  function carry(r, budget) {
    const t = patient(r);
    if (!t) return false;
    const { weight, capacity, drag } = load(r, t);
    if (gear.free(r.id) < 2 || weight > capacity * 2) {
      release(r, 'capacity');
      return false;
    }
    const speed = drag ? Math.min(budget, 5) : budget;
    const extra = drag ? Math.min(5, r.actor.p.speed) : r.actor.p.speed;
    own(r.pc, r.id, 'Dash', ref('Dash'), () => ({ extraMovement: extra, carried: t.id }));
    move(r, [r.xy[0], -250], speed + extra);
    check();
    return true;
  }
  function call(r, v, budget) {
    check();
    if (plan === 'usual' || zone(r) === 'south-safe') return false;
    if (carry(r, budget)) return true;
    const i = r.pc;
    const names = tried.get(r.id) ?? new Set();
    tried.set(r.id, names);
    const mates = v.allies.filter((t) => ids.includes(t.id) && t.id !== r.id && t.visible);
    for (const x of mates) if (!x.down) names.delete(x.id);
    const clear = !v.foes.length;
    const choices = mates
      .filter((x) => x.down && !x.dead && !heldBy(x.id) && byId.get(x.id).xy[1] > -245)
      .sort((a, b) => a.distance - b.distance || a.id.localeCompare(b.id));
    const word = v.spells.includes('Healing Word') && v.own.bonus;
    const cure = v.spells.includes('Cure Wounds') && gear.free(r.id) > 0;
    const spare = v.spells.includes('Spare the Dying');
    // Do not use up an action pursuing an unknown location. Commit to
    // one turn's approach, or further travel when the street looks clear.
    const reach = word ? 60 : spare ? 30 : 5;
    const victim = choices.find(
      (x) =>
        (clear || x.distance <= budget + reach) &&
        (!names.has(x.id) ||
          word ||
          cure ||
          (clear &&
            gear.free(r.id) >= 2 &&
            load(r, byId.get(x.id)).weight <= 2 * load(r, byId.get(x.id)).capacity)),
    );
    if (!victim) return false;
    const t = byId.get(victim.id);
    const first = victim.distance;
    if (withdrawal(r, v) && (!word || first > 60)) return false;
    const ordinary = env.normal(v);
    // Keep the usual main action and any already proposed aid in range.
    if (plan !== 'forward') {
      if (ordinary.bonus?.name === 'Healing Word' && ids.includes(ordinary.bonus.target)) return false;
      if (!clear && !word && !spare && first > 5) return false;
      if (!clear && v.foes.some((x) => x.distance <= 5) && first > reach) return false;
    }
    const desired = word ? 60 : cure && first <= budget + 5 ? 5 : spare && !names.has(t.id) ? 30 : 5;
    if (first > desired) move(r, t, budget, { desired });
    if (!able(r.actor) || frame().movementUnresolved || !visible(r, t) || t.actor.hp || t.actor.dead)
      return true;
    const distance = range(r, t);
    const proof = { target: t.id, from: [...r.xy], to: [...t.xy], distance, first };
    const current = view(i).spells;
    if (word && distance <= 60 && current.includes('Healing Word')) {
      const rank = cast(i, 'Healing Word');
      if (rank !== null) {
        const a = r.actor;
        a.bonus = false;
        const before = life(t.actor),
          rolled = day.rd[i].sum(2 * rank, 4) + a.p.prime,
          restored = healAmount(t.actor, rolled);
        note({
          ...proof,
          action: 'Healing Word',
          id: r.id,
          rank,
          rolled,
          restored,
          before,
          after: life(t.actor),
          sourceRef: ref('Healing Word'),
        });
        own(i, r.id, 'Dodge', ref('Dodge'), () => {
          r.dodging = budget > 0;
          return { aid: t.id };
        });
        return true;
      }
    }
    if (cure && distance <= 5 && current.includes('Cure Wounds')) {
      const rank = cast(i, 'Cure Wounds');
      if (rank !== null) {
        own(i, r.id, 'Cure Wounds', ref('Cure Wounds'), () => {
          const before = life(t.actor),
            rolled = day.rd[i].sum(2 * rank, 8) + r.actor.p.prime,
            restored = healAmount(t.actor, rolled);
          return { ...proof, rank, rolled, restored, before, after: life(t.actor) };
        });
        return true;
      }
    }
    if (
      !names.has(t.id) &&
      spare &&
      distance <= 30 &&
      current.includes('Spare the Dying') &&
      cast(i, 'Spare the Dying') !== null
    ) {
      own(i, r.id, 'Spare the Dying', ref('Spare the Dying'), () => {
        names.add(t.id);
        t.actor.stable = true;
        t.actor.failures = 0;
        t.actor.successes = 0;
        return { ...proof, stable: true };
      });
      return true;
    }
    if (distance <= 5 && !names.has(t.id)) {
      own(i, r.id, 'aid-check', ref('life'), () => {
        const die = day.rd[i].die(20),
          mod = r.actor.p.mod.Medicine;
        const success = die + mod >= 10;
        if (success) {
          t.actor.stable = true;
          t.actor.failures = 0;
          t.actor.successes = 0;
        }
        names.add(t.id);
        return { ...proof, die, mod, success };
      });
      return true;
    }
    if (distance <= 5 && clear && gear.free(r.id) >= 2 && names.has(t.id)) {
      const value = load(r, t);
      if (value.weight <= value.capacity * 2) {
        own(i, r.id, 'aid-lift', ref('Carrying Capacity'), () => {
          patientOf.set(r.id, t.id);
          return { ...proof, ...value, hands: gear.free(r.id), body: bodyMass[t.pc] };
        });
        return true;
      }
    }
    if (first > desired) {
      own(i, r.id, 'Dodge', ref('Dodge'), () => {
        r.dodging = budget > 0;
        return { aid: t.id };
      });
      return true;
    }
    return false;
  }
  // Agree at the outset to retire at half health, or on seeing a
  // fallen party member. This is a separate order, not a probability.
  function withdrawal(r, v) {
    if (!['fallBack', 'ordinaryBack'].includes(plan)) return null;
    if (
      v.own.hp * 2 <= r.actor.p.hp ||
      v.allies.some((t) => ids.includes(t.id) && t.visible && (t.down || t.dead))
    )
      leaving.add(r.id);
    if (!leaving.has(r.id)) return null;
    const order = env.normal({ ...v, order: { ...v.order, goal: 'withdraw' } });
    const target = v.allies.find(
      (t) => t.visible && t.down && !t.dead && ids.includes(t.id) && t.distance <= 60,
    );
    if (target && v.own.bonus && v.spells.includes('Healing Word'))
      order.bonus = { name: 'Healing Word', target: target.id };
    if (zone(r) === 'south-safe') return { kind: 'wait' };
    return order;
  }
  return { heldBy, patient, call, check, withdrawal };
}

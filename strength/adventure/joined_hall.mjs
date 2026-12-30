// Encounter-specific conditions. The two rooms share one native initiative,
// clock, ledger and cast history. No score or future outcome is an input.
import assert from 'node:assert/strict';

export function effort({ feet, available, speed, bonus, always }) {
  assert.ok([feet, available, speed].every((x) => Number.isInteger(x) && x >= 0));
  const useBonus = bonus && (always || feet > available);
  const amount = available + (useBonus ? speed : 0);
  const main = always || feet > amount;
  return { useBonus, main, allowance: amount + (main ? speed : 0) };
}
export function chamber(active, mode, arrival, retreat, deliberate) {
  assert.ok(['room', 'threshold', 'arrival'].includes(mode));
  return active || arrival || (retreat && (mode === 'threshold' || deliberate));
}
export const concentrationDC = (damage) => Math.max(10, Math.min(30, Math.floor(damage / 2)));

export function link(api, { D, S, ids, real, F1, attack, save, moveNpc, across, signal, clockRoom, lose }) {
  const {
    space,
    dragon,
    unit,
    log,
    visible,
    able,
    arrangement: { options: o },
    clock,
    stopped,
  } = api;
  const warned = new Set();
  let delayed = null,
    triggered = null,
    partyEntered = false,
    spell = null,
    used = false;
  const zone = (t) => space.zone(t);
  const here = (t) => space.copy(t);
  const cost = (id, to, initial) => {
    let spent = 0,
      from = here(id),
      carry = initial;
    for (const p of to) {
      const [charge, next] = space.walk.price(from, p, carry);
      spent += charge;
      carry = next;
      from = p;
    }
    return { spent, from };
  };

  function notify() {
    for (const t of ids) if (able(t)) warned.add(t);
    log('heard-order', { listeners: [...warned] });
  }
  function enter(id) {
    if (id !== S) partyEntered = true;
    const awake = clockRoom();
    const on = chamber(awake, o.activation, partyEntered, id === S, delayed !== null);
    if (!awake && on) signal('entry', id);
    if (id !== S && triggered === null) {
      triggered = clock();
      log('first-arrival', {
        id,
        hp: dragon.hp,
        bonds: dragon.bonds,
        atDoor: here(id),
        team: ids.map((t) => [t, here(t), unit(t).hp, !!unit(t).dead, [...unit(t).slots]]),
      });
    }
  }
  function wait(id, round) {
    if (!o.pause || partyEntered || !warned.has(id) || zone(S) !== real) return false;
    if (delayed === null) {
      delayed = round;
      log('regroup', { id, round0: round });
      if (!clockRoom()) signal('regroup', id);
    }
    return delayed === round;
  }

  function react(id, from, dest) {
    if (!ids.includes(id) || !able(id) || !able(S) || !unit(S).react || zone(id) !== zone(S)) return true;
    const origin = here(S),
      before = space.dist(from, origin),
      after = space.dist(dest, origin);
    if (before > 10 || after <= 10 || !visible(S, id, 10)) return true;
    log('opportunity', { id, before, after, origin, from: here(id), to: dest, taken: o.react });
    if (!o.react) return true;
    unit(S).react = false;
    attack(S, id, 'Departing reach', 12, [
      [2, 6, 7, 'piercing'],
      [4, 8, 0, 'cold'],
    ]);
    log('after-reaction', { id, hp: unit(id).hp, active: able(id) });
    return able(id);
  }
  space.walk.interrupt(react);

  function advance(id, ctx, left, round) {
    const a = unit(id);
    if (wait(id, round)) {
      ctx.spendMain('Regroup');
      log('deliberate-wait', { id });
      return 0;
    }
    const pass = ids.filter((p) => p !== id);
    const start = here(id);
    space.walk.rubble((p) => pass.some((t) => unit(t).dead && here(t).x === p.x && here(t).y === p.y));
    const bonus = id === 'Rogue' && o.sprint && a.bonus && a.p.cls === 'Rogue' && a.p.level >= 2;
    const total = left + (bonus ? 2 : 1) * a.p.speed;
    const steps = space.enterRoom(id, pass, total);
    const { spent, from } = cost(id, steps, space.walk.initial(id));
    const reaches = from.y >= 1,
      need = spent;
    const pay = effort({
      feet: need,
      available: left,
      speed: a.p.speed,
      bonus: !!bonus,
      always: o.alwaysDash,
    });
    log('run-plan', { id, start, available: left, speed: a.p.speed, spent, reaches, need, ...pay });
    if (pay.useBonus) {
      a.bonus = false;
      log('cunning-dash', { id, speed: a.p.speed, bonusLeft: a.bonus });
    }
    if (pay.main) ctx.spendMain('Dash: pursue');
    left = pay.allowance;
    for (const p of steps) {
      if (here(id).y === 0 && p.y === 1) {
        const origin = here(id);
        if (!react(id, origin, { ...p, zone: real })) break;
        const [feet] = space.walk.price(origin, p, space.walk.initial(id));
        assert.ok(left >= feet && origin.x === p.x && across(id, pass, feet - 5));
        left -= feet;
        continue;
      }
      if (!space.move(id, p.x, p.y, left, pass)) {
        assert.ok(!able(id), 'route broke without interruption');
        break;
      }
      left -= space.walk.spent(id);
      log('move', { id, to: here(id), left });
    }
    space.walk.rubble(() => false);
    if (!space.standing(id)) lose('forced-overlap');
    return able(id) ? left : 0;
  }

  // Free the landing when there is movement left. Never push someone out
  // of the way or spend an extra turn at the connection.
  function clearSill(id, left) {
    if (able(id) && zone(id) === real && here(id).y === 1) {
      const p = space.next(id, (k) => k.y > 1);
      if (p && left >= 5 && space.move(id, p.x, p.y, left)) {
        left -= space.walk.spent(id);
        log('move', { id, to: here(id), left });
      }
    }
    return left;
  }

  function breakSpell(reason) {
    if (!spell) return;
    log('rite-lost', { id: S, target: spell.target, reason, actions: spell.actions });
    spell = null;
  }
  function injury(amount) {
    if (!spell) return;
    if (!able(S)) return breakSpell('defeated');
    const dc = concentrationDC(amount);
    if (!save(S, dc, 2, S, 'Concentration', { lr: false })) breakSpell('damage');
  }
  function rite(retreat) {
    if (zone(S) !== F1 || !o.humanoid) return false;
    const target =
      spell?.target ??
      ids
        .filter((t) => zone(t) === F1 && unit(t).dead)
        .sort((a, b) => space.distance(S, a) - space.distance(S, b))[0];
    if (!target || (used && !spell)) return false;
    // When both instructions apply, test withdrawal separately from
    // persistence. Casting does not create a creature on the first turn.
    if (retreat && !o.persist) {
      if (!used) log('rite-deferred', { id: S, target });
      breakSpell('withdraw');
      return false;
    }
    if (!spell) {
      moveNpc(S, (p) => space.dist(p, here(target)) <= 10, unit(S).m.speed.fly.number);
      if (space.distance(S, target) > 10) {
        log('rite-approach', { id: S, target, feet: space.distance(S, target) });
        return true;
      }
      used = true;
      log('rite-begin', { id: S, target, feet: space.distance(S, target) });
      if (stopped(S)) {
        log('rite-countered', { id: S, target });
        return true;
      }
      spell = { target, start: clock(), actions: 0 };
    }
    if (clock() - spell.start >= 60) {
      assert.equal(spell.actions, 10);
      log('rite-due', { id: S, target, actions: spell.actions });
      lose('ghoul-turns');
      return true;
    }
    spell.actions++;
    log('rite-action', { id: S, target, count: spell.actions, elapsed: clock() - spell.start });
    return true;
  }
  return {
    notify,
    enter,
    advance,
    clearSill,
    injury,
    rite,
    waiting: () => o.pause && !partyEntered,
    heard: (t) => warned.has(t),
  };
}

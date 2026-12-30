// Controlled F2 stress test. No adjudicated free-form request. The Wizard
// promises not to cast again after Instant Health in this short encounter.
import assert from 'node:assert/strict';
import { scoped } from './draw_scopes.mjs';
import { singleSpellHealing } from './f2-original.mjs';

export function wishCost(kind, t) {
  const copy = kind === 'copy';
  assert.ok(copy || kind === 'restore' || kind === 'standby');
  assert.ok(t.spell === (copy ? 'Heal' : 'Wish') && t.route === (copy ? 'wish' : 'slot'));
  assert.ok(t.rank === (copy ? 6 : 9) && t.slotRank === 9 && t.channel === 'main' && t.duration === 6);
  return { copy, slot: 9 };
}
export function backup(
  { day, D, ids, members, dragon, unit, visible, ticket, pay, stopped, log, space },
  kind,
) {
  const id = 'Wizard';
  // A volunteered commitment made during the briefing, not a mid-battle
  // inspection. Only the designated volunteer checks their own preparation.
  const second = members.get('Cleric').actor;
  const promised = kind === 'standby' && second.prepared.has('Mass Heal') && second.slots[8] > 0;
  let strain = null,
    seen = false,
    deferred = false;
  return {
    observed(who, spell) {
      if (promised && who === 'Cleric' && spell === 'Mass Heal' && visible(id, who, 60)) {
        seen = true;
        log('noticed-treatment', { id, from: who, feet: space.distance(id, who) });
      }
    },
    keepNinth: () => promised && deferred && !seen && !dragon.dead && dragon.bonds === 'bound',
    resting: (who) => who === id && strain !== null,
    tryCast(who, ctx) {
      const a = unit(id);
      if (
        who !== id ||
        strain ||
        !ctx.main() ||
        dragon.dead ||
        dragon.bonds !== 'bound' ||
        !visible(id, D, 60) ||
        !a.prepared.has('Wish')
      )
        return false;
      if (promised && !seen && !deferred && visible(id, 'Cleric', 60) && unit('Cleric').hp > 0) {
        deferred = true;
        log('reserve-Wish', { id, feet: space.distance(id, 'Cleric'), slots: a.slots[8] });
        return false;
      }
      const copy = kind === 'copy';
      const q = copy ? ticket(id, 'Heal', 6, 'wish') : ticket(id, 'Wish', 9);
      if (!q) return false;
      wishCost(kind, q.t.cost);
      const targets = [
        D,
        ...(copy ? [] : ids.filter((p) => !unit(p).dead && (p === id || visible(id, p, 60)))),
      ];
      const prior = a.slots[8];
      ctx.spendMain('Wish');
      if (stopped(id)) {
        assert.equal(a.slots[8], prior);
        log('wish-attempt', {
          id,
          option: kind,
          interrupted: true,
          prior,
          remaining: a.slots[8],
          targets,
          changes: [],
          strain,
        });
        return true;
      }
      pay(id, q);
      assert.equal(a.slots[8], prior - 1);
      const changes = targets.map((t) => {
        const patient = t === D ? dragon : unit(t);
        assert.ok(!patient.dead && visible(id, t, 60));
        const hp = patient.hp,
          cap = patient.p.hp;
        const healed = singleSpellHealing(a, patient, copy ? ['wish', 6] : ['slot', 9], copy ? 70 : cap - hp);
        assert.equal(healed, Math.min(copy ? 70 : cap, cap - hp));
        // F2 has no active Greater Restoration conditions. The dragon's
        // bonds change only through the existing maximum-HP rule.
        if (t === D && healed) dragon.sccNear.set(a.sccIndex, day.sccTime ?? 0);
        return [t, space.distance(id, t), hp, cap, healed, patient.hp];
      });
      if (!copy) {
        const rng = scoped(day, day.rd[a.sccIndex], 'other', 'wish-stress', id);
        const days = [rng.die(4), rng.die(4)],
          roll = rng.die(100);
        strain = { strength: 3, days, roll, lost: roll <= 33, noFurtherSpells: true };
      }
      log('wish-attempt', {
        id,
        option: kind,
        interrupted: false,
        prior,
        remaining: a.slots[8],
        targets,
        changes,
        strain,
      });
      return true;
    },
  };
}

// Extra local controls only: a remote survivor or a casualty after release.
import assert from 'node:assert/strict';
import { scoped, windowOf, ledger } from './draw_scopes.mjs';
import { ids, D } from './icecrown_geometry.mjs';
import { healAmount } from './f2-original.mjs';
import { evidence } from './receipt_hall.mjs';

export function extension() {
  let h, plan, space, limit;
  const journal = [],
    pending = new Map(),
    prone = new Set();
  const member = (id) => h.party.actors.find((x) => x.id === id);
  const unit = (id) => member(id).actor;
  const able = (id) => !unit(id).dead && unit(id).hp > 0;
  const note = (kind, data) => journal.push({ kind, at: h.session.now, ...data });
  const state = () =>
    ids.map((t) => [t, unit(t).hp, !!unit(t).dead, !!unit(t).stable, !!unit(t).di, [...unit(t).slots]]);
  const places = () => [...ids, D].map((t) => [t, space.copy(t)]);
  const items = Array.from({ length: 4 }, (_, i) => 'life-crystal-' + (i + 1));
  const carriers = () => items.map((t) => h.session.position(t).holder);
  const claim = () => {
    const m = member('Cleric');
    if (!able('Cleric') || m.identity !== 'Cleric' || !m.actor.di) return null;
    for (const g of m.sourceInventory.filter(
      (s) => s.resource === 'Raise Dead' && s.families.includes('intervention'),
    )) {
      const c = { grantId: g.grantId, spell: g.resource, route: 'intervention', rank: 5 };
      const [q] = m.io.enumerate({ actorId: m.id, claim: c }, m.io.snapshot());
      if (q?.cost.channel === 'main' && q.cost.duration === 6 && q.cost.slotRank === null) return c;
    }
    return null;
  };
  const adapter = {
    id: 'quiet-follow',
    edition: 'icc-return-v1',
    sourceRef: 'ICC#0c2',
    testRefs: ['tests/test_adventure_joined.py'],
    propose: () => [],
    precheck(obs, act) {
      const { id, kind } = plan;
      assert.ok(
        obs.actorId === id &&
          act.kind === kind &&
          able(id) &&
          !h.session.nativeActive &&
          h.session.now + 6 <= limit,
      );
      assert.ok(h.frost.monsters.every((x) => x.hp === 0));
      const spell = kind === 'raise' ? claim() : null;
      if (kind === 'raise')
        assert.ok(
          spell &&
            id === 'Cleric' &&
            space.distance(id, D) === 5 &&
            h.frost.dragon.dead &&
            h.session.now - h.frost.dragon.died < 864000,
        );
      return { duration: 6, channel: 'main', payment: spell ? { timing: 'start', claim: spell } : null };
    },
    begin: () => ({ ok: true }),
    world(ctx) {
      const t = ctx.attempt.patient;
      assert.ok(pending.get(t) === ctx.now && unit(t).stable && !unit(t).dead && !unit(t).hp);
      return { ok: true, apply: true };
    },
    resolve(ctx) {
      const { id, kind, trail } = plan;
      assert.ok(able(id));
      const effects = [];
      if (kind === 'raise') assert.ok(ctx.paid && !unit(id).di && h.frost.dragon.dead);
      if (kind === 'walk' && space.zone(id) === 'F1' && trail.at(-1).y >= 1)
        effects.push({
          kind: 'transfer',
          mode: 'movement',
          edgeId: 'F1-south-to-F2',
          ids: [id],
          from: 'F1',
          to: 'F2',
          loads: [{ id, units: 1 }],
          capacity: 1,
        });
      if (kind === 'take') {
        assert.ok(
          !h.frost.dragon.dead &&
            space.distance(id, D) === 5 &&
            h.frost.visible(id, D, 5) &&
            member(id).io.snapshot().state.inventory.freeHand &&
            carriers().every((t) => t === D),
        );
        for (const entityId of items)
          effects.push({ kind: 'custody', entityId, fromHolder: D, toHolder: id, at: 'F2' });
      }
      return { ok: true, apply: true, effects };
    },
    apply(ctx) {
      const patient = ctx.attempt.patient;
      if (patient) {
        pending.delete(patient);
        assert.equal(healAmount(unit(patient), 1), 1);
        prone.add(patient);
        note('wake', { id: patient, hp: unit(patient).hp });
        return;
      }
      const { kind, id, trail, pass } = plan;
      if (kind === 'walk') {
        const start = space.copy(id);
        let left = plan.left;
        const steps = [];
        for (const p of trail) {
          const from = space.copy(id);
          if (space.zone(id) === 'F1' && p.y === 1) {
            const [cost] = space.walk.price(from, p, space.walk.initial(id));
            assert.ok(from.x === p.x && from.y === 0 && cost <= left && space.walkAcross(id, 'F2', pass));
            left -= cost;
          } else {
            assert.ok(space.move(id, p.x, p.y, left, pass));
            left -= space.walk.spent(id);
          }
          steps.push([space.copy(id), left]);
        }
        prone.delete(id);
        assert.ok(space.standing(id));
        note('walk', { id, start, left: plan.left, steps });
      } else if (kind === 'raise') {
        const d = h.frost.dragon;
        if (plan.willing) {
          d.revive(1, 4);
          space.elf();
        }
        note('raise', {
          id,
          accepted: plan.willing,
          hp: d.hp,
          penalty: d.ordeal,
          place: space.copy(D),
          remaining: !!unit(id).di,
        });
      } else {
        assert.equal(kind, 'take');
        note('take', { id, items });
      }
    },
  };
  function act(id, kind, details = {}) {
    plan = { id, kind, ...details };
    const s = h.session;
    s.scheduleOwnTurn({ at: s.now, actorId: id, sourceRef: 'XPHB:23#YourTurn' });
    s.advanceTo(s.now);
    const [quote] = s.quotes(id, { adapterId: adapter.id, kind });
    assert.ok(quote);
    const end = s.now + 6,
      handle = s.start(quote);
    s.advanceTo(end);
    assert.ok(s.audit().some((e) => e.actionId === handle && e.type === 'completion'));
    assert.equal(space.zone(id), s.position(id).at);
  }
  function meet(id) {
    const seen = new Set(),
      pass = ids.filter((t) => t !== id);
    while (space.zone(id) !== 'F2' || space.distance(id, D) > 5) {
      const key = JSON.stringify(space.copy(id));
      if (seen.has(key) || h.session.now + 6 > limit) return false;
      seen.add(key);
      space.walk.begin(id);
      const speed = unit(id).p.speed,
        left = prone.has(id) ? Math.ceil(speed / 2) : speed;
      const trail =
        space.zone(id) === 'F1' ? space.enterRoom(id, pass, left) : space.contact(id, D, pass, left);
      if (!trail.length) return false;
      act(id, 'walk', { left, pass, trail });
    }
    return true;
  }
  function continueAfter(host, q) {
    h = host;
    space = h.frost.space;
    const original = h.resolution();
    if (
      !original.chamber.allDefeated ||
      original.delivered ||
      !ids.some((t) => !unit(t).dead) ||
      (!h.frost.dragon.dead && ids.every((t) => space.zone(t) === 'F2'))
    )
      return null;
    assert.ok(
      !h.session.nativeActive &&
        !original.gap &&
        h.frost.dragon.bonds === 'unbound' &&
        carriers().every((t) => t === D),
    );
    const start = h.session.now,
      before = state(),
      initial = places();
    limit = start + q.duration;
    windowOf(h.day, 'encounter', 0, 'quiet');
    space.walk.rubble((p) =>
      ids.some((t) => unit(t).dead && space.copy(t).x === p.x && space.copy(t).y === p.y),
    );
    const frames = h.frost.journal.filter((e) => e.kind === 'roster');
    for (const [i, t] of ids.entries()) {
      if (able(t) || unit(t).dead) continue;
      assert.ok(unit(t).stable);
      let j = frames.length - 1;
      while (j && frames[j - 1].crew[i][2]) j--;
      const hours = scoped(h.day, h.day.rd[i], 'recovery', t).die(4),
        since = frames[j].at,
        due = since + 3600 * hours;
      pending.set(t, due);
      h.session.schedule({ at: due, adapterId: adapter.id, patient: t, sourceRef: 'XPHB:29#stable' });
      note('stable', { id: t, since, due, hours });
    }
    let outcome = 'no-authority';
    for (let i = 0; i <= ids.length + 1; i++) {
      if (h.frost.dragon.dead) {
        if (claim()) {
          if (!meet('Cleric') || h.session.now + 6 > limit) {
            outcome = 'open';
            break;
          }
          act('Cleric', 'raise', { willing: q.willing });
          if (!q.willing) {
            outcome = 'refused';
            break;
          }
          continue;
        }
      } else {
        const receiver = ['Rogue', 'Wizard', 'Cleric', 'Warlock'].find(able);
        if (receiver) {
          note('appointed', { id: receiver });
          if (!meet(receiver) || h.session.now + 6 > limit) {
            outcome = 'open';
            break;
          }
          act(receiver, 'take');
          assert.ok(carriers().every((x) => x === receiver) && evidence(h.session).includes(receiver));
          outcome = 'received';
          break;
        }
      }
      if (!pending.size) break;
      const due = Math.min(...pending.values());
      h.session.advanceTo(Math.min(limit, due));
      if (due > limit) {
        outcome = 'open';
        break;
      }
    }
    assert.deepEqual(h.session.assessment().executionFaults, []);
    const d = h.frost.dragon;
    return {
      start,
      limit,
      end: h.session.now,
      before,
      team: state(),
      initial,
      places: places(),
      custody: carriers(),
      hp: d.hp,
      alive: !d.dead,
      penalty: d.ordeal,
      journal,
      outcome,
      words: ledger(h.day).filter(([k]) => k[2] === 'quiet'),
    };
  }
  return { adapter, continueAfter };
}

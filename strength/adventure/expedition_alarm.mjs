// Pre-initiative alarm and rescue. The original session owns positions,
// actor identities, injury, native resources, transfers and the action clock.
import assert from 'node:assert/strict';
import { healAmount } from './native-battle.mjs';
import { binding } from './mountain_turns.mjs';
import { source, transfer } from './stone_party.mjs';
import { intercept } from './expedition_interception.mjs';
import { rule } from './expedition_pack.mjs';

const room = 'kitchen7',
  id = 'trail-response';
const tests = ['tests/test_adventure_expedition.py'];
export function contactClock({ session, edition }) {
  const inbox = new Map();
  let seq = 0;
  const adapter = {
    id,
    edition,
    testRefs: tests,
    sourceRef: source('east'),
    propose: () => [],
    world(ctx) {
      const req = inbox.get(ctx.attempt.key);
      assert.ok(req && ctx.now === req.at);
      return { ok: true, apply: true, effects: req.effects?.(ctx) ?? [] };
    },
    apply(ctx) {
      const key = ctx.attempt.key;
      inbox.get(key).apply(ctx);
      inbox.delete(key);
    },
  };
  function schedule(at, ref, label, apply, effects) {
    const key = ++seq;
    inbox.set(key, { at, apply, effects });
    session().schedule({ adapterId: id, at, sourceRef: ref, label, key });
  }
  return { adapter, schedule };
}
function life(actor) {
  return {
    hp: actor.hp,
    dead: !!actor.dead,
    stable: !!actor.stable,
    pass: actor.successes ?? 0,
    fail: actor.failures ?? 0,
  };
}
function stabilize(a) {
  if (a.dead || a.hp || a.stable) return false;
  a.stable = true;
  a.successes = 0;
  a.failures = 0;
  return true;
}

// The party does not choose a DC or know how far a sound will travel.
// Use one paired roll for the passage, not a fresh roll per listener.
export function response({ s, io, opts, draw, report, env, defense, field, incident }) {
  let audible = null;
  const ids = env.ids;
  report.sound = [];
  function notify(cue, id) {
    const heard = defense.stationed();
    const isolated = cue === 'isolated-injury';
    const at = s.now;
    if (audible === null) audible = draw('noise/a', 6) + draw('noise/b', 6);
    const range = audible * (cue === 'landing' ? 5 : 10);
    const seen = opts.hearing === 'visible';
    const trigger =
      !isolated &&
      heard.length > 0 &&
      (cue === 'fall' || seen || (opts.hearing !== 'screened' && range >= opts.distance));
    report.sound.push({ cue, at, audible, range, trigger });
    if (!trigger && !isolated) return null;
    // A single ordinary guard investigates the sound. The other occupants
    // hold area 5. Their starting assignments are NOT extra combatants.
    const guard = isolated
      ? null
      : (heard.find((x) => x.id.startsWith('reserve11-')) ?? heard.find((x) => x.id.startsWith('patrol-2-')));
    assert.ok(isolated || (guard && guard.hp !== 0 && s.position(guard.id).at === 'cave5'));
    const speed = binding.monsters.Orc.speed;
    const perTurn = speed * (opts.dash ? 2 : 1);
    const alarm = {
      cue,
      at,
      seen,
      station: heard.map((x) => x.id),
      guard: guard?.id ?? null,
      distance: opts.distance,
      perTurn,
      steps: [],
      aid: [],
      saves: [],
      atBottom: ids.filter((x) => io.at(x) === room),
    };
    if (isolated) report.isolated = alarm;
    else report.alert = alarm;
    assert.ok(io.at(id) === room);
    if (seen) {
      alarm.contact = at;
      return 'visible-contact';
    }
    const rounds = isolated ? 5 : Math.ceil(opts.distance / perTurn);
    const contact = at + rounds * 6;
    const patient = cue === 'fall' || isolated ? io.member(id).actor : null;
    const down = () => patient && !patient.dead && !patient.hp && !patient.stable;
    const onSite = () => ids.filter((x) => x !== id && io.at(x) === room && io.state(x).hp > 0);
    const available = (x) => s.nextOwnTurnAt(x) === s.now;
    const reserveSupply = () => {
      if (!field.medical.remaining) return null;
      const k = s.position('first-aid');
      return onSite().find((x) => k.holder === x && available(x) && io.state(x).inventory.freeHand);
    };
    function act() {
      if (!down()) return;
      const crew = onSite().filter(available);
      if (
        crew.includes('cleric') &&
        !opts.medicinesOnly &&
        !(isolated && report.quiet && io.state('cleric').con === 'Silence')
      ) {
        const priest = io.member('cleric').actor;
        const spell = 'Healing Word';
        if (priest.slots.some((n) => n > 0)) {
          const paid = io.cast(spell, id, (ctx, rank) => {
            const before = life(patient);
            const points = env.day.rd[1].sum(2 * rank, 4) + priest.p.prime;
            if (!patient.dead) healAmount(patient, points);
            alarm.aid.push({
              by: 'cleric',
              at: ctx.now,
              method: spell,
              rank,
              before,
              points,
              after: life(patient),
            });
          });
          if (paid) {
            report.casts.push(paid);
            return;
          }
        }
      }
      const kit = reserveSupply();
      const helper = kit ?? crew.sort((a, b) => io.state(b).mod.Medicine - io.state(a).mod.Medicine)[0];
      if (!helper) return;
      const method = kit ? "Healer's Kit" : 'Medicine';
      const mod = io.state(helper).mod.Medicine;
      io.turn(helper);
      io.step(
        [helper],
        'aid-' + id,
        6,
        rule(kit ? method : 'zero'),
        null,
        (ctx) => {
          const before = life(patient);
          const face = kit || !down() ? null : draw('aid/' + alarm.aid.length, 20);
          if (kit) {
            assert.ok(s.position('first-aid').holder === helper && field.medical.remaining > 0);
            field.medical.remaining--;
          }
          if (kit || (face !== null && face + mod >= 10)) stabilize(patient);
          alarm.aid.push({ by: helper, at: ctx.now, method, mod, face, before, after: life(patient) });
        },
        'main',
      );
    }
    // Six-second exploration intervals. A due save and a sentry's
    // movement are settled before an action finishing at the same instant.
    for (let i = 1; i <= rounds; i++) {
      const tick = at + 6 * i;
      function nextSave() {
        if (!down()) return;
        incident.schedule(tick, rule('zero'), 'death-save', (ctx) => {
          const before = life(patient);
          const face = draw('death/' + id + '/' + i, 20);
          const local = {
            die: (n) => {
              assert.equal(n, 20);
              return face;
            },
          };
          patient.deathSave(local);
          if (patient.stable) {
            patient.successes = 0;
            patient.failures = 0;
          }
          alarm.saves.push({ at: ctx.now, face, before, after: life(patient) });
        });
      }
      if (!opts.assistFirst) nextSave();
      if (!isolated)
        incident.schedule(
          tick,
          source('east'),
          'guard-advance',
          (ctx) => {
            alarm.steps.push({ at: ctx.now, feet: Math.min(perTurn, opts.distance - (i - 1) * perTurn) });
            if (i === rounds) {
              alarm.contact = tick;
              defense.arrive(guard.id);
            }
          },
          (ctx) => (i === rounds ? [transfer(ctx, guard.id, 'cave5', room)] : []),
        );
      act();
      assert.ok(s.now <= tick);
      s.advanceTo(tick);
      if (opts.assistFirst) {
        nextSave();
        s.advanceTo(tick);
      }
      if (isolated && !down()) break;
    }
    if (isolated) {
      assert.ok(!down());
      alarm.patient = life(patient);
      return patient.dead ? 'patient-died' : patient.hp ? 'patient-recovered' : 'awaiting-evacuation';
    }
    assert.ok(s.now === contact && alarm.contact === contact && s.position(guard.id).at === room);
    if (patient) alarm.patient = life(patient);
    return intercept({ s, io, alarm, opts, report, draw, incident });
  }
  notify.vacant = () => !defense.stationed().length;
  return notify;
}

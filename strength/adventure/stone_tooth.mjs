import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';
import { Dice } from './native-battle.mjs';
import { partyIO, REF, TEST, gear, source } from './stone_party.mjs';
import { campContact, garrison, HOUR, PATROLS } from './stone_clock.mjs';
import { climb } from './stone_reentry.mjs';

// These are matched counterfactuals, not player frequencies. The rope is in
// a separate paid cache outside the encounter from the start, never a reward
// for inspecting the chimney. Plans don't know a DC, roll, or patrol time.
export const plans = Object.freeze({
  noLead: { briefed: false },
  contact: { clear: false },
  town: { town: true },
  immediate: {},
  oldNavigation: { legacy: true },
  noReaction: { react: false },
  blindBend: { sight: false },
  short: { rest: 'short' },
  shortNoReaction: { rest: 'short', react: false },
  low: { rest: 'short', low: true },
  overnight: { rest: 'long' },
  replace: { rest: 'long', replace: true },
  noRetry: { again: false },
  unassisted: { guide: false },
  rope: { rope: true },
  ropeOnce: { rope: true, again: false },
  ropeQuiet: { rope: true, upQuiet: true },
  ropeNoHelp: { rope: true, guide: false },
  ropeInside: { rope: true, hearing: 'voice' },
  ropeWatch: { rope: true, hearing: 'arrival' },
  ropeNight: { rope: true, rest: 'long' },
  waitTwo: { rope: true, nights: 2 },
  waitFive: { rope: true, nights: 5 },
  exposed: { rope: true, nights: 2, camp: 60 },
});
for (const o of Object.values(plans)) Object.freeze(o);

// Independent addresses keep terrain, each traveler's successive attempts and
// the consequences paired even when another plan spends hit dice or reties knots.
export function faces(seed) {
  const used = new Set();
  return (label, sides) => {
    assert.ok(!used.has(label), 'duplicated draw: ' + label);
    used.add(label);
    const n = createHash('sha256')
      .update('1E/trail/1/' + seed + '/' + label)
      .digest()
      .readUInt32LE(0);
    return new Dice(n).die(sides);
  };
}

export function bindTrail(env) {
  const { ids, edition, entities, trail, seed, npc, session, gear: kit } = env;
  const { plan = 'immediate', ...extra } = trail;
  assert.ok(!Object.keys(extra).length && Object.hasOwn(plans, plan));
  const opts = {
    clear: true,
    briefed: true,
    again: true,
    guide: true,
    react: true,
    sight: true,
    camp: 120,
    hearing: 'fall',
    ...plans[plan],
  };
  const draw = faces(seed),
    io = partyIO(env);
  const zones = ['forest', 'lip', 'kitchen7'];
  const edges = [
    ['outside', 'forest', 1000],
    ['forest', 'lip', 6000],
    ['lip', 'kitchen7', 80],
  ].flatMap(([a, b, feet]) =>
    [
      [a, b],
      [b, a],
    ].map(([from, to]) => ({ id: from + '>' + to, from, to, feet, sourceRef: REF })),
  );
  const ropes = opts.rope ? ['cache-a', 'cache-b'] : [];
  for (const id of ropes) entities.push({ id, kind: 'item', zone: 'forest' });
  const known = new Map(ids.map((id) => [id, new Set(opts.briefed ? ['smoke'] : [])]));
  const view = (id) => ({ facts: [...(known.get(id) ?? [])] });
  let active = false,
    defense,
    cut = Infinity,
    contact = false;
  const marks = [];
  const calendar = {
    id: 'trail-calendar',
    edition,
    sourceRef: source('returns'),
    testRefs: TEST,
    propose: () => [],
    world(ctx) {
      assert.ok(active && PATROLS[ctx.attempt.index] === ctx.now && !contact);
      return { ok: true, apply: true };
    },
    apply(ctx) {
      const i = ctx.attempt.index;
      if (cut === ctx.now) contact = true;
      else defense.admit(i, ctx.now);
      marks.push({ ...defense.summary(ctx.now), contact });
    },
  };
  function run() {
    const s = session(),
      state = npc.status(),
      start = s.now;
    assert.ok(
      !active &&
        !s.nativeActive &&
        state.stopReason === 'regroup-at-outer-edge' &&
        ids.every((id) => io.at(id) === 'outside' && npc.point(id) === 20 && io.state(id).hp > 0) &&
        !state.material.length &&
        !s.assessment().executionFaults.length,
      'no verified regroup',
    );
    active = true;
    const report = {
      seed,
      plan,
      start,
      initial: io.balances(),
      marks,
      rests: [],
      nav: [],
      checks: [],
      casts: [],
      passages: [],
      cache: { items: ropes, prepaidCp: ropes.length * gear.itemCp, lb: ropes.length * gear.itemLb, knots: [] },
      rankEligible: false,
    };
    const finish = (stop) => {
      assert.deepEqual(s.assessment().executionFaults, []);
      const final = io.balances();
      const arrived = report.passages.filter((e) => e.to === 'kitchen7');
      const entrance = new Set(arrived.filter((x) => x.living).map((x) => x.id)).size === 4;
      const out = entrance && stop === 'back-in-forest' && final.every((p) => p.at === 'forest' && p.hp > 0);
      const events = s.audit().filter((e) => e.adapterId?.startsWith('trail-'));
      assert.ok(!events.some((e) => ['failure', 'world-failure', 'interruption'].includes(e.type)));
      const receipts = events
        .filter((e) => ['completion', 'world', 'payment'].includes(e.type))
        .map((e) => [e.id, e.at, e.actorId, e.type, e.declaration, e.effects, e.payment?.cost?.rank]);
      const digest = createHash('sha256').update(JSON.stringify(receipts)).digest('hex');
      return {
        ...report,
        at: s.now,
        stop,
        final,
        entrance: entrance || null,
        withdrawal: out || null,
        guards: defense
          ? {
              moves: defense.moves,
              repairBy: defense.repairBy,
              passed: defense.passed,
              end: defense.summary(s.now),
            }
          : null,
        actions: receipts.length,
        digest,
      };
    };
    if (!opts.clear) return finish('exit-contact-unbound');
    // The outer combat square is NOT a rest location.
    io.move(ids, 'forest', 600, source('slope'), 'leave-approach');
    report.offRoad = s.now;
    defense = garrison(state, s.now);
    if (campContact(opts.camp, true)) cut = PATROLS[0];
    PATROLS.forEach((at, index) =>
      s.schedule({ adapterId: 'trail-calendar', at, index, sourceRef: source('returns') }),
    );
    if (!ids.every((id) => view(id).facts.includes('smoke'))) return finish('no-recalled-lead');
    if (opts.town) {
      // Three days each way on foot in this fixture. No automatic purchase,
      // recovery or later return inferred from the travel lower bound.
      report.earliest = s.now + 6 * 24 * HOUR;
      assert.ok(report.earliest > PATROLS[1]);
      return finish('beyond-both-checkpoints');
    }
    // Stow anything still held after the original withdrawal. Equipment
    // previously dropped on the approach is never retrieved from here.
    for (const id of ids) {
      const held = io.state(id).inventory.held;
      if (!held.length) continue;
      assert.ok(id === 'rogue' && held.length === 1 && s.position(held[0]).holder === id);
      const [e] = io.step([id], 'stow-held-item', 6, REF, null, () => env.hands.get(id).delete(held[0]));
      report.stowed = { id, item: held[0], at: e.at, event: e.id };
    }
    const trip = (to, duration, action) => io.move(ids, to, duration, source('slope'), action);
    const nav = io.state('cleric').mod;
    let delay = 0;
    for (let i = 0; ; i++) {
      const roll = draw('navigate/' + i, 20),
        pass = roll + nav.Survival >= 10;
      const lost = pass ? 0 : draw('lost/' + i, 6) * (opts.legacy ? HOUR : HOUR / 10);
      report.nav.push({ at: s.now, roll, mod: nav.Survival, pass, lost });
      if (pass) break;
      delay += lost;
      // Outside the reviewed travel budget we need fatigue, a new camp
      // decision and a fresh route. Don't fabricate a successful arrival.
      if (delay + HOUR + 600 > 8 * HOUR) {
        report.remainingLost = lost;
        return finish('travel-needs-extension');
      }
      io.step(ids, 'off-course', lost, source(opts.legacy ? 'Becoming Lost' : 'Navigation'));
      if (!opts.legacy) break;
    }
    trip('lip', HOUR, 'reach-smoke-area');
    if (10 + io.state('cleric').mod.Perception < 15) return finish('search-needed');
    for (const id of ids) known.get(id).add('shaft');
    report.found = s.now;
    const nights = opts.nights ?? Number(opts.rest === 'long');
    const walkingBeforeReturn = 600 + delay + HOUR;
    if (opts.rest || nights || ropes.length) {
      if (walkingBeforeReturn + HOUR > 8 * HOUR) return finish('travel-needs-extension');
      trip('forest', HOUR, 'backtrack');
      if (opts.rest === 'short') report.rests.push(io.rest('short', cut, false));
      for (let n = 0; n < nights; n++) {
        const begin = (16 + n * 24) * HOUR;
        assert.ok(s.now <= begin);
        s.advanceTo(begin);
        const change = !!opts.replace && n === 0 && view('cleric').facts.includes('shaft');
        const period = io.rest('long', cut, change);
        report.rests.push(period);
        if (period.interrupted) {
          assert.ok(contact);
          return finish('patrol-contact-unbound');
        }
      }
      if (ropes.length) {
        assert.ok(gear.fixtureGrantsRope === false && io.at('rogue') === 'forest');
        const p = io.member('rogue').actor.p;
        assert.ok(p.cls === 'Rogue' && p.level === 3 && io.state('rogue').inventory.freeHands === 2);
        assert.ok((10 + 2 * p.stat[0]) * 15 >= gear.itemLb * 2 + kit.weight('rogue'));
        const [receipt] = io.step(['rogue'], 'collect-prepaid-rope', 12, source('Rope'), () =>
          ropes.map((entityId) => ({
            kind: 'custody',
            entityId,
            at: 'forest',
            fromHolder: null,
            toHolder: 'rogue',
          })),
        );
        report.cache.collection = receipt.id;
      }
      trip('lip', HOUR, 'retrace-observed-route');
    }
    report.approach = s.now;
    const stop = climb({ s, io, draw, opts, report, ropes, ids, dice: env.day.rd });
    if (stop) return finish(stop);
    if (!nights && walkingBeforeReturn + (opts.rest || ropes.length ? 3 : 1) * HOUR > 8 * HOUR)
      return finish('travel-needs-extension');
    trip('forest', HOUR, 'withdraw-via-slope');
    return finish('back-in-forest');
  }
  return Object.freeze({
    zones,
    edges,
    adapters: [...io.adapters, calendar],
    view,
    started: () => active,
    preferLow: (id) => active && id === 'wizard' && opts.low === true,
    fallTrigger: io.fallTrigger,
    run,
  });
}

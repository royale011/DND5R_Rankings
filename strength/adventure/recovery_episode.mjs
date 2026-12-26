// Rebuild the original actors on every branch. Nothing crosses between
// samples other than fixed opening conditions and the seed.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
const [base, raw] = process.argv.slice(2);
const load = (n) => import(pathToFileURL(resolve(base, 'adventure', n)));
const { openMountain, playMountain, ids } = await load('mountain.mjs');
const { objectives } = await load('recovery_credit.mjs');
const { plans } = await load('recovery_after.mjs');
const digest = (x) => createHash('sha256').update(JSON.stringify(x)).digest('hex');
const read = (r) => r.actors.map((x) => [x.id, x.point, x.hp, !!x.dead, !!x.stable, x.io.state.slots.slice(0, 2)]);
const horizon = 16 * 3600;

for (const { choice, seed, policy, plan, detail = false } of JSON.parse(raw)) {
  assert.ok(['ordinary', 'react', 'hurry'].includes(choice) && ['stand', 'wake', ...plans].includes(plan));
  const h = openMountain({
    seed,
    policy,
    variant: 'card',
    returnFixture: 'expedition',
    pace: choice === 'ordinary' ? 'ordinary' : 'fast',
    trail: { plan: 'outfitted' },
  });
  const s = h.session,
    t = h.referee.registry;
  const front = playMountain(h, { until: 510 });
  const prefix = digest(t.history);
  const opening = t.history.length;
  const reg = t.service();
  if (front.runState === 'await-recovery') assert.ok(front.at - reg.idleStart >= 18);
  const initial = read(front);
  const witness = front.actors
    .filter((p) => p.stable && p.point > 20)
    .map((p) => [p.id, p.point, t.observers(p.id)]);
  const before = t.service();
  let r = front,
    after = null,
    reason = r.runState;
  const resumed = [];
  if (plan === 'wake') {
    while (r.runState === 'await-recovery') {
      const due = t.recoveryDue();
      if (due >= horizon) {
        reason = 'before-next-long-rest';
        break;
      }
      assert.ok(due > s.now && resumed.length < 64);
      const previous = read(r);
      h.player.wait(due);
      const onset = read(h.result());
      const awakened = [];
      previous.forEach((x, i) => {
        const y = onset[i];
        assert.deepEqual(x[5], y[5]);
        if (x[2] !== y[2]) {
          assert.ok(x[2] === 0 && x[4] && !x[3] && y[2] === 1 && !y[4] && x[1] === y[1]);
          awakened.push(x[0]);
        }
      });
      assert.ok(awakened.length);
      s.startNative({ zone: 'outside', npcOperationId: 'wake-return' });
      while (h.player.inCombat() && s.now < Math.min(due + 510, horizon)) h.player.wait(s.now + 1);
      r = h.result();
      resumed.push({ due, awakened, end: r.at, stop: r.runState });
      reason = r.runState;
      if (s.now === horizon) {
        reason = 'before-next-long-rest';
        break;
      }
    }
  } else if (plans.includes(plan) && front.runState === 'await-recovery') {
    after = h.trail.after.run(plan, h.player.wait);
    reason = after.stop;
  }
  assert.deepEqual(s.assessment().executionFaults, []);
  const dead = h.party.actors.filter((m) => m.actor.dead).map((m) => m.id);
  const log = t.history;
  const present = after ? after.final.map((x) => [x.id, x.at, x.hp, x.dead, x.stable, x.slots]) : read(r);
  const arrivals = {};
  for (const [id, at] of Object.entries(r.state.departed)) {
    const x = log.findLast((e) => e.action === 'withdrew' && e.id === id && e.at === at);
    assert.ok(x);
    const member = h.party.actors.find((m) => m.id === id);
    const safe = s.position(id).at === 'outside' && (member.actor.hp > 0 || member.actor.stable);
    const helper = x.via === 'self' ? id : x.via;
    if (helper !== id) {
      assert.ok(log.some((e) => e.action === 'lift' && e.id === id && e.actorId === helper && e.at <= at));
    }
    arrivals[id] = {
      patient: id,
      helper,
      cause: helper === id ? 'self' : 'party',
      at,
      deliveredAt: at,
      escapedAt: at,
      acted: true,
      safe,
      alive: !dead.includes(id),
      reachable: true,
    };
  }
  for (const e of after?.proof ?? []) arrivals[e.patient] = e;
  const credit = objectives({ crew: ids, entered: r.state.reached, arrivals, dead, at: s.now });
  const events = log.filter((q) =>
    [
      'head-count',
      'aid-before-meeting',
      'approach-injury',
      'visible-healing-offer',
      'lift',
      'hp-restored',
      'stable-recovery-scheduled',
      'stable-recovery',
      'withdrew',
      'passed-door',
      'reached-west-hall',
    ].includes(q.action),
  );
  const record = {
    opening,
    choice,
    seed,
    policy,
    plan,
    prefix,
    entry: r.state.reached,
    arrivals,
    dead,
    credit,
    reason,
    final: present,
    at: s.now,
    initial,
    start: front.at,
    first: front.runState,
    service: before,
    bridge: front.state.ropes,
    barred: front.state.door.barred,
    witness,
    resumed,
    history: digest(log),
    actions: events.map((x) => [
      x.at,
      x.action,
      x.actorId ?? x.speaker ?? x.id,
      x.via ?? x.target ?? x.spell ?? x.due ?? null,
    ]),
    material: r.state.material,
    after,
    rankEligible: false,
  };
  assert.ok(!credit.withdrawal || !dead.length);
  const interruptions = record.material.map((x) => x.reason);
  if (!detail)
    console.log(
      JSON.stringify({
        choice,
        seed,
        policy,
        plan,
        prefix,
        through: s.now,
        reason,
        dead,
        credit,
        interruptions,
        initial: initial.map((x) => x[2]),
        headCount: events.filter((x) => x.action === 'head-count').length,
        first: front.runState,
        receipt: digest(record),
      }),
    );
  else console.log(JSON.stringify(record));
}

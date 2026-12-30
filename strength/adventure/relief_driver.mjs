// The only injected choice is a new assignment offer. The battle engine owns
// all movement, payment, stabilization, pursuit, rest and delivery.
import { readFileSync, writeFileSync, appendFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';

const root = resolve(process.argv[2]),
  part = Number(process.argv[3]),
  n = Number(process.argv[4]);
const { paths, records } = JSON.parse(readFileSync(resolve(root, 'cases.json')));
const drivers = {};
for (const [k, entries] of Object.entries(paths)) {
  drivers[k] = {};
  for (const [p, dir] of Object.entries(entries))
    drivers[k][p] = await import(pathToFileURL(resolve(root, dir, 'adventure/fungi.mjs')));
}

function play(c, foe, plan) {
  const driver = drivers[c.key][plan];
  const { seed, geometry, policy, armor } = c;
  const t = driver.openFungi({
    level: 2,
    aftermath: foe,
    reroll: false,
    seed,
    geometry,
    policy,
    pursuit: 'active',
    response: 'pull',
    observeUntil: 36 * 3600,
  });
  const r = driver.playFungi(t, { armor, departure: 'stable' });
  assert.deepEqual(r.coverage.executionFaults, []);
  assert.ok(!r.coverage.testingOnly && r.battle.verifiedFinish && r.at < 36 * 3600);
  const actors = t.player.ids,
    a = t.session.audit();
  const events = (name) => a.filter((e) => e.detail?.action === name);
  const choices = events('relief-option');
  const accepted = choices.filter((e) => e.detail.accept);
  const final = a.findLast((e) => e.type === 'native-step').after;
  const states = t.day.party
    .map((m, i) =>
      m.dead ? 'D' : t.session.position(actors[i]).at === 'dragons-rest' && m.hp > 0 ? 'A' : '?',
    )
    .join('');
  assert.match(states, /^[AD]{4}$/);
  if (r.giftAt !== null) {
    assert.equal(r.giftAt, 64800);
    assert.equal(r.goals.supplies.points, 32.5);
    assert.equal(r.goals.midnight.points, 0);
  }
  if (r.tarakAt !== null) assert.ok(r.giftAt !== null && r.tarakAt > r.giftAt);
  for (const x of events('withdrawal')) {
    const d = x.detail;
    assert.ok(d.spent <= d.available + 1e-6 && d.remaining >= 0);
    const [p, q] = d.paths;
    const delta = (s) => s.to.map((v, i) => v - s.from[i]);
    assert.ok(Math.abs(Math.hypot(...delta(p)) / d.rate - d.spent) < 1e-6);
    if (q) assert.ok(d.rate <= 0.5 && delta(q).every((v, i) => Math.abs(v - delta(p)[i]) < 1e-6));
  }
  let carried = 0,
    reached = 0;
  for (const e of accepted) {
    const d = e.detail;
    assert.ok(d.cost <= d.available + 1e-6 && d.free >= 1 && d.hp > 0 && d.rate <= 0.5);
    const start = a.indexOf(e),
      steps = [];
    for (let j = start + 1; j < a.length; j++) {
      if (a[j].type === 'native-step') break;
      if (a[j].detail?.action) steps.push(a[j].detail);
    }
    const hold = steps.find(
      (x) => x.action === 'grapple-rescue' && x.actorId === d.actorId && x.target === d.patient,
    );
    if (!hold) {
      assert.ok(steps.some((x) => x.action === 'Healing Word' && x.target === d.patient));
      continue;
    }
    assert.ok(hold.feet <= 5 + 1e-7 && hold.load.hands > 0 && hold.load.pace > 0);
    const walk = steps.find(
      (x) => x.action === 'withdrawal' && x.paths[1]?.id === d.patient && x.actorId === d.actorId,
    );
    assert.ok(walk);
    for (const [i, p] of walk.paths.entries())
      assert.ok(Math.hypot(...p.to.map((v, j) => v - d.pair[i][j])) < 1e-6);
    const pay = steps
      .filter((x) => x.action === 'withdrawal' && x.actorId === d.actorId)
      .slice(0, d.approach ? 2 : 1);
    assert.ok(Math.abs(pay.reduce((n, x) => n + x.spent, 0) - d.cost) < 1e-6);
    if (d.disengage)
      assert.ok(
        steps.some((x) => x.action === 'Disengage' && x.channel === 'bonus' && x.actorId === d.actorId),
      );
    carried++;
    if (walk.paths.every((p) => p.to[0] <= -20 + 1e-7)) reached++;
  }
  let first = null;
  if (choices.length) {
    const e = choices[0],
      { accept, ...proposal } = e.detail;
    // Compare from departure through the last event before the offer.
    const digest = createHash('sha256');
    // A native-step is a whole turn. Its after snapshot already includes
    // spending after this choice. Compare the ACTUAL observation inside
    // that turn and the full after snapshots of earlier native steps.
    const prior = a.slice(0, a.indexOf(e));
    const cut = prior.findLastIndex((x) => x.type === 'native-step');
    const prompt = prior.at(-1).detail;
    assert.ok(cut >= 0 && prompt.action === 'candidate-before-withdrawal');
    assert.equal(prompt.actorId, proposal.actorId);
    assert.equal(prompt.observation.own.hp, proposal.hp);
    assert.equal(prompt.observation.movement, proposal.available);
    for (const [index, x] of prior.entries()) {
      const snapshot = index < cut ? x.after : x.before;
      const d = x.detail;
      if (x.type === 'native-step' || d?.action)
        digest.update(
          JSON.stringify([
            x.at,
            x.actorId,
            x.type,
            x.boundary,
            d?.action,
            d?.actorId,
            d?.target,
            d?.decision,
            d?.damage,
            d?.from,
            d?.to,
            d?.paths,
            d?.observation,
            snapshot &&
              actors.map((id) => {
                const h = snapshot[id]?.state;
                return [h?.hp, h?.dead, h?.slots];
              }),
          ]),
        );
    }
    first = {
      ...proposal,
      helper: actors.indexOf(proposal.actorId),
      index: actors.indexOf(proposal.patient),
      prefix: digest.digest('hex'),
    };
    assert.ok(first.helper >= 0 && first.index >= 0 && first.index !== first.helper);
  }
  return {
    first,
    data: {
      states,
      received: r.giftAt,
      delivered: r.tarakAt,
      clock: r.at,
      opened: r.openedAt,
      rounds: r.battle.rounds,
      hp: t.day.party.map((x) => x.hp),
      charges: actors.map((k) => final[k].state.slots.reduce((a, b) => a + b, 0)),
      arrows: events('Shortbow').length,
      refBow: events('Ref Shortbow').length,
      opportunities: choices.length,
      accepted: accepted.length,
      firstMove: Number(choices[0]?.detail.accept ?? false),
      carried,
      reached,
      holds: events('grapple-rescue').length,
      back: events('return-for-ally').length,
      detached: events('Disengage').length,
      dash: events('Dash').length,
      retreats: events('withdrawal').length,
      words: events('Healing Word').length,
    },
  };
}

function trial(i, foe) {
  const c = records[i],
    prior = play(c, foe, 'prior');
  const outcomes = { prior: prior.data };
  const first = prior.first;
  if (first || i % 97 === 0) {
    for (const plan of ['line', 'guard', 'step']) {
      const next = play(c, foe, plan);
      assert.deepEqual(next.first, first);
      if (!next.data.accepted) assert.deepEqual(next.data, prior.data);
      if (first) outcomes[plan] = next.data;
    }
  }
  return { i, foe, first, outcomes };
}

const file = resolve(root, 'worker-' + part + '.jsonl');
writeFileSync(file, '', { flag: 'wx' });
for (let i = part; i < records.length; i += n)
  for (const foe of ['wait', 'fuel']) {
    try {
      appendFileSync(file, JSON.stringify(trial(i, foe)) + '\n');
    } catch (e) {
      appendFileSync(file, JSON.stringify({ i, foe, error: e.stack.slice(0, 820) }) + '\n');
      throw e;
    }
  }

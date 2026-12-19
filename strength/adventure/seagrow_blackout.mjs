// Replay the preserved B6 state; the arm is never exposed to player choices.
import { readFileSync, writeFileSync, appendFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';

const root = resolve(process.argv[2]),
  part = Number(process.argv[3]),
  n = Number(process.argv[4]);
const { paths, records } = JSON.parse(readFileSync(resolve(root, 'openings.json')));
const drivers = {};
for (const [k, folder] of Object.entries(paths))
  drivers[k] = await import(pathToFileURL(resolve(root, folder, 'adventure/fungi.mjs')));
const file = resolve(root, 'worker-' + part + '.jsonl');
const stamp = (rows) => createHash('sha256').update(JSON.stringify(rows)).digest('hex');
function replay(index, aftermath, reroll) {
  const c = records[index];
  const { key, seed, geometry, policy, armor } = c;
  const { openFungi, playFungi } = drivers[key];
  const t = openFungi({
    level: 2,
    aftermath,
    reroll,
    seed,
    geometry,
    policy,
    pursuit: 'active',
    response: 'pull',
    observeUntil: 36 * 3600,
  });
  const r = playFungi(t, { armor, departure: 'stable' });
  const b = r.battle,
    follow = t.referee.registry.follow();
  const actors = t.player.ids;
  assert.deepEqual(r.coverage.executionFaults, []);
  assert.ok(!r.coverage.testingOnly);
  const audit = t.session.audit();
  const pos = actors.map((id) => t.session.position(id).at);
  const end = audit.findLast((e) => e.type === 'native-step');
  const final = actors.map((id) => end.after[id].state);
  const chip = audit.findIndex((e) => e.detail?.action === 'last-standing-fell');
  assert.equal(chip === -1, follow.falls.length === 0);
  const history = [];
  for (let i = 0; i <= (chip < 0 ? audit.length - 1 : chip); i++) {
    const e = audit[i],
      x = e.detail;
    if (e.type === 'native-step' || x?.action)
      history.push([
        e.at,
        e.type,
        e.actorId,
        e.boundary,
        e.after &&
          actors.map((id) => {
            const a = e.after[id]?.state;
            return [a?.hp, a?.slots, a?.dead];
          }),
        x?.action,
        x?.actorId,
        x?.decision,
        x?.target,
        x?.from,
        x?.to,
        x?.attacks,
        x?.damage,
        x?.targets,
        x?.paths,
        x?.after,
      ]);
  }
  const events = (name) => audit.filter((e) => e.detail?.action === name);
  const attacks = events('Multiattack').filter((e) => e.detail.downed);
  const pursuits = events('pursue-fallen');
  assert.ok(aftermath === 'fuel' || !pursuits.length);
  for (const e of pursuits) {
    assert.ok(e.detail.observed.every((x) => x.down && !x.acting));
    assert.ok(e.at >= follow.falls[0].when);
    assert.ok(actors.every((id) => e.before[id].state.hp === 0));
  }
  for (const e of attacks) {
    assert.ok(e.detail.reach <= 5 + 1e-7);
    assert.ok(e.detail.attacks.length >= 1 && e.detail.attacks.length <= 2);
    assert.equal(e.actorId, 'fire-snake');
    for (const h of e.detail.attacks) {
      assert.ok(h.hpBefore === 0 && !h.before.dead && h.rolls.length === 2 && h.edge === 1);
      assert.equal(h.hit, h.crit);
      assert.equal(
        h.hit,
        Math.max(...h.rolls) !== 1 && (Math.max(...h.rolls) === 20 || Math.max(...h.rolls) + h.bonus >= h.ac)
      );
      if (h.hit) assert.ok(h.after.failures === h.before.failures + 2 && !h.after.stable);
    }
  }
  const activeWakes = follow.occurrences.filter((x) => x.type === 'wake');
  const appointments = follow.occurrences.filter((x) => x.type === 'start');
  const hits = attacks.flatMap((e) => e.detail.attacks);
  const first = follow.falls[0];
  const start = first?.when ?? Infinity;
  const after = (name) => events(name).filter((e) => e.at >= start).length;
  const paid = events('grapple-rescue');
  const later = (e) => chip >= 0 && e.at >= start;
  const carry = events('withdrawal').filter((e) => e.detail.paths.length === 2);
  const far = carry.filter(
    (e) => later(e) && e.detail.paths[1].from[0] > -20 + 1e-7 && e.detail.paths[1].to[0] <= -20 + 1e-7
  );
  const casualties = final
    .map((s, i) =>
      s.dead
        ? 'D'
        : s.hp > 0
          ? 'A'
          : t.day.party[i].stable || r.recoveries.some((q) => q.id === actors[i])
            ? 'S'
            : 'U'
    )
    .join('');
  const positions = actors.map((id) => t.referee.registry.point(id));
  const home = pos.map((v, i) => v === 'dragons-rest' && !t.day.party[i].dead);
  const safe = b.verifiedFinish && (b.released || (!b.active.length && r.openedAt !== null));
  const states = t.day.party
    .map((a, i) =>
      a.dead
        ? 'D'
        : home[i]
          ? 'A'
          : safe && a.hp === 0 && a.stable
            ? 'H'
            : a.hp > 0 && safe
              ? 'E'
              : a.stable
                ? 'S'
                : 'U'
    )
    .join('');
  const result = {
    mode: aftermath,
    reroll,
    prefix: stamp(history),
    first: first?.when ?? null,
    fall: follow.falls.map((f) => [
      f.when,
      f.round,
      f.who,
      f.active.includes('fire-snake'),
      f.members.map((q) => (q.dead ? 'D' : q.stable ? 'S' : 'U')).join(''),
    ]),
    pauses: follow.pauses,
    orders: events('resume-order').length,
    arrivals: activeWakes.map((x) => [x.i, x.episode, x.origin, x.due]),
    cancelled: follow.occurrences.filter((x) => x.type === 'cancel').length,
    scheduled: appointments.length,
    pursuits: pursuits.length,
    swings: hits.length,
    hits: hits.filter((h) => h.hit).length,
    stableHits: hits.filter((h) => h.hit && h.before.stable).length,
    finishedBySnake: hits.filter((h) => h.dead).length,
    snakeKills: events('Multiattack')
      .flatMap((e) => e.detail.attacks)
      .filter((h) => h.dead).length,
    firstBite: attacks[0]?.at ?? null,
    firstChase: pursuits[0]?.at ?? null,
    deathRecoveries: events('native-death-save').filter((e) => later(e) && e.detail.after.hp > 0).length,
    charges: final.map((x) => x.slots.reduce((a, b) => a + b, 0)),
    recoveries: r.recoveries.map((x) => [actors.indexOf(x.id), x.at, x.hours]),
    postHolds: paid.filter(later).length,
    towed: far.map((e) => [e.at, e.detail.actorId, e.detail.paths[1].id]),
    postWords: after('Healing Word'),
    postReentries: after('return-for-ally'),
    opened: r.openedAt,
    rounds: b.rounds,
    verified: b.verifiedFinish,
    released: b.released,
    active: b.active,
    cutoff: !b.verifiedFinish || t.session.now >= 36 * 3600,
    clock: r.at,
    fieldTime: end.at,
    home: home.filter(Boolean).length,
    states,
    casualties,
    received: r.giftAt,
    delivered: r.tarakAt,
    awake: r.awakeAt,
    deliveryStatus: r.giftStatus,
    arrows: events('Shortbow').length,
    refBow: events('Ref Shortbow').length,
    hp: t.day.party.map((a) => a.hp),
    pending: r.coverage.material.map((x) => x.reason),
    camp: r.overnight.length,
  };
  if (aftermath === 'archive') {
    const o = c.old;
    assert.deepEqual(
      [result.states, result.casualties, pos, positions, result.charges, result.active, result.hp],
      [o.status, o.endState, o.positions, o.points, o.charge, o.active, o.hp]
    );
    assert.deepEqual(
      [
        r.at,
        r.openedAt,
        r.giftAt,
        r.tarakAt,
        r.survivorDelivery,
        r.recoveries.length,
        b.rounds,
        result.arrows,
        result.refBow,
      ],
      [o.clock, o.opened, o.received, o.delivered, o.safe, o.woke, o.rounds, o.arrows, o.refBow]
    );
  }
  if (r.giftAt !== null) {
    assert.equal(r.goals.supplies.points, 32.5);
    assert.equal(r.goals.midnight.points, 0);
    assert.equal(r.giftAt, 64800);
  }
  if (r.tarakAt !== null) assert.ok(r.giftAt !== null && r.tarakAt > r.giftAt);
  assert.ok(!result.orders || reroll);
  assert.ok(!activeWakes.length || !result.pauses.length || first);
  return result;
}
function run(index) {
  const baseline = replay(index, 'archive', false);
  const terms = { index, baseline };
  if (baseline.first !== null) {
    for (const name of ['wait', 'fuel']) {
      const x = replay(index, name, false);
      assert.equal(baseline.prefix, x.prefix);
      terms[name] = x;
      if (x.pauses.length) {
        const z = replay(index, name, true);
        assert.equal(z.prefix, x.prefix);
        assert.deepEqual(z.pauses[0], x.pauses[0]);
        terms[name + 'Fresh'] = z;
      }
    }
  }
  return terms;
}
writeFileSync(file, '', { flag: 'wx' });
const selected = process.argv[5] ? JSON.parse(readFileSync(process.argv[5])) : records.map((_, i) => i);
for (let j = part; j < selected.length; j += n) {
  const i = selected[j];
  try {
    appendFileSync(file, JSON.stringify(run(i)) + '\n');
  } catch (e) {
    appendFileSync(file, JSON.stringify({ index: i, error: e.stack.slice(0, 1250) }) + '\n');
    process.exitCode = 1;
  }
}

// Record outcomes after combat and at the final handoff separately.
import { readFileSync, writeFileSync, appendFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
const root = resolve(process.argv[2]),
  worker = Number(process.argv[3]),
  n = Number(process.argv[4]);
const { paths, cases } = JSON.parse(readFileSync(resolve(root, 'targets.json')));
const drivers = {};
for (const [name, path] of Object.entries(paths))
  drivers[name] = await import(pathToFileURL(resolve(root, path, 'adventure/fungi.mjs')));
function sample(c) {
  const { key, response, seed, geometry, policy, armor, strict, snakeStops, proficient } = c;
  const driver = drivers[key];
  const t = driver.openFungi({
    response,
    level: 2,
    seed,
    geometry,
    policy,
    strict,
    snakeStops,
    proficient,
    pursuit: 'active',
    observeUntil: 36 * 3600,
  });
  const r = driver.playFungi(t, { armor, departure: 'stable' });
  const a = t.session.audit();
  assert.deepEqual(r.coverage.executionFaults, []);
  assert.ok(!r.coverage.testingOnly);
  const b = r.battle,
    players = t.player.ids;
  assert.equal(t.day.party[0].p.cls, key === 'reference' ? 'Ref' : 'Wizard');
  const at = a.findIndex((e) => e.detail?.action === 'Shatter Fire Crystal');
  assert.equal(at >= 0, r.openedAt !== null);
  const prefix = createHash('sha256');
  for (const e of at < 0 ? a : a.slice(0, at + 1)) {
    const d = e.detail;
    if (d?.action || e.type === 'native-step')
      prefix.update(
        JSON.stringify([
          e.at,
          e.type,
          e.actorId,
          e.boundary,
          d?.action,
          d?.decision,
          d?.target,
          d?.damage,
          d?.targets,
          d?.from,
          d?.to,
          d?.after,
          d?.face,
          d?.initiative,
          e.after &&
            players.map((p) => {
              const u = e.after[p]?.state;
              return [u?.hp, u?.dead, u?.stable, u?.slots];
            }),
        ])
      );
  }
  const moves = a.filter((e) => e.detail?.action === 'withdrawal');
  assert.equal(moves.length, b.extraction.length);
  const end = a.findLast((e) => e.type === 'native-step');
  const post = players.map((id) => end.after[id].state);
  const live = t.day.party.map((m) => ({ hp: m.hp, dead: !!m.dead, stable: !!m.stable }));
  const positions = players.map((id) => t.session.position(id).at);
  const points = players.map((id) => t.referee.registry.point(id));
  const safe = r.survivorDelivery;
  const act = (s) => a.filter((e) => e.detail?.action === s);
  const attempts = act('grapple-rescue');
  for (const { detail: d } of moves) {
    assert.ok(d.spent <= d.available + 1e-6 && d.remaining >= 0 && d.paths.length >= 1 && d.paths.length <= 2);
    const [x, z] = d.paths;
    const delta = (h) => h.to.map((j, i) => j - h.from[i]);
    assert.ok(Math.abs(Math.hypot(...delta(x)) / d.rate - d.spent) < 1e-6);
    if (z) {
      assert.ok(d.rate <= 0.5);
      assert.ok(delta(x).every((v, i) => Math.abs(v - delta(z)[i]) < 1e-6));
    }
  }
  for (const e of attempts)
    assert.ok(e.detail.feet <= 5 + 1e-7 && e.detail.load.hands > 0 && e.detail.load.pace > 0);
  if (safe) {
    assert.ok(r.giftAt === 64800 && r.tarakAt > r.giftAt && b.verifiedFinish);
    assert.equal(r.goals.supplies.points, 32.5);
    assert.equal(r.goals.midnight.points, 0);
    assert.ok(positions.every((z, i) => live[i].dead || (z === 'dragons-rest' && live[i].hp > 0)));
    assert.ok(b.active.length === 0 || (b.released && (snakeStops || !b.active.includes('fire-snake'))));
  }
  if (b.released) assert.ok(points.every((p, i) => p[0] <= -20 + 1e-7 || live[i].dead));
  const arrival = act('reach-door');
  const actions = a.map((e) => e.detail).filter((x) => x?.action);
  const roles = actions.filter((x) => x.action === 'withdrawal-choice').map((x) => x.choice.kind);
  const steps = actions.filter((x) => x.action === 'withdrawal' && x.paths.length === 2);
  const status = live.map((m, i) => (m.dead ? 'D' : safe ? 'A' : m.hp === 0 && m.stable ? 'S' : 'U')).join('');
  const endState = post
    .map((u, i) =>
      u.dead
        ? 'D'
        : u.hp > 0
          ? 'A'
          : live[i].stable || r.recoveries.some((x) => x.id === players[i])
            ? 'S'
            : 'U'
    )
    .join('');
  if (b.verifiedFinish) assert.ok(!endState.includes('U'));
  const opened = at >= 0 ? players.map((id) => a[at].after[id].state.hp) : null;
  const affected = act('native-death-save').map((e) => e.detail.actorId);
  const escapedBefore = post.map((u, i) =>
    u.hp > 0 || endState[i] === 'S'
      ? Number(points[i][0] <= -20 + 1e-7 && (snakeStops || !b.active.includes('fire-snake')))
      : 0
  );
  const exposed = players.filter((id) =>
    a
      .slice(Math.max(0, at))
      .some((e) => e.type === 'native-step' && e.after[id]?.state.hp === 0 && !e.after[id]?.state.dead)
  );
  return {
    ...c,
    prefix: prefix.digest('hex'),
    opened: r.openedAt,
    openedHp: opened,
    rounds: b.rounds,
    verified: b.verifiedFinish,
    active: b.active,
    released: b.released,
    status,
    endState,
    hp: live.map((m) => m.hp),
    positions,
    points,
    safe,
    received: r.giftAt,
    delivered: r.tarakAt,
    clock: r.at,
    vent: act('approach').some((e) => e.detail.arrived),
    door: arrival.length,
    firstDoor: arrival[0]?.at ?? null,
    lastDoor: arrival.at(-1)?.at ?? null,
    returned: act('return-for-ally').length,
    first: act('withdrawal-choice')[0]?.at ?? null,
    slotsAtOpen: at < 0 ? [] : players.map((id) => a[at].after[id].state.slots.reduce((a, b) => a + b, 0)),
    charge: post.map((q) => q.slots.reduce((a, b) => a + b, 0)),
    deathAtOpen: at < 0 ? [] : players.map((id) => a[at].after[id].state.dead),
    firstFoes: act('withdrawal-choice')[0]?.detail.seen.foes.length ?? null,
    payments: {
      spent: actions.filter((x) => ['Dash', 'Disengage', 'grapple-rescue'].includes(x.action)).length,
      towSegments: steps.length,
      towFeet: Math.round(steps.reduce((v, x) => v + x.spent * x.rate, 0) * 1000) / 1000,
      firstRescuer: attempts[0]?.detail.actorId ?? null,
      regularShotsBefore:
        c.key === 'reference' ? act('Ref Shortbow').filter((x) => x.at < r.openedAt).length : 0,
      carryPast: steps
        .filter((x) => x.paths[1].from[0] > -20 + 1e-7 && x.paths[1].to[0] <= -20 + 1e-7)
        .map((x) => [x.actorId, x.paths[1].id]),
      touchedBy: actions.filter((x) => x.action === 'Healing Word').map((x) => x.target),
    },
    held: attempts.map((e) => [e.detail.actorId, e.detail.target, e.detail.load.weight100]),
    tows: steps.map((x) => [x.actorId, x.paths[1].id, Math.round(x.spent * 100) / 100]),
    hauled: [...new Set(steps.filter((x) => x.paths[1].to[0] <= -20 + 1e-7).map((x) => x.paths[1].id))],
    moves: moves.length,
    screens: roles.filter((r) => ['screen', 'cover'].includes(r)).length,
    disengage: act('Disengage').length,
    dash: act('Dash').length,
    cunning: actions.filter((x) => x.feature && x.channel === 'bonus').length,
    heals: act('Healing Word').length,
    deathSaves: affected.length,
    exposed: exposed.length,
    woke: r.recoveries.length,
    escapedBefore,
    slots: post.map((q) => q.slots),
    arrows: act('Shortbow').length,
    bladeMoves: act('blade-after-exit').length,
    drawAfter: act('Rapier').length,
    refBow: act('Ref Shortbow').length,
    refBlade: act('Ref Dagger').length,
    missiles: act('Magic Missile').length,
    snake: act('pursuing-snake').length,
    pressure: r.goals.midnight.points,
    pending: !safe ? r.coverage.material.map((x) => x.reason) : [],
  };
}
const path = resolve(root, 'cases-' + worker + '.jsonl');
writeFileSync(path, '', { flag: 'wx' });
for (let j = worker; j < cases.length; j += n) {
  try {
    appendFileSync(path, JSON.stringify(sample(cases[j])) + '\n');
  } catch (e) {
    appendFileSync(
      path,
      JSON.stringify({ ...cases[j], error: String(e).slice(0, 300), stack: e.stack.slice(0, 630) }) + '\n'
    );
    process.exitCode = 1;
  }
}

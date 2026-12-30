import { pathToFileURL } from 'node:url';
import { writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';
const [label, root, raw, file, addresses] = process.argv.slice(2);
const aliases = JSON.parse(addresses);
const load = (name) => import(pathToFileURL(join(root, label === '2B' ? '' : 'adventure', name + '.mjs')));
const normalize = (row) => {
  let line = JSON.stringify(row, (_, q) => (q instanceof Set || q instanceof Map ? [...q] : q));
  for (const [i, ref] of aliases.entries()) line = line.replaceAll(ref, '<program-' + i + '>');
  return line;
};
function verify(q, ledger, result, short, diagnostic = {}) {
  const stamp = createHash('sha256');
  for (const row of ledger) {
    const text = normalize(row);
    stamp.update(String(text.length) + ':' + text);
    assert.ok(!['native-fault', 'own-turn-gap'].includes(row.type) && !row.modelError, 'script fault');
  }
  const outcome = normalize(result);
  return {
    q,
    rankEligible: false,
    count: ledger.length,
    events: stamp.digest('hex'),
    outcome: createHash('sha256').update(outcome).digest('hex'),
    summary: short,
    diagnostic,
  };
}
function attest(party, source) {
  // Bind both program versions independently, then keep every actual
  // actor and choice in the compared payload, including its order.
  const keys = party.actors.map((a) => [a.id, a.selection]);
  assert(aliases.includes(party.edition));
  assert(keys.every(([id, p]) => typeof id === 'string' && typeof p === 'string'));
  const stamp = createHash('sha256')
    .update(JSON.stringify([party.edition, keys]))
    .digest('hex');
  assert.equal(source, stamp);
  assert.equal(source, party.sourceSnapshot);
  return keys;
}
// The current reference cannot march with a casualty. Keep this exact
// frontier and the earned objectives. Never remove it from a denominator.
async function complete(q) {
  const { openCavern } = await load('plague-cavern-host');
  const { runCavernReference } = await load('plague_cavern_policy');
  const s = openCavern({ seed: q.seed });
  let stop = null;
  try {
    const initial = runCavernReference(s, q);
    if (initial.cavern.sprite.state === 'willing') s.session.advanceTo(s.session.now + 6);
  } catch (error) {
    if (error.code === 'PLAGUE_LOCAL_WINDOW') stop = 'movement';
    else if (error.message === 'reference cannot march an incapacitated party member') stop = 'casualty';
    else throw error;
  }
  const report = s.report(),
    c = report.cavern,
    at = s.session.now;
  const ids = s.party.actors.map((m) => m.id);
  const records = s.records;
  const started = records.filter((r) => r.at > 50000 && r.kind === 'short' && r.activity === 'light');
  const cut = started[0]?.at ?? null;
  if (stop !== 'casualty') {
    assert.equal(started.length, 4);
    for (const id of ids)
      assert(
        records.some((r) => r.kind === 'actual-rest-recovered' && r.actorId === id && r.at === cut + 3600),
      );
  }
  const paid = records.filter((r) => r.kind === 'stand-movement-paid' && r.at > 49000);
  const ready = paid.map((r) => {
    const entry = s.party.actors.find((x) => x.id === r.actorId);
    const onFeet = records.find((x) => x.kind === 'stood' && x.actorId === r.actorId && x.at === r.at + 3);
    const step = records.find(
      (x) => x.kind === 'local-movement-paid' && x.actorId === r.actorId && x.at >= r.at,
    );
    assert(entry && onFeet && step && step.at >= onFeet.at);
    assert.equal(step.feet, 20);
    assert.equal(step.movementCost, 20);
    assert(r.lightActivity ? step.at >= r.at + 3600 : step.at >= r.at + 6);
    const rate = entry.actor.p.speed - 5 * entry.actor.exhaust;
    assert.equal(r.cost, Math.floor(rate / 2));
    return [r.actorId, r.at, r.cost, step.at, step.feet, r.lightActivity, rate];
  });
  const status = ids.map((id) => {
    const m = s.party.actors.find((z) => z.id === id);
    const a = m.actor;
    return [id, a.hp, a.dead, a.exhaust, s.publicView(id).prone, a.slots];
  });
  assert(c.guardAt && c.extractedAt && report.partial.supplyLine);
  if (stop === 'casualty') assert(status.some((r) => !r[1]));
  if (stop === 'movement') assert(status.some((r) => r[4]));
  if (!stop) {
    assert(c.seal && c.defeat && c.sprite.state === 'sacrificed');
    // No party action, bonus rest or successful cure is postulated in this check.
    s.session.advanceTo(c.seal.at + 86400);
    s.session.advanceTo(Math.max(s.session.now, c.defeat.due));
  }
  // Continue scheduled saves, including the effects of earlier initiative.
  // This diagnostic grants no extra actions, healing, rest, rescue or mission credit.
  let pending = null;
  if (stop === 'casualty') {
    const free = s.session.nextOwnTurnAt('Wizard');
    const mark = () =>
      ids.map((id) => {
        const a = s.party.actors.find((m) => m.id === id).actor;
        return [id, a.hp, a.stable, a.dead];
      });
    s.session.advanceTo(free);
    pending = { free, whenFree: mark() };
    s.session.advanceTo(at + 60);
    pending.afterMinute = mark();
    pending.saves = records
      .filter((x) => x.kind === 'cavern:death-save' && x.at > at)
      .map((v) => [v.at, v.id, v.hp, v.successes, v.failures, v.dead, v.stable]);
  }
  const last = s.report();
  assert.deepEqual(s.session.assessment().executionFaults, []);
  if (!stop) assert(last.cavern.regionalSource && last.cavern.recurrence.result === 'prevented');
  const marker = records.findIndex((x) => x.at > 50000 && x.kind === 'short' && x.activity === 'light');
  const prefix = records.slice(0, marker >= 0 ? marker : records.length);
  return verify(
    q,
    s.session.audit(),
    [records, report.partial, c, status, last.cavern, last.health, last.executionGaps],
    {
      stop,
      at,
      check: s.session.now,
      ready,
      cut,
      guard: c.guardAt,
      extracted: c.extractedAt,
      confirmed: last.cavern.regionalSource,
      pending,
      dead: status.filter((x) => x[2]).map((x) => x[0]),
      life: status.map((x) => x[1]),
      remaining: status.map((x) => x[5]),
      bond: c.sprite.bond,
      magic: s.session
        .audit()
        .filter((e) => e.type === 'completion' && e.payment?.paid && e.actorId === 'Wizard' && e.at > 50000)
        .map((e) => [e.at, e.payment?.cost?.spell ?? e.declaration?.spell, e.payment?.cost?.slotRank]),
      origin: createHash('sha256').update(normalize(prefix)).digest('hex'),
    },
    s.readStats?.(),
  );
}

async function run(q) {
  if (label === '3B' && q.whole) return complete(q);
  const { seed } = q;
  if (label === '2B') {
    const { openMachines, playMachines } = await load('machines');
    const s = openMachines(q);
    const v = playMachines(s);
    assert.deepEqual(s.session.assessment().executionFaults, []);
    assert.equal(v.coverage.rankEligible, false);
    const seats = attest(s.party, v.coverage.sourceSnapshot);
    assert.equal(v.coverage.attest.sourceSnapshot, v.coverage.sourceSnapshot);
    const linked = {
      ...v.coverage,
      sourceSnapshot: seats,
      attest: { ...v.coverage.attest, sourceSnapshot: seats },
    };
    return verify(q, s.session.audit(), { ...v, coverage: linked }, [
      v.at,
      v.groups,
      v.mode,
      v.fights.length,
      v.assessment.value,
      v.assessment.status,
      v.gap?.reason ?? null,
    ]);
  }
  if (label === '3B') {
    const { openCavern } = await load('plague-cavern-host');
    const { runCavernReference } = await load('plague_cavern_policy');
    const s = openCavern({ seed });
    const v = runCavernReference(s, q);
    if (v.cavern.sprite.state === 'willing') s.session.advanceTo(s.session.now + 6);
    const report = s.report(),
      c = report.cavern;
    assert.deepEqual(s.session.assessment().executionFaults, []);
    return verify(
      q,
      s.session.audit(),
      [{ ...report, sourceSnapshot: attest(s.party, report.sourceSnapshot) }, s.records],
      [
        s.session.now,
        c.guardAt,
        c.extractedAt,
        c.regionalSource,
        c.seal?.at ?? null,
        c.phase,
        report.partial,
      ],
      s.readStats?.(),
    );
  }
  if (label === '3C') return fleet(q);
  if (label === '4E@17') {
    const { openAvernus } = await load('avernus');
    const { driveAvernus } = await load('avernus_policy');
    const scene = openAvernus({ seed, hearing: q.hearing });
    const steps = driveAvernus(scene.seat('Bard'), scene.advance, { pitMaster: q.pitMaster });
    const finish = scene.now();
    scene.close();
    const r = scene.report();
    assert.equal(r.rankEligible, false);
    return verify(q, scene.audit(), r, [
      finish,
      steps,
      r.objectives.status,
      r.objectives.value,
      r.objectives.parts.map((a) => a.value),
      r.resourceGaps.length,
    ]);
  }
  if (label === '4E@19') {
    const { runReseal } = await load('reseal_policy');
    const s = runReseal(q);
    const ready = s.report();
    s.finish();
    const r = s.report();
    assert.equal(r.rankEligible, false);
    return verify(
      q,
      s.audit(),
      [ready, r],
      [
        ready.now,
        r.objectives.status,
        r.objectives.value,
        r.prison.sealedAt,
        r.Kas.yielded,
        r.rests.filter((x) => x.type === 'interrupted').length,
        r.resourceGaps.length,
      ],
      s.watchReport?.(),
    );
  }
  throw Error(label);
}
async function fleet(q) {
  const { openAlliesFleet } = await load('allies_fleet');
  const { TARGETS } = await load('allies_fleet_policy');
  const { seed } = q;
  const s = openAlliesFleet({ seed, knownIntel: TARGETS }),
    a = s.authority;
  const c = s.control('wizard'),
    chief = s.control('cleric');
  const { deadline } = a.conditions();
  function step(name, span, choose = () => true, actor = c) {
    const d = actor.candidates().find((h) => h.adapterId === name && choose(h));
    assert(d, name);
    const r = actor.execute(d);
    assert.equal(r.status, span ? 'begin' : 'completion');
    if (span) c.advance(a.session.now + span);
    const receipt = a.session
      .audit()
      .findLast((e) => e.adapterId === name && (r.actionId == null || e.actionId === r.actionId));
    assert.equal(receipt.type, 'completion');
    return receipt;
  }
  const to = (z) => (h) => h.to === z;
  step('road', 1800);
  step('trade-gate', 6);
  step('meet-yev', 60, () => true, chief);
  step('hire-keelboat', 60);
  step('board-keelboat', 6);
  step('hire-cove-passage', 60);
  step('sail-keelboat', 108000);
  step('disembark', 6);
  c.openTurn();
  const parley = step('parley-lookout', 6).information[0];
  if (parley.total >= 15) {
    step('cove-walk', 60, to('B4 private audience'));
    step('meet-sharlei', 60);
    step('explain-mission', 60);
    step('cove-walk', 60, to('B9 secured exit'));
    for (const obj of ['map', 'cart']) step('take-cove-property', 60, (h) => h.item.includes(obj));
    step('cove-walk', 60, to('B4 private audience'));
    step('settle-cove-bargain', 60);
    for (const i of [0, 1]) step('issue-sealed-order', 60, (h) => h.ship === i);
    step('cove-walk', 60, to('B5 berth'));
    for (const i of [0, 1]) step('deliver-sealed-order', 60, (h) => h.ship === i);
    step('cove-walk', 60, to('B4 private audience'));
    step('cove-walk', 60, to('B1 west beach'));
    step('board-keelboat', 6);
    step('sail-keelboat', 108000);
    step('disembark', 6);
    step('trade-gate', 6);
    step('road', 1800);
    step('request-ritual', 0);
    c.advance(a.session.now + 600);
  }
  c.advance(deadline);
  const x = a.outcome();
  assert.deepEqual(x.executionFaults, []);
  assert.equal(x.value, parley.total >= 15 ? 1 : null);
  return verify(
    q,
    a.session.audit(),
    [x, a.fleet(), a.ritual()],
    [a.session.now, parley.total, x.status, x.value],
  );
}
const results = [];
for (const q of JSON.parse(raw)) {
  const started = performance.now();
  const v = await run(q);
  results.push({ ...v, milliseconds: performance.now() - started });
}
writeFileSync(file, JSON.stringify(results), { flag: 'wx' });

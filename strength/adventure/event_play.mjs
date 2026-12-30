import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
import { writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
const [root, day, dest, seeds, actions] = process.argv.slice(2);
const load = (name) => import(pathToFileURL(resolve(root, day === '4C' ? '' : 'adventure', name + '.mjs')));
const { records } = await load('event_jobs');

async function transit(seed, action) {
  const { openAlliesFleet } = await load('allies_fleet');
  const h = openAlliesFleet({ seed, route: 'notes' }),
    a = h.authority,
    s = a.session;
  const ids = ['wizard', 'cleric', 'warlock', 'rogue'];
  const hp = (id) => a.party.actors.find((x) => x.id === id).actor.hp;
  const rows = [];
  if (action === 'reverse') ids.reverse();
  for (const id of ids) {
    const c = h.control(id);
    const take = (kind) => {
      const token = c.candidates().find((k) => k.adapterId === kind);
      assert.ok(token, 'unavailable ' + kind);
      assert.equal(c.execute(token).status, 'completion');
    };
    take('walk');
    if (action === 'study' && id === 'wizard') {
      take('study');
      c.advance(s.now + 6);
    }
    const before = hp(id);
    take('follow-notes');
    const end = s.audit().findLast((e) => e.type === 'completion' && e.adapterId === 'follow-notes');
    assert.equal(s.position(id).at, 'Mouth of Despair');
    const { roll, damageDice } = end.information[0];
    rows.push({ id, at: s.now, before, after: hp(id), roll, damageDice });
    c.advance(s.now + 6);
  }
  h.control('wizard').advance(a.conditions().deadline);
  const result = a.outcome();
  assert.deepEqual(result.executionFaults, []);
  return { rows, parts: result.parts.map((p) => p.value) };
}

async function deal(seed, id) {
  const { openT5 } = await load('evacuation_t5');
  const x = openT5({ seed }),
    a = x.authority,
    s = a.session;
  const act = (speaker, kind) => {
    a.window();
    const c = x.control(speaker),
      token = c.candidates().find((k) => k.kind === kind);
    assert.ok(token);
    const job = c.execute(token);
    a.advance(job.due);
    const end = s.audit().findLast((e) => e.actionId === job.actionId);
    assert.equal(end.type, 'completion');
    return end;
  };
  act('wizard', 'hail');
  a.advance(s.now + 1);
  assert.equal(a.inspect().price, 500);
  const e = act(id, 'bargain');
  const { minimum, modifier, faces, exhaustion, total, success } = e.information[0];
  const state = a.inspect();
  assert.ok(!state.agreement && !state.open && !state.eaten.length && !state.debt);
  assert.deepEqual(s.assessment().executionFaults, []);
  return { at: s.now, minimum, modifier, faces, exhaustion, total, success, price: state.price };
}

async function crossing(seed, action) {
  const { openAvernus } = await load('avernus');
  const { driveAvernus } = await load('avernus_policy');
  const h = openAvernus({ seed });
  driveAvernus(h.seat('Bard'), h.advance, { rescue: action !== 'pass', trade: action === 'offer' });
  const elapsed = h.now();
  h.close();
  const out = h.report().objectives;
  assert.deepEqual(out.executionFaults, []);
  const checks = h
    .audit()
    .filter((e) => e.type === 'completion')
    .flatMap((e) =>
      e.information
        .filter((x) => x.faces)
        .map(({ skill, faces, dc, total, success }) => ({ at: e.at, skill, faces, dc, total, success })),
    );
  return { checks, elapsed, parts: out.parts.map((p) => p.value), ring: h.position('trade-ring').holder };
}

async function door(seed, action) {
  const { openBreach } = await load('breach');
  const { chooseBreach } = await load('breach_policy');
  const { PCs, doctor, mother, hammock, spare, dusk, danger, home, bays, moves, ranges } =
    await load('breach_geometry');
  const revisit = ['retry', 'wait'].includes(action),
    alternative = revisit || action === 'ordinary';
  const h = openBreach({ seed, extendedWindow: revisit, alternateWell: alternative });
  const s = h.authority.session;
  const turn = (id) => {
    const seat = h.seat(id),
      choice = chooseBreach(seat.view());
    return choice ? seat.act(choice) : null;
  };
  const act = (id, adapterId, args = {}) => h.seat(id).act({ adapterId, ...args });
  const road = () => Math.max(...PCs.map((id) => turn(id).due));
  PCs.forEach(turn);
  h.advance(6);
  h.advance(road());
  turn('Bard');
  turn(mother);
  h.advance(s.now + 6);
  h.advance(road());
  turn('Bard');
  let opened = null;
  for (let at = dusk; at <= dusk + 36; at += 6) {
    h.advance(at);
    if (h.seat(doctor).view().visible.portal) {
      opened = at;
      break;
    }
    if (action !== 'late' || at > dusk) turn('Fighter');
    turn(doctor);
  }
  assert.ok(opened);
  const pass = () => {
    for (const id of PCs) {
      turn(id);
      turn(id);
    }
  };
  pass();
  const fold = () => act(doctor, 'fold', { itemId: hammock });
  const cross = (id, itemId) => act(id, 'cross', { itemId });
  const step = (id, to) => act(id, 'step', { to });
  const attempts = [];
  if (!alternative) {
    h.advance(opened + 6);
    pass();
    h.advance(opened + 12);
    turn(doctor);
  } else {
    fold();
    h.advance(opened + 6);
    act('Rogue', 'unfold', { itemId: spare, to: home });
    for (const id of ['Rogue', 'Wizard', 'Bard', 'Fighter']) {
      if (id === 'Bard' || id === 'Fighter') step(id, [0, 0]);
      assert.equal(cross(id, spare).status, 'completion');
      step(id, { Rogue: [2, 1], Wizard: [0, 1], Bard: [1, 2], Fighter: [2, 0] }[id]);
    }
    // A player cannot read the hidden d8. Try at named clock times only.
    const slots = revisit ? [...(action === 'retry' ? [30] : []), 14400, 28800] : [30];
    for (const seconds of slots) {
      h.advance(opened + seconds);
      const result = act(doctor, 'unfold', { itemId: hammock, to: danger });
      attempts.push([seconds, result.status]);
      if (result.status !== 'completion') continue;
      const w = 'Wizard',
        start = s.now;
      cross(w, hammock);
      step(w, bays[w]);
      h.advance(start + 6);
      cross(w, hammock);
      step(w, bays[w]);
      h.advance(start + 12);
      fold();
      break;
    }
  }
  h.advance(h.deadline);
  const r = h.report();
  assert.deepEqual(r.objectives.executionFaults, []);
  const events = s.audit().filter((e) => e.type === 'completion');
  const by = (k) => events.filter((e) => e.adapterId === k);
  const launches = events.flatMap((e) =>
    e.information.filter((x) => x.hours).map((x) => [e.at - dusk, x.item, x.hours]),
  );
  const hits = by('swipe').map((e) => {
    const { target, face, hit, damage } = e.information[0];
    return [e.at - dusk, target, face, hit, damage];
  });
  const health = ['Fighter', doctor].map((id) => {
    const a = h.authority.actors.get(id).actor;
    return [a.p.hp, a.hp, a.p.ac];
  });
  return {
    opened: opened - dusk,
    hits,
    health,
    attempts,
    launches,
    parts: r.objectives.parts.map((p) => p.value),
    guards: by('screen').length,
    folds: by('fold').map((e) => e.at - dusk),
    transits: by('cross').map((e) => [e.at - dusk, e.actorId, e.changes[0].at]),
    ranges: [...new Set(ranges.map((x) => JSON.stringify(x)))].map((x) => JSON.parse(x)),
    moves: [...moves],
  };
}

const result = [];
for (const seed of JSON.parse(seeds))
  for (const action of JSON.parse(actions)) {
    const run = { '3D': door, '3C': transit, '4C': deal, '4E.17': crossing }[day];
    const value = await run(seed, action);
    result.push({ seed, action, value, rolls: records() });
  }
writeFileSync(dest, JSON.stringify(result), { flag: 'wx' });

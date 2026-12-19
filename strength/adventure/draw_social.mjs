import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
import { writeFileSync } from 'node:fs';

const [city, embassy, work] = process.argv.slice(2);
const load = (p, n) => import(pathToFileURL(resolve(p, n + '.mjs')));
const { openMemoryHearing, times } = await load(city, 'memory_hearing');
const { walk, has, investigatePhoenix, ceremony } = await load(city, 'memory_hearing_policy');
const { openParley, times: hours } = await load(embassy, 'adventure/parley');

function fog(seed, search) {
  const s = openMemoryHearing({ seed });
  investigatePhoenix(s);
  walk(s, 'worksite');
  if (search) s.execute('search-treeline');
  const ready = s.session.now;
  assert.ok(ready < times.retreat);
  s.session.advanceTo(times.retreat);
  assert.ok(has(s, 'follow-tiger'));
  s.execute('follow-tiger');
  walk(s, 'shrine');
  s.execute('read-shrine');
  s.execute('lift-lantern');
  walk(s, 'trailhead', 'worksite', 'seat');
  const o = ceremony(s);
  const events = s.session.audit();
  const get = (a, k = 'completion') => events.find((e) => e.type === k && e.adapterId === a);
  const weather = get('fog-disperses', 'world');
  const witnesses = weather.information.filter((v) => Number.isInteger(v.face));
  const peace = get('seek-peace');
  assert.deepEqual(s.session.assessment().executionFaults, []);
  assert.equal(witnesses.length, 2);
  assert.equal(!!get('search-treeline'), search);
  assert.equal(peace.information[0].faces.length, 2);
  const inquiry = search ? get('search-treeline').information[0] : null;
  const { faces, modifier, total, success } = peace.information[0];
  return {
    ready,
    search: inquiry && [inquiry.faces, inquiry.success],
    at: weather.at,
    checks: witnesses.map((v) => [v.target, v.face, v.modifier, v.failed]),
    appeal: [peace.at, faces, modifier, total, success],
    state: s.state().response,
    parts: o.parts.map((x) => x.value),
  };
}

function visit(seed, alarm, who) {
  const h = openParley({ night: alarm ? 'alarm' : 'quiet', seed });
  h.advance(hours.dawn);
  const act = (d) => {
    const seat = h.seat(who);
    h.advance(seat.start(seat.quote(d)).due);
  };
  act({ adapterId: 'walk', to: 'market' });
  act({ adapterId: 'urge', target: 'trade-authority', request: 'trade', approach: 'persuade' });
  h.advance(hours.end);
  const end = h.report();
  const z = end.notes.find((e) => e.kind === 'reply');
  assert.equal(z.actor, who);
  assert.equal(z.check.dc, 16);
  assert.equal(end.rests.length, 0);
  assert.deepEqual(end.objectives.executionFaults, []);
  const members = end.notes.filter((e) => e.kind === 'initiative').map((e) => [e.id, e.face]);
  assert.equal(members.length, alarm ? 4 : 0);
  return {
    members,
    at: z.at,
    roll: [z.check.faces, z.check.modifier, z.check.floor, z.check.total, z.accepted],
    parts: end.objectives.parts.map((x) => x.value),
  };
}

for (const { dest, seed } of JSON.parse(work)) {
  const result = { seed, fog: [], Bard: [], Wizard: [] };
  for (const condition of [false, true]) {
    result.fog.push(fog(seed, condition));
    for (const seat of ['Wizard', 'Bard']) result[seat].push(visit(seed, condition, seat));
  }
  writeFileSync(dest, JSON.stringify(result), { flag: 'wx' });
}

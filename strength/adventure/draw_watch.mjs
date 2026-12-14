import { writeFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
const load = (n) => import(pathToFileURL(resolve(process.argv[2], n + '.mjs')));
const { openMuseum } = await load('museum'),
  { take } = await load('museum_script');
function trial(seed, extra) {
  const h = openMuseum({ seed });
  const p = h.player,
    [a, b] = p.ids;
  const act = (who, action, ok) => assert.ok(take(p, who, action, ok), action);
  const { reserve, close } = p.view(a).observation.briefing;
  let checks = 0;
  while (
    !p
      .view(a)
      .observation.facts.some(
        (f) => f.subject === 'service-bay' && f.predicate === 'routeKnown' && f.value === true,
      )
  ) {
    act(a, 'investigate');
    checks++;
    assert.ok(p.now() + 360 < reserve);
  }
  if (extra) act(b, 'investigate');
  for (const id of p.ids.slice(1)) act(a, 'report', (d) => d.to === id);
  for (const id of p.ids) act(id, 'walk', (d) => d.to === 'bay');
  const arrival = p.now();
  p.wait(reserve);
  for (const id of p.ids) {
    const d = p.view(id).attempts.find((v) => v.adapterId === 'short-rest');
    if (d) p.start(id, d);
  }
  p.wait(close);
  act(a, 'walk', (d) => d.to === 'gallery');
  act(a, 'snatch');
  act(a, 'wing-door');
  const r = h.result();
  const bell = r.events.find(
    (e) => e.adapterId === 'watch-disturbance' && e.information?.[0]?.origin === 'ward',
  );
  assert.deepEqual(r.assessment.executionFaults, []);
  assert.ok(arrival < reserve && r.alarm && r.locked);
  const data = bell.information[0];
  return {
    checks,
    arrival,
    at: bell.at,
    zone: data.zone,
    roll: data.roll,
    nearby: data.nearby,
    dispatched: data.dispatched,
    positions: r.participants.map((t) => t.position.at),
  };
}
const rows = JSON.parse(process.argv[3]).map((seed) => [seed, trial(seed, false), trial(seed, true)]);
writeFileSync(process.argv[4], JSON.stringify(rows), { flag: 'wx' });

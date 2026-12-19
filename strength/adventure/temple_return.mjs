// Controlled comparison only. No rescue trigger, transport or free health in the primary run.
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
import assert from 'node:assert/strict';
const base = resolve(process.argv[2]),
  part = Number(process.argv[3]),
  workers = Number(process.argv[4]);
const { parents, cases } = JSON.parse(readFileSync(resolve(base, 'targets.json')));
const drivers = {};
for (const [name, folder] of Object.entries(parents))
  drivers[name] = await import(pathToFileURL(resolve(base, folder, 'adventure/fungi.mjs')));
const hour = 3600,
  dawn = 18 * hour,
  end = 36 * hour;
function replay(c, index, mode) {
  const { openFungi, playFungi } = drivers[c.key];
  const t = openFungi({
    level: 2,
    seed: c.seed,
    geometry: c.geometry,
    policy: c.policy,
    pursuit: 'active',
    observeUntil: end,
  });
  const p = t.player;
  const before = playFungi(t, { armor: c.armor, departure: 'stable' });
  assert.equal(before.openedAt, c.opened);
  assert.equal(before.tarakAt, c.delivery);
  assert.deepEqual(before.dead, c.dead);
  assert.equal(t.referee.eligible(), c.terminal);
  if (!c.terminal) {
    assert.throws(() => t.referee.rescue(), /ineligible/);
    return { index, mode, rejected: true };
  }
  assert.equal(before.giftAt, null);
  const previous = t.day.party.map((a) => a.slots.slice());
  const position = (id) => t.session.position(id).at;
  const start = t.referee.rescue();
  assert.throws(() => t.referee.rescue(), /ineligible/);
  assert.ok(p.ids.every((id) => position(id) === 'dragons-rest'));
  assert.deepEqual(
    t.day.party.map((a) => a.slots),
    previous
  );
  assert.ok(t.day.party.every((a) => a.hp === 1 && !a.dead));
  assert.equal(t.result().giftAt, null);
  const walk = (to) => {
    const orders = p.ids.map((id) => p.view(id).attempts.find((a) => a.adapterId === 'walk' && a.to === to));
    assert.ok(orders.every(Boolean), 'no walk to ' + to);
    const elapsed = Math.max(...p.ids.map((id, i) => p.start(id, orders[i])));
    p.wait(p.now() + elapsed);
    assert.ok(
      p.ids.every((id) => position(id) === to),
      'failed travel to ' + to
    );
  };
  // No knowledge of next morning in the immediate route. Two boundary replays
  // use a prescribed time of departure after standing up; no optimizer sees it.
  let returned = null,
    departed = null;
  if (mode !== 'stay') {
    for (const id of p.ids) {
      const stand = p.view(id).attempts.find((x) => x.adapterId === 'stand');
      if (stand) {
        const duration = p.start(id, stand);
        p.wait(p.now() + duration);
      }
    }
    if (mode === 'one-before' || mode === 'exact') p.wait(dawn - 8400 - 18 - 9 - Number(mode === 'one-before'));
    departed = p.now();
    walk('camp');
    if (p.view(p.ids[0]).observation.visible.tide === 'high')
      p.wait((Math.floor(p.now() / (6 * hour)) + 1) * 6 * hour);
    walk('threshold');
    walk('b5');
    returned = p.now();
  }
  p.wait(Math.max(dawn, p.now()));
  const gift = t.result();
  if (gift.giftAt !== null) {
    walk('threshold');
    if (p.view(p.ids[0]).observation.visible.tide === 'high')
      p.wait((Math.floor(p.now() / (6 * hour)) + 1) * 6 * hour);
    walk('camp');
    walk('dragons-rest');
    const carrier = p.ids.find((id) => p.view(id).attempts.some((v) => v.adapterId === 'deliver-morel'));
    assert.ok(carrier);
    const duration = p.start(
      carrier,
      p.view(carrier).attempts.find((v) => v.adapterId === 'deliver-morel')
    );
    p.wait(p.now() + duration);
  }
  const r = t.result();
  assert.deepEqual(r.coverage.executionFaults, []);
  assert.deepEqual(
    t.day.party.map((a) => a.slots),
    previous
  );
  assert.equal(r.battle.active.length, c.remaining);
  assert.equal(r.recoveries.length, 4);
  assert.equal(r.giftAt !== null, returned !== null && returned < dawn);
  assert.equal(r.tarakAt !== null, r.giftAt !== null);
  if (mode === 'exact') assert.equal(returned, dawn);
  if (mode === 'one-before') assert.equal(returned, dawn - 1);
  if (mode === 'stay') assert.equal(t.session.position('supplies').holder, 'Sinensa');
  if (r.giftAt !== null) assert.equal(t.session.position('supplies').holder, 'Tarak');
  p.wait(end);
  const closing = t.result().goals;
  assert.equal(closing.midnight.points, 0);
  return {
    index,
    mode,
    ...start,
    departed,
    returned,
    received: r.giftAt,
    tarakAt: r.tarakAt,
    observed: closing.supplies.points,
    receipt: r.giftStatus,
    unchangedSlots: true,
  };
}
const rows = [];
for (const [j, c] of cases.entries())
  if (j % workers === part) {
    for (const mode of c.terminal ? ['stay', 'return', 'one-before', 'exact'] : ['ineligible'])
      rows.push(replay(c, j, mode));
  }
writeFileSync(resolve(base, 'party-' + part + '.json'), JSON.stringify(rows), { flag: 'wx' });

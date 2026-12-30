// Branches share only what the party really had at the fourth release.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { gunzipSync } from 'node:zlib';
import { walking, finish, force, supplies } from './lily_walkout.mjs';

export const trials = ['steady', 'boost', 'escort', 'clue'];
export const minutes = [1, 3, 5, 10, 60];
const sample = () => ({
  cured: 0,
  identified: 0,
  waited: 0,
  casualty: 0,
  offered: 0,
  arrived: 0,
  canReach: 0,
  weak: 0,
  noSpell: 0,
  secure: 0,
  open: 0,
  met: 0,
  failed: 0,
  tries: 0,
  casts: 0,
  helped: 0,
  wind: 0,
  mind: 0,
  given: 0,
  used: 0,
  local: 0,
  seconds: 0,
  doorTime: 0,
  midnight: 0,
  ...Object.fromEntries(minutes.flatMap((t) => ['door', 'freed', 'found'].map((k) => [k + t, 0]))),
});
const group = () => Object.fromEntries(trials.map((s) => [s, sample()]));
const publicWay = { clear: true, light: true, contact: true, willing: true };
const kit = supplies({ coins: 4000, held: false, retrieved: true, spare: 2, fire: true });
assert.ok(kit.ready && kit.paid === 51);
const choices = (receipt, walk) => {
  const [seed, tries, identified, at, start, wait, death, people] = receipt;
  assert.ok(start >= at && [1, 2, 3].includes(tries) && people.filter((x) => !x).length === death);
  // Everyone in this continuation spoke to Glitter, met the other two
  // subjects and has already seen the shrine en route to the tower. Without
  // Ilmar's direction, stop to inspect the exterior first. Nobody knows
  // whether the fourth victim is inside from a successful check at T17.
  const go = start + (identified ? 0 : 60);
  const arrival = go + walk.reach;
  const regular = force(people, arrival, seed);
  const bonus = force(people, arrival, seed, { spend: true });
  const escort =
    regular.best >= 0 || (regular.opened && regular.seconds <= 60)
      ? regular
      : force(people, arrival, seed, { guest: true });
  const evaluate = (q) => [q, finish(walk, go, q, publicWay)];
  const neutral = evaluate(regular);
  return {
    steady: neutral,
    boost: evaluate(bonus),
    escort: evaluate(escort),
    clue: identified ? neutral : null,
  };
};
export function addRow(g, step, reading) {
  const [, , known, , start, wait, death] = step;
  g.cured++;
  g.identified += known;
  g.waited += Number(wait > 0);
  g.casualty += Number(death > 0);
  if (!reading) return;
  const [paid, res] = reading;
  g.offered++;
  g.arrived += Number(res.atDoor !== null);
  g.canReach += Number(paid.possible);
  g.weak += Number(paid.best < 0);
  g.noSpell += Number(paid.best < 0 && !paid.canGuide);
  g.open += Number(res.open !== null);
  g.met += Number(res.met !== null);
  g.failed += Number(!paid.possible && !paid.opened);
  for (const k of ['tries', 'casts', 'helped', 'wind', 'mind', 'given', 'used']) g[k] += paid[k];
  g.local += Number(paid.local);
  if (res.open !== null) g.doorTime += res.open - res.atDoor;
  if (res.safe !== null) {
    g.seconds += res.safe - start;
    g.secure++;
    g.midnight += Number(res.safe >= 40 * 3600);
  }
  for (const t of minutes) {
    const last = start + 60 * t;
    g['door' + t] += Number(res.open !== null && res.open <= last);
    g['found' + t] += Number(res.met !== null && res.met <= last);
    g['freed' + t] += Number(res.safe !== null && res.safe <= last);
  }
}
export function evaluate(block, walk) {
  const { i, id, mode, batch, summary, cases } = block;
  assert.ok([1, 2].includes(batch) && cases.length === summary.team3.fourth);
  const rows = { team: group(), team3: group() };
  const recorded = new Set();
  for (const snap of cases) {
    const [seed, tries] = snap;
    const seq = seed - 53000000 - batch * 100000;
    assert.ok(
      Number.isSafeInteger(seq) && seq >= 0 && seq % 1000 < 286 && seq < 16000 && !recorded.has(seq),
    );
    recorded.add(seq);
    const event = choices(snap, walk);
    for (const policy of trials) {
      addRow(rows.team3[policy], snap, event[policy]);
      if (tries === 1) addRow(rows.team[policy], snap, event[policy]);
    }
  }
  for (const key of ['team', 'team3']) assert.equal(summary[key].fourth, rows[key].steady.cured);
  return { i, id, mode, batch, summary, rows };
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [root, mode, ids, path] = process.argv.slice(2);
  const route = walking(mode, 30);
  const results = [];
  for (const i of JSON.parse(ids)) {
    const [first, last] = JSON.parse(gunzipSync(readFileSync(root + '/' + mode + '/' + i + '.snap.gz')));
    assert.ok(
      first.i === i &&
        last.i === i &&
        first.batch === 1 &&
        last.batch === 2 &&
        first.mode === mode &&
        last.mode === mode,
    );
    results.push(evaluate(first, route), evaluate(last, route));
  }
  writeFileSync(path, JSON.stringify({ route, mode, results }), { flag: 'wx' });
}

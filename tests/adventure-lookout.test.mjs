import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { grid } from '../strength/adventure/grid_geometry.mjs';
import { track } from '../strength/adventure/dens_board.mjs';
const base = new URL('../docs/work-notes/adventure-policy-evidence/lookout-20261216/', import.meta.url);
function rows(name) {
  const f = new URL(name + '.csv', base);
  const raw = readFileSync(f);
  const meta = JSON.parse(readFileSync(new URL('summary.json', base)));
  assert.equal(createHash('sha256').update(raw).digest('hex'), meta.files[name + '.csv']);
  const [header, ...lines] = raw
    .toString()
    .replace(/^\uFEFF/, '')
    .trimEnd()
    .split(/\r?\n/);
  const ids = header.split(',');
  return lines.map((s) => {
    // These particular machine records use unquoted numeric and enum fields.
    const fields = s.split(',');
    assert.equal(fields.length, ids.length);
    return Object.fromEntries(ids.map((k, i) => [k, fields[i]]));
  });
}
test('Two consecutive guard turns are not an arbitrary free reaction', () => {
  for (const row of rows('initiative')) {
    let next = 0,
      immediate = 0;
    const h = Number(row.owlInitiative);
    for (let x = 11; x <= 30; x++)
      for (let m = 3; m <= 22; m++) {
        // Witness acts first when both are on one side of the traveller
        // and the witness won initiative, or when only the mage acts next round.
        next += Number((x < h && m >= h) || (x < h === m < h && x > m));
        immediate += Number(x > m && m >= h);
      }
    assert.equal(next, Number(row.ongoing));
    assert.equal(immediate, Number(row.fresh));
  }
});
test('An owl cannot turn the delay before leaving cover into free movement', () => {
  const frames = rows('windows').filter((w) => w.which === '1' && w.selected === '1');
  for (const w of frames) {
    const pace = ['pace', 'pace-search', w.side === 'west' ? 'approach' : 'departure'].includes(w.arm);
    const rule = grid(w.grid),
      end = Number(w.endCell);
    const from = w.side === 'west' ? 68 : 50;
    if (pace) {
      const points = track
        .slice(Math.min(from, end), Math.max(from, end) + 1)
        .map(([x, y, z], j) => [x, y, Math.min(from, end) + j < 51 ? 5 : z]);
      if (end < from) points.reverse();
      assert.ok(rule.walk(points).feet <= 120);
    }
    if (w.mageAction === 'aura') assert.ok(w.mageDistance !== '' && Number(w.mageDistance) <= 30);
    if (w.mageAction === 'cast') assert.notEqual(w.reason, 'visible-aura');
    if (w.side === 'inner') assert.notEqual(w.reason, 'repeat');
  }
});
test('A warning can reach the shore without establishing a target for a spell', () => {
  const signals = rows('signals');
  assert.ok(signals.length > 0);
  for (const r of signals) {
    const rule = grid(r.grid);
    assert.ok(Number(r.around) >= Number(r.direct));
    if (r.canCall === '1') {
      assert.equal(Number(r.priorDistance), rule.walk(track.slice(Number(r.start))).feet);
      assert.equal(Number(r.laterDistance), rule.walk(track.slice(Number(r.end))).feet);
      assert.equal(r.priorReach, Number(r.loud) >= Number(r.priorDistance) ? '1' : '0');
      assert.equal(r.laterReach, Number(r.loud) >= Number(r.laterDistance) ? '1' : '0');
    } else assert.equal(r.ownTurn, '');
    if (r.downHere === '1') {
      const feet = rule.distance(track.at(-1), track[Number(r.downCell)]);
      assert.equal(Number(r.rangeFromShore), feet);
      assert.equal(Number(r.within60), Number(feet <= 60));
      assert.equal(Number(r.within120), Number(feet <= 120));
    }
  }
});

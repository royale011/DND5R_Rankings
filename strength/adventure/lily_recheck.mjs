import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { initial } from './lily_recovery.mjs';
import { choose, encounter } from './lily_panel.mjs';
import { face } from './outpost_gate.mjs';

// Keep the roster, prior fight, supported rest history and witness list fixed.
// Only draws at the first possible treatment/portrait action or later are new.
export function forks(team, hand) {
  const restored = team.map((c, i) =>
    hand[i].status === 'dead' ? hand[i] : { ...initial(c), prior: hand[i].prior },
  );
  return [
    hand,
    restored,
    hand.map((p, i) => (p.status === 'dead' ? p : { ...p, hp: team[i].hp })),
    restored.map((p, i) => ({ ...p, hp: hand[i].hp })),
  ];
}

export function witness(cards, start, trace) {
  // Translate the weaker HP history to a fully healthy start, honoring every
  // actual die, cap, recipient and check. No new opportunities or spells added.
  assert.ok(start.every((s, i) => s.proof === cards[i].proof && s.hp > 0 && s.hp <= cards[i].hp));
  const hp = cards.map((c, i) => (start[i].status === 'dead' ? 0 : c.hp)),
    known = [];
  for (const [sec, event, id, target, , amount] of trace) {
    const i = +id;
    if (event === 'destroy' || event === 'backlash') {
      assert.ok(hp[i] > 24 && !known.includes(target));
      if (event === 'backlash') hp[i] -= amount;
      else known.push(target);
    } else if (
      [
        'hit-die',
        'wind',
        'spark',
        'light',
        'lay',
        'focus',
        'berry-eaten',
        'aura',
        'Cure Wounds',
        'Healing Word',
        'Mass Healing Word',
        'prayer',
      ].includes(event)
    ) {
      hp[i] = Math.min(cards[i].hp, hp[i] + target);
    } else
      assert.ok(
        [
          'cast',
          'assist',
          'short-rest',
          'inspire',
          'tactical-mind',
          'pool',
          'guidance',
          'drop-guidance',
          'drop-aura',
        ].includes(event),
        event,
      );
  }
  return { known, hp };
}

function pulls(v) {
  return v.trace
    .filter((t) => t[1] === 'destroy' || t[1] === 'backlash')
    .map((t) => t[2] + (t[1] === 'destroy' ? '+' : '-'));
}

export function repeat(d, team, rep) {
  const { hand, site, seed, mode } = d;
  const plans = forks(team, hand);
  const original = plans.map((history) => encounter(team, history, site, seed, 'untilNight', true));
  const track = original.map(pulls);
  const shift = track[0].findIndex((e, j) => e !== track[1][j]);
  const count = original.map((v) => v.final.rescued);
  if (mode === 'lost') {
    assert.ok(count[0] === 4 && count[1] < 4);
    const check = witness(team, hand, original[0].trace);
    assert.equal(check.known.length, 4);
    assert.ok(check.hp.every((h, i) => h >= original[0].snapshot[i].hp));
    // HP, stock, and the combination can all change which actions are taken.
    // Report all four results. Do not assume a single cause across starts.
  }
  const rows = [];
  for (const batch of [1, 2]) {
    let kept = 0,
      renewed = 0,
      hp = 0,
      stock = 0,
      both = 0,
      worse = 0,
      better = 0,
      y = 0,
      sq = 0;
    for (let i = 0; i < rep; i++) {
      const cache = new Map();
      const die = (tag, id, ordinal, pos, dieSize) => {
        const key = [tag, id, ordinal, pos, dieSize].join('/');
        if (!cache.has(key)) cache.set(key, face(seed, dieSize, 'lily-retry', batch, i, key));
        return cache.get(key);
      };
      const [a, b, c, e] = plans.map(
        (history) => encounter(team, history, site, seed, 'untilNight', false, die).final,
      );
      kept += a.all;
      renewed += b.all;
      hp += c.all;
      stock += e.all;
      both += a.all * b.all;
      worse += Number(b.all < a.all);
      better += Number(b.all > a.all);
      y += b.rescued - a.rescued;
      sq += (b.rescued - a.rescued) ** 2;
    }
    assert.ok(kept === both + worse && renewed === both + better);
    rows.push({
      seed,
      hero: d.hero,
      trio: d.trio.join('/'),
      mode,
      batch,
      firstChange: shift,
      original: count.join('/'),
      n: rep,
      kept,
      renewed,
      hp,
      stock,
      both,
      worse,
      better,
      y,
      sq,
      rankEligible: false,
    });
  }
  return rows;
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [file, source, out, n] = process.argv.slice(2);
  const packet = JSON.parse(readFileSync(file));
  const by = new Map(packet.rows.filter((row) => !row[1]).map((row) => [row[0], row]));
  const data = JSON.parse(readFileSync(source));
  const changed = data.flatMap((v) => v[3]).filter((v) => v.mode === 'lost' || v.mode === 'gained');
  const rows = changed.flatMap((d) => {
    assert.deepEqual(packet.teams[d.t], d.trio);
    const team = [d.hero, ...d.trio].map((k, i) => choose(by.get(k), d.seed, i));
    return repeat(d, team, +n);
  });
  writeFileSync(out, JSON.stringify(rows), { flag: 'wx' });
}

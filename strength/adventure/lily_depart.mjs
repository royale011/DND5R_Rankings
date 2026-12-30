// Only append a checkpoint after an actual fourth destruction, never after
// an inferred diagnosis, an unplayed branch or the next long rest.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { gzipSync } from 'node:zlib';
import { pathToFileURL } from 'node:url';
import { resolve, dirname } from 'node:path';
import { choose } from './lily_panel.mjs';
import { select } from './lily_tricks.mjs';
import { toolsOnBody } from './lily_dispatch.mjs';

export function checkpoint(episode, cards, engine, receipt) {
  const q = episode.intro;
  assert.ok(
    q.heard &&
      episode.local &&
      receipt.day.rescued === 4 &&
      !receipt.beforeLong &&
      receipt.spent.long === 0,
  );
  assert.ok(q.cost === 38 && receipt.at >= q.at && q.entered === 1);
  const last = receipt.trace.filter((e) => e[1] === 'destroy');
  assert.deepEqual(
    last.map((e) => e[3]),
    [0, 1, 2, 3],
  );
  assert.equal(last[3][0], receipt.at);
  const people = receipt.snapshot.map((p, i) => {
    const c = cards[i];
    assert.equal(c.proof, p.proof);
    if (p.status === 'dead') {
      assert.equal(p.hp, 0);
      assert.ok(p.confirmed);
      return null;
    }
    assert.ok(
      p.hp > 0 && p.hp <= c.hp && Object.values(p.stock).every((v) => Number.isInteger(v) && v >= 0),
    );
    assert.ok(p.slots.every((v, n) => Number.isInteger(v) && v >= 0 && v <= c.slots[n]));
    const speed = engine.actors[c.proof].speed;
    assert.ok(speed >= 30 && speed % 5 === 0);
    const [dice, expires] = receipt.songs[i];
    return [
      p.hp,
      c.skill[0],
      +c.trained.includes('Athletics'),
      +Object.hasOwn(c.access, 'Guidance'),
      p.stock.wind,
      +(c.levels.Fighter >= 2),
      p.stock.song,
      c.levels.Bard ?? 0,
      dice,
      expires,
      speed,
      p.dice.length,
      p.slots[0],
      p.slots[1],
      p.slots[2],
      p.stock.pact,
    ];
  });
  assert.ok(people.some(Boolean));
  return [q.seed, q.tries, +!!q.recognized, q.at, receipt.at, episode.wait, episode.dead, people];
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [root, pack, src, driver, manifest, ids, mode, times, where] = process.argv.slice(2);
  const read = (p) => JSON.parse(readFileSync(p));
  const roster = read(pack);
  const by = new Map(roster.rows.filter((x) => !x[1]).map((t) => [t[0], t]));
  const config = new Map(read(manifest).grants.map(([k, v, p, c]) => [JSON.stringify([k, v, p]), c]));
  const programs = read(root + '/engines.json'),
    loaded = new Map();
  const game = await import(pathToFileURL(src));
  const room = await import(pathToFileURL(resolve(dirname(src), 'lily_panel.mjs')));
  const { row, runEpisode } = await import(pathToFileURL(driver));
  let ep, receipt;
  const ops = {
    ...game,
    journey(...args) {
      ep = game.journey(...args);
      return ep;
    },
  };
  const quiet = {
    encounter(...args) {
      receipt = room.encounter(...args);
      return receipt;
    },
  };
  for (const i of JSON.parse(ids)) {
    const hero = roster.rows[i],
      [pg, co] = programs[i],
      dir = root + '/' + pg;
    const key = pg + '/' + co;
    if (!loaded.has(key)) loaded.set(key, await game.native(dir, dir + '/' + co));
    const engine = loaded.get(key);
    const out = [];
    for (const batch of [1, 2]) {
      const cases = [];
      const summary = { team: row(), team3: row() };
      for (let rep = 0; rep < +times; rep++)
        for (const [j, trio] of roster.teams.entries()) {
          const seed = 53000000 + batch * 100000 + 1000 * rep + j;
          const picks = [hero, ...trio.map((k) => by.get(k))].map(([n, v, role, opts], idx) => [
            n,
            v,
            toolsOnBody(choose([n, v, role, opts], seed, idx), engine),
          ]);
          const base = picks.map((q) => q[2]),
            selected = picks.map((q) => select(q, config, 'allThree'));
          const state = row();
          ep = receipt = null;
          runEpisode(ops, engine, quiet, base, selected, seed, 'team', mode, state);
          const repeat = state.door && !state.entered;
          for (const field in state) {
            summary.team[field] += state[field];
            if (!repeat) summary.team3[field] += state[field];
          }
          if (repeat) {
            assert.ok(!receipt);
            runEpisode(ops, engine, quiet, base, selected, seed, 'team3', mode, summary.team3);
          }
          if (receipt?.day.rescued === 4) {
            assert.ok(ep.intro.tries > 1 === !!repeat);
            cases.push(checkpoint(ep, selected, engine, receipt));
          }
        }
      assert.equal(cases.length, summary.team3.fourth);
      out.push({ i, id: hero.slice(0, 3), mode, batch, summary, cases });
    }
    writeFileSync(resolve(where, i + '.snap.gz'), gzipSync(JSON.stringify(out), { level: 2 }), {
      flag: 'wx',
    });
  }
}

// Assign every eligible build the same trios. 'sampled' reuses the result of
// one card from that opening. It never draws the party or encounters again.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve, dirname } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createHash } from 'node:crypto';
import { Foresight } from './lily_foresight.mjs';
import { choose } from './lily_panel.mjs';
import { toolsOnBody } from './lily_dispatch.mjs';
import { select } from './lily_tricks.mjs';
import { refresh } from './lily_augment.mjs';
import { trace } from './lily_skills.mjs';
import { walking } from './lily_walkout.mjs';

const empty = () => ({
  n: 0,
  entered: 0,
  cleared: 0,
  first: 0,
  full: 0,
  freed: 0,
  equal: 0,
  lost: 0,
  dead: 0,
  down: 0,
  slots: 0,
  spent: 0,
  tries: 0,
});
function collect(t, ep, trail) {
  t.n++;
  t.entered += ep.entered;
  t.cleared += ep.local;
  t.tries += ep.tries;
  t.down += ep.down;
  t.dead += ep.dead;
  t.slots += ep.spent;
  if (trail) {
    t.first += trail.first;
    t.full += trail.fourth;
    t.freed += trail.freed;
    t.equal += trail.equal;
    t.lost += trail.lost;
    t.spent += trail.spells;
  }
}
const read = (p) => JSON.parse(readFileSync(p));
const hash = (t) => createHash('sha256').update(JSON.stringify(t)).digest('hex');
const [root, people, main, driver, contract, list, mode, seedBase, out] = process.argv.slice(2);
const group = read(people),
  schedule = read(root + '/engines.json'),
  runs = JSON.parse(list);
const grants = new Map(
  read(resolve(dirname(out), 'grants')).proofs.map((g) => [g.i + '/' + g.proof, g]),
);
const books = new Map(read(contract).grants.map(([n, v, h, c]) => [JSON.stringify([n, v, h]), c]));
const game = await import(pathToFileURL(main));
const { row, runEpisode } = await import(pathToFileURL(driver));
const room = await import(pathToFileURL(resolve(dirname(main), 'lily_panel.mjs')));
const by = new Map(group.rows.filter((x) => !x[1]).map((t, i) => [t[0], group.rows.indexOf(t)]));
const road = walking(mode, 30);
const [file, section] = schedule[runs[0]];
const engine = await game.native(root + '/' + file, root + '/' + file + '/' + section);
let ep, forecast, trail;
const ops = {
  ...game,
  journey(...a) {
    a[4] = { ...a[4], forecast };
    ep = game.journey(...a);
    return ep;
  },
};
const quiet = {
  encounter(cards, body, site, seed, action, log) {
    const y = room.encounter(
      cards,
      body,
      { ...site, forecast, policy: 'cooperate' },
      seed,
      action,
      log,
    );
    trail = trace(y, cards, ep, engine, seed, road);
    return y;
  },
};
function load(i, card) {
  const [name, v] = group.rows[i];
  const raw = refresh(toolsOnBody(card, engine), i, grants, engine);
  return [raw, select([name, v, raw], books, 'allThree')];
}
const output = [];
for (const wave of [1, 2]) {
  const allies = group.teams.map((trio, j) => {
    const seed = Number(seedBase) + 100000 * wave + j;
    const party = trio.map((key, r) => {
      const i = by.get(key);
      return load(i, choose(group.rows[i], seed, r + 1));
    });
    return { seed, party };
  });
  const pairing = hash(
    allies.map(({ seed, party }) => [seed, ...party.map(([card]) => card.proof)]),
  );
  for (const i of runs) {
    assert.deepEqual(schedule[i], [file, section]);
    const subject = group.rows[i];
    const loyal = ['Warlock/Future You Patron/ValdaPlayerPack', 'Wizard/Diviner/XPHB'].indexOf(
      subject[0],
    );
    const choices = subject[3].map(([p, t]) => ({
      p,
      key: t.proof,
      used: 0,
      all: empty(),
      selected: empty(),
    }));
    const roster = subject[3].map(([, c]) => load(i, c));
    let differ = 0,
      spread = 0,
      entered = 0,
      freed = 0,
      casualty = 0,
      spending = 0;
    for (const { seed, party } of allies) {
      const actual = choose(subject, seed, 0).proof;
      let low = 48,
        high = 0;
      const marks = new Set(),
        safe = new Set(),
        deaths = new Set(),
        costs = new Set();
      for (const [id, entry] of choices.entries()) {
        const members = [roster[id], ...party],
          base = members.map((v) => v[0]),
          chosen = members.map((v) => v[1]);
        forecast = new Foresight(
          seed,
          loyal === 1 ? 'wizard' : 'warlock',
          loyal >= 0 ? 'guard' : 'none',
        );
        trail = null;
        ep = null;
        runEpisode(ops, engine, quiet, base, chosen, seed, 'team3', mode, row());
        assert.ok(ep && !!ep.local === !!trail);
        collect(entry.all, ep, trail);
        if (entry.key === actual) {
          entry.used++;
          collect(entry.selected, ep, trail);
        }
        const amount = trail?.equal ?? 0;
        low = Math.min(low, amount);
        high = Math.max(high, amount);
        marks.add(ep.entered);
        safe.add(trail?.freed ?? 0);
        deaths.add(ep.dead);
        costs.add(ep.spent + '/' + (trail?.spells ?? 0));
      }
      differ += Number(low !== high);
      spread += high - low;
      entered += Number(marks.size > 1);
      freed += Number(safe.size > 1);
      casualty += Number(deaths.size > 1);
      spending += Number(costs.size > 1);
    }
    output.push({
      i,
      wave,
      mode,
      pairing,
      differ,
      spread,
      entered,
      freed,
      casualty,
      spending,
      choices,
    });
  }
  assert.equal(
    pairing,
    hash(allies.map(({ seed, party }) => [seed, ...party.map(([card]) => card.proof)])),
  );
}
writeFileSync(out, JSON.stringify(output), { flag: 'wx' });

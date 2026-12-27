// A broad filter only. Every count must tie to the all-start replay or
// the excluded starts must be run as well. An exclusion never scores zero.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { dirname, resolve } from 'node:path';
import { choose } from './lily_panel.mjs';
import { select } from './lily_tricks.mjs';
import { toolsOnBody } from './lily_dispatch.mjs';
import { refresh } from './lily_augment.mjs';
import { checkpoint } from './lily_depart.mjs';
import { walking, finish, force } from './lily_walkout.mjs';

const read = (p) => JSON.parse(readFileSync(p));
export function pack(a, engine, state, id) {
  const card = engine.actors[a.proof];
  assert.ok(state && card.level === 5);
  const skill = engine.extra?.[a.proof];
  return {
    seat: id,
    cls: card.cls,
    learned: card.releasable.filter((n) => ['Misty Step', 'Fly'].includes(n) && card.known.includes(n)),
    names: card.known.filter((n) => ['Misty Step', 'Fly', 'Knock'].includes(n)),
    proof: a.proof,
    slots: state.slice(12, 15),
    pact: state[15],
    dex: a.stat[1],
    sleight: skill?.sleight ? skill.sleightMod : null,
    hp: state[0],
    speed: state[10],
  };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [root, p, src, driver, contract, ids, mode, all, file] = process.argv.slice(2);
  const group = read(p),
    recipes = read(root + '/engines.json');
  const spells = new Map(read(contract).grants.map(([n, v, h, c]) => [JSON.stringify([n, v, h]), c]));
  const grants = new Map(
    read(resolve(dirname(file), 'grants')).proofs.map((e) => [e.i + '/' + e.proof, e]),
  );
  const game = await import(pathToFileURL(src));
  const { row, runEpisode } = await import(pathToFileURL(driver));
  const room = await import(pathToFileURL(resolve(dirname(src), 'lily_panel.mjs')));
  const by = new Map(group.rows.filter((t) => !t[1]).map((q) => [q[0], q]));
  const route = walking(mode, 30),
    loaded = new Map(),
    trials = [];
  let episode, paid;
  const ops = {
    ...game,
    journey(...args) {
      episode = game.journey(...args);
      return episode;
    },
  };
  const quiet = {
    encounter(cards, body, site, seed, action, log) {
      paid = room.encounter(cards, body, { ...site, policy: 'cooperate' }, seed, action, log);
      return paid;
    },
  };
  const indices = new Map(group.rows.map((t, i) => [t, i]));
  for (const i of JSON.parse(ids)) {
    const [pg, co] = recipes[i];
    const hero = group.rows[i];
    const key = pg + '/' + co;
    if (!loaded.has(key)) loaded.set(key, await game.native(root + '/' + pg, root + '/' + key));
    const engine = loaded.get(key);
    for (const batch of [1, 2]) {
      const stranded = [];
      let tested = 0;
      for (const [j, trio] of group.teams.entries()) {
        if (
          all !== 'all' &&
          !trio.every((n) => ['Monk', 'Rogue', 'Sorcerer', 'Warlock', 'Wizard'].includes(n))
        )
          continue;
        for (let rep = 0; rep < 16; rep++) {
          const seed = 53000000 + batch * 100000 + 1000 * rep + j;
          const crew = [hero, ...trio.map((t) => by.get(t))].map((t, id) => {
            const [n, v] = t;
            const q = toolsOnBody(choose(t, seed, id), engine);
            return [n, v, refresh(q, indices.get(t), grants, engine)];
          });
          const chosen = crew.map((q) => select(q, spells, 'allThree'));
          if (all !== 'all' && chosen.some((c) => c.skill[0] >= 0 || Object.hasOwn(c.access, 'Guidance')))
            continue;
          tested++;
          episode = paid = null;
          runEpisode(
            ops,
            engine,
            quiet,
            crew.map((t) => t[2]),
            chosen,
            seed,
            'team3',
            mode,
            row(),
          );
          if (!paid || !paid.day.all) continue;
          const step = checkpoint(episode, chosen, engine, paid);
          const [_, tries, named, start, cured, wait, deaths, states] = step;
          const visit = cured + (named ? 0 : 60);
          const action = force(states, visit + route.reach, seed);
          if (action.opened) continue;
          const present = chosen.flatMap((c, id) =>
            states[id] ? [pack(c, engine, states[id], id)] : [],
          );
          assert.equal(present.length + deaths, 4);
          stranded.push({ seed, tries, named, at: visit + route.reach, when: cured, people: present });
        }
      }
      trials.push({ i, batch, mode, checked: tested, stranded });
    }
  }
  writeFileSync(file, JSON.stringify(trials), { flag: 'wx' });
}

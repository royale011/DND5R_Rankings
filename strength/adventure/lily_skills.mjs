// Same journey to the table. Only the selected rescue policy changes the subsequent costs.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { dirname, resolve } from 'node:path';
import { choose } from './lily_panel.mjs';
import { toolsOnBody } from './lily_dispatch.mjs';
import { select } from './lily_tricks.mjs';
import { refresh } from './lily_augment.mjs';
import { checkpoint } from './lily_depart.mjs';
import { walking, finish, force } from './lily_walkout.mjs';

export const branches = ['restored', 'cooperate', 'proactive', 'noMaterial', 'otherOnly'];
const empty = () => ({
  n: 0,
  entered: 0,
  local: 0,
  dead: 0,
  assist: 0,
  first: 0,
  second: 0,
  third: 0,
  fourth: 0,
  attempts: 0,
  hitDice: 0,
  injury: 0,
  guide: 0,
  advanced: 0,
  personal: 0,
  uses: 0,
  checked: 0,
  broken: 0,
  magic: 0,
  spells: 0,
  word: 0,
  cure: 0,
  pulse: 0,
  freed: 0,
  fiveMinutes: 0,
  dayLost: 0,
  dayEqual: 0,
  lost: 0,
  equal: 0,
});
export function trace(y, party, episode, engine, seed, route) {
  const state = empty();
  const day = y.beforeLong?.used ?? y.spent;
  const count = y.day.rescued;
  const stop = y.trace.findIndex((e) => e[1] === 'long-rest');
  const steps = stop < 0 ? y.trace : y.trace.slice(0, stop);
  let last = -1;
  for (const [, key, actor, what, x] of steps) {
    if (key === 'destroy') assert.equal(what, ++last);
    if (key === 'guidance' && actor === '0') state.guide++;
    if (key === 'cast' && actor === '0') {
      if (what === 'Healing Word') state.word++;
      if (what === 'Cure Wounds') state.cure++;
      if (what === 'Aura of Vitality') state.pulse++;
    }
    if (key === 'used-strength') state.uses++;
    if (key === 'strength') {
      state.advanced++;
      state.personal += Number(actor === '0');
    }
    if (key === 'check-strength') {
      state.checked++;
      if (x < what) state.broken++;
    }
  }
  assert.equal(last + 1, count);
  state.local = 1;
  state.assist = episode.aid;
  state.attempts = day.tried;
  state.injury = day.injury;
  state.hitDice = day.hd;
  state.magic = day.magic;
  state.spells = day.spellLevels;
  for (const k of ['first', 'second', 'third', 'fourth'].slice(0, count)) state[k]++;
  const full = count === 4;
  if (full) {
    const [, , named, , start, , , people] = checkpoint(episode, party, engine, y);
    const departure = start + (named ? 0 : 60);
    const pay = force(people, departure + route.reach, seed);
    const end = finish(route, departure, pay, { clear: true, light: true, contact: true, willing: true });
    state.freed = Number(end.safe !== null);
    state.fiveMinutes = Number(end.safe !== null && end.safe <= start + 300);
  }
  state.dayLost = 4 * (count + 8 * Number(count > 0));
  state.dayEqual = 12 * count;
  state.lost = state.dayLost - 3 * (+full - state.freed);
  state.equal = state.dayEqual - 9 * (+full - state.freed);
  return state;
}

// Optimisation only. An empty pact pool is not a permanent lack of slots.
// The actual cast still needs a real slot at the moment of payment.
export function eligibleLater(c, owner) {
  return (
    owner.hp > 0 &&
    Object.hasOwn(c.access, 'Enhance Ability') &&
    (owner.slots.slice(1).some((x) => x > 0) || c.pact[1] > 0)
  );
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [root, p, source, driver, contract, at, mode, limit, dest] = process.argv.slice(2);
  const read = (f) => JSON.parse(readFileSync(f));
  const game = await import(pathToFileURL(source));
  const { runEpisode, row } = await import(pathToFileURL(driver));
  const room = await import(pathToFileURL(resolve(dirname(source), 'lily_panel.mjs')));
  const index = Number(at),
    packet = read(p),
    [program, co] = read(root + '/engines.json')[index];
  const engine = await game.native(root + '/' + program, root + '/' + program + '/' + co);
  const grants = new Map(
    read(resolve(dirname(dest), 'grants')).proofs.map((r) => [r.i + '/' + r.proof, r]),
  );
  const spells = new Map(read(contract).grants.map(([n, v, s, k]) => [JSON.stringify([n, v, s]), k]));
  const actors = new Map(packet.rows.filter((t) => !t[1]).map((t, i) => [t[0], t]));
  const ids = new Map(packet.rows.map((t, i) => [t, i]));
  const hero = packet.rows[index],
    out = [],
    route = walking(mode, 30);
  let ep, stages;
  const ops = {
    ...game,
    journey(...args) {
      ep = game.journey(...args);
      return ep;
    },
  };
  const quiet = {
    encounter(cards, body, site, seed, action, audit) {
      assert.ok(ep.local && action === 'later' && audit);
      const result = room.encounter(cards, body, site, seed, action, audit);
      const initial = trace(result, cards, ep, engine, seed, route);
      stages.restored = initial;
      const eligible = cards.some((card, i) => eligibleLater(card, body[i]));
      for (const policy of branches.slice(1)) {
        if (
          !eligible ||
          (policy !== 'proactive' && !initial.injury) ||
          (policy === 'noMaterial' &&
            !cards.some((c) => c.levels.Psion === 5 && Object.hasOwn(c.access, 'Enhance Ability')))
        ) {
          stages[policy] = initial;
          continue;
        }
        const y = room.encounter(cards, body, { ...site, policy }, seed, action, true);
        const res = trace(y, cards, ep, engine, seed, route);
        if (!res.advanced) assert.deepEqual(res, initial);
        stages[policy] = res;
      }
      return result;
    },
  };
  for (const wave of [1, 2]) {
    const totals = Object.fromEntries(
      ['team', 'team3'].map((a) => [a, Object.fromEntries(branches.map((k) => [k, empty()]))]),
    );
    for (let rep = 0; rep < +limit; rep++)
      for (const [j, trio] of packet.teams.entries()) {
        const seed = 53000000 + wave * 100000 + 1000 * rep + j;
        const group = [hero, ...trio.map((k) => actors.get(k))].map((t, id) => {
          const [n, v, r, opts] = t;
          const card = toolsOnBody(choose(t, seed, id), engine);
          return [n, v, refresh(card, ids.get(t), grants, engine)];
        });
        const base = group.map((t) => t[2]),
          chosen = group.map((t) => select(t, spells, 'allThree'));
        let prior;
        for (const kind of ['team', 'team3']) {
          if (!prior || (prior.door && !prior.entered)) {
            prior = row();
            ep = null;
            stages = {};
            runEpisode(ops, engine, quiet, base, chosen, seed, kind, mode, prior);
          }
          for (const key of branches) {
            const z = totals[kind][key];
            z.n++;
            z.entered += prior.entered;
            z.dead += prior.dead;
            if (!prior.ended) continue;
            for (const [k, v] of Object.entries(stages[key])) z[k] += v;
          }
        }
      }
    out.push({ id: hero.slice(0, 3), index, mode, wave, totals });
  }
  writeFileSync(dest, JSON.stringify(out), { flag: 'wx' });
}

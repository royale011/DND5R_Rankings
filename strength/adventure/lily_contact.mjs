// The alert is received by whoever was actually present. Conditions are
// paired within the same opener. These are not probabilities of GM behaviour.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { resolve, dirname } from 'node:path';
import { choose } from './lily_panel.mjs';
import { toolsOnBody } from './lily_dispatch.mjs';
import { completed } from './lily_window.mjs';
import { select } from './lily_tricks.mjs';
import { empower } from './lily_pacing.mjs';

const policies = {
  heard: { request: false },
  ask: {},
  backed: { advocate: true },
  noSource: { consent: false },
  spring: { entry: 'spring' },
  contradiction: { contradiction: true },
  noTalk: { communicate: false, initialCommunication: false },
  missed: { split: false },
  delayed: { daylight: false },
};
export function setup(conditions, policy) {
  assert.ok(Object.hasOwn(policies, policy));
  return {
    ...conditions,
    entry: 'testimony',
    initialCommunication: true,
    search: true,
    communicate: true,
    privacy: true,
    consent: true,
    pledge: true,
    available: true,
    independent: true,
    translated: false,
    advocate: false,
    contradiction: false,
    knowsMission: true,
    request: true,
    likeness: true,
    ...policies[policy],
  };
}

export function opening(game, room, quiet, engine, base, chosen, cards, seed, plan) {
  let arrived;
  const record = game.journey(engine, base, seed, 'paired', plan, (s) => {
    arrived = s;
  });
  const v = record.intro;
  assert.equal(v.cost, 38);
  const result = { v, stage: 'pending', num: 0, effort: 0, spent: 0, after: 0 };
  // This roster had already met Glitter overnight and identified Gorba
  // in T13. Actual help does not supply a fourth likeness.
  if (!record.entered) return result;
  assert.ok(v.heard && (!v.solo || v.usingTools));
  const identified = [true, true, true, !!v.recognized];
  if (record.started) {
    const y = quiet.encounter(chosen, arrived.hand, { ...arrived.site, identified }, seed, 'later');
    result.stage = 'safe';
    result.num = y.day.rescued;
    result.effort = y.beforeLong?.used.tried ?? y.spent.tried;
    result.spent = y.beforeLong?.used.hd ?? y.spent.hd;
    result.after = y.final.rescued;
  } else if (record.departed && record.local && !record.down && !record.dead) {
    const { postAt, hand } = arrived;
    const y = room.encounter(
      cards,
      hand,
      { ...room.BASE, now: postAt + 126, identified },
      seed,
      'available',
      true,
    );
    result.stage = 'open';
    result.num = completed(y.trace, postAt, 300).equal / 3;
    result.after = result.num;
  }
  assert.ok(result.num <= result.after && result.after <= 3 + v.recognized);
  return result;
}

function empty() {
  return {
    n: 0,
    first: 0,
    found: 0,
    contact: 0,
    witness: 0,
    ilmar: 0,
    recognized: 0,
    appeal: 0,
    appealWon: 0,
    offered: 0,
    limited: 0,
    diversion: 0,
    solo: 0,
    soloEntered: 0,
    entered: 0,
    tools: 0,
    elapsed: 0,
    safe: [0, 0, 0, 0, 0],
    open: [0, 0, 0, 0, 0],
    pending: 0,
    effort: 0,
    spent: 0,
    later: 0,
    reasons: {},
    limitedEntered: 0,
    limitedFour: 0,
  };
}
function add(acc, r) {
  const { v, stage, num } = r;
  for (const key of [
    'first',
    'found',
    'contact',
    'witness',
    'ilmar',
    'recognized',
    'appeal',
    'appealWon',
    'offered',
    'limited',
    'diversion',
    'solo',
    'entered',
  ])
    acc[key] += v[key];
  acc.n++;
  acc.elapsed += v.at;
  acc.tools += Number(v.usingTools ?? 0);
  acc.soloEntered += Number(v.solo && v.entered);
  acc.limitedEntered += Number(v.limited && v.entered);
  acc.limitedFour += Number(v.limited && num === 4);
  if (stage === 'pending') acc.pending++;
  else acc[stage][num]++;
  acc.effort += r.effort;
  acc.spent += r.spent;
  acc.later += r.after - num;
  acc.reasons[v.reasonToHelp] = (acc.reasons[v.reasonToHelp] ?? 0) + 1;
}
export async function field(game, room, quiet, root, packet, contract, ids, reps, arms) {
  const by = new Map(packet.rows.filter((x) => !x[1]).map((x) => [x[0], x]));
  const plan = new Map(contract.grants.map(([k, v, p, c]) => [JSON.stringify([k, v, p]), c]));
  const schedules = JSON.parse(readFileSync(root + '/engines.json')),
    loaded = new Map(),
    out = [];
  const configurations = arms.map((a) => [a, setup(game.CONDITIONAL, a)]);
  for (const i of ids) {
    const hero = packet.rows[i],
      [prog, co] = schedules[i];
    const address = prog + '/' + co;
    if (!loaded.has(address))
      loaded.set(address, await game.native(root + '/' + prog, root + '/' + address));
    const engine = loaded.get(address);
    for (let batch = 1; batch <= 2; batch++) {
      const results = Object.fromEntries(arms.map((a) => [a, empty()]));
      for (let rep = 0; rep < reps; rep++)
        for (const [t, trio] of packet.teams.entries()) {
          const seed = 53000000 + batch * 100000 + 1000 * rep + t;
          const group = [hero, ...trio.map((a) => by.get(a))].map(([k, v, role, options], z) => [
            k,
            v,
            toolsOnBody(choose([k, v, role, options], seed, z), engine),
          ]);
          const base = group.map((e) => e[2]);
          const chosen = group.map((e) => select(e, plan, 'allThree'));
          const cards = empower(chosen, engine, 'cooperate');
          // At first-contact disclosure the alternate T6/T9 follow-up isn't played.
          // Never reuse a run if a changed condition can still affect it.
          let shared;
          for (const [key, opts] of configurations) {
            const common = ['heard', 'ask', 'backed', 'noSource', 'spring'].includes(key);
            const result =
              common && shared
                ? shared
                : opening(game, room, quiet, engine, base, chosen, cards, seed, opts);
            if (common && result.v.first) shared = result;
            add(results[key], result);
          }
        }
      out.push({ i, id: hero.slice(0, 3), batch, results });
    }
  }
  return out;
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [base, people, hook, plan, to, ids, n, arms] = process.argv.slice(2);
  const read = (x) => JSON.parse(readFileSync(x));
  const load = (x) => import(pathToFileURL(resolve(dirname(hook), x)).href);
  writeFileSync(
    to,
    JSON.stringify(
      await field(
        await load(hook),
        await load('../rescue/lily_panel.mjs'),
        await load('lily_panel.mjs'),
        base,
        read(people),
        read(plan),
        JSON.parse(ids),
        +n,
        JSON.parse(arms),
      ),
    ),
    { flag: 'wx' },
  );
}

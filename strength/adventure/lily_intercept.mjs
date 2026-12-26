// All players know T17's location from Glitter. No party learns the guard's
// orders or the available action count from the episode boundary.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { dirname, resolve } from 'node:path';
import { choose } from './lily_panel.mjs';
import { setup } from './lily_contact.mjs';
import { toolsOnBody } from './lily_dispatch.mjs';
import { completed } from './lily_window.mjs';
import { empower } from './lily_pacing.mjs';
import { select } from './lily_tricks.mjs';

const route = {
  floor: true,
  ward: true,
  upstairs: false,
  questions: false,
  known: true,
  seen: true,
  light: true,
  reachable: true,
};
const styles = {
  after: null,
  inspect: { actions: 0, move: 6, checkMind: false, route },
  one: { actions: 1, move: 6, checkMind: false, route },
  trained: { actions: 1, move: 6, checkMind: true, route },
  three: { actions: 3, move: 6, checkMind: true, route },
  guided: { actions: 1, move: 6, checkMind: true, audible: true, route },
  sustained: { actions: 3, move: 6, checkMind: true, audible: true, route },
};
export function score(stage, n) {
  assert.ok(['safe', 'open', 'pending'].includes(stage) && Number.isInteger(n) && n >= 0 && n <= 4);
  return [n === 0 ? 0 : (8 + n) * (stage === 'safe' ? 4 : 1), 3 * n * (stage === 'safe' ? 4 : 1)];
}

function play(game, rescue, quiet, engine, base, chosen, cards, seed, style) {
  let state;
  const opt = { ...setup(game.CONDITIONAL, 'ask'), early: styles[style], members: chosen };
  assert.ok(Object.hasOwn(styles, style));
  const result = game.journey(engine, base, seed, 'paired', opt, (r) => {
    state = r;
  });
  const q = result.intro,
    opener = result.opener;
  const pre = Number(!!opener?.released);
  const v = {
    entered: q.entered,
    pre,
    attempts: opener?.tries.length ?? 0,
    casts: opener?.tries.filter((t) => t.cast).length ?? 0,
    guided: opener?.tries.filter((t) => t.guided).length ?? 0,
    injury: opener?.costs ?? 0,
    wound: Number(!!opener?.costs),
    wind: opener?.tries.filter((t) => t.mind && t.loss === 0).length ?? 0,
    active: result.active,
    dead: result.dead,
    escape: result.departed,
    fallen: result.down,
    local: result.local,
    hpLost: result.hpLost ?? 0,
    stage: 'pending',
    done: pre,
    effort: 0,
    afterEscape: 0,
    earliest: 0,
  };
  if (!v.entered) return v;
  if (result.departed) {
    assert.ok(Number.isInteger(result.escapeRound) && result.escapeRound >= 0 && result.escapeHP > 0);
    v.afterEscape = result.rounds - result.escapeRound;
    v.earliest = Number(v.afterEscape >= 1);
  }
  assert.ok(q.heard);
  const identified = [true, true, true, !!q.recognized];
  if (result.started) {
    const y = quiet.encounter(
      chosen,
      state.hand,
      { ...state.site, identified, opener },
      seed,
      'later',
      true,
    );
    if (pre) assert.ok(y.trace.every((e) => e[1] !== 'destroy' || e[3] !== 0));
    v.stage = 'safe';
    v.done = y.day.rescued;
    v.effort = y.beforeLong?.used.tried ?? y.spent.tried;
  } else if (result.departed && result.local && !result.down && !result.dead) {
    const { hand, postAt } = state;
    const y = rescue.encounter(
      cards,
      hand,
      { ...rescue.BASE, now: postAt + 126, identified, opener },
      seed,
      'available',
      true,
    );
    const c = completed(y.trace, postAt, 300);
    assert.ok(!pre || !c.first);
    v.stage = 'open';
    v.done = pre + c.equal / 3;
  }
  assert.ok(v.done >= pre && v.done <= 3 + q.recognized);
  return v;
}

function stats() {
  return {
    n: 0,
    entered: 0,
    pre: 0,
    attempts: 0,
    casts: 0,
    guided: 0,
    injury: 0,
    wound: 0,
    wind: 0,
    active: 0,
    dead: 0,
    escape: 0,
    fallen: 0,
    local: 0,
    hpLost: 0,
    afterEscape: 0,
    earliest: 0,
    effort: 0,
    safe: 0,
    open: 0,
    pending: 0,
    safeFour: 0,
    allReleased: 0,
    onlyEarly: 0,
    lost: 0,
    equal: 0,
    more: 0,
    fewer: 0,
    moreDeaths: 0,
    fewerDeaths: 0,
  };
}
function add(q, v, original) {
  assert.equal(v.entered, original.entered);
  q.n++;
  for (const k of [
    'entered',
    'pre',
    'attempts',
    'casts',
    'guided',
    'injury',
    'wound',
    'wind',
    'active',
    'dead',
    'escape',
    'fallen',
    'local',
    'hpLost',
    'afterEscape',
    'earliest',
    'effort',
  ])
    q[k] += v[k];
  q[v.stage]++;
  q.safeFour += Number(v.stage === 'safe' && v.done === 4);
  q.allReleased += Number(v.done === 4);
  q.onlyEarly += Number(v.stage === 'pending' && v.pre);
  q.moreDeaths += Number(v.dead > original.dead);
  q.fewerDeaths += Number(v.dead < original.dead);
  const [lost, equal] = score(v.stage, v.done);
  const base = score(original.stage, original.done)[1];
  q.lost += lost;
  q.equal += equal;
  q.more += Number(equal > base);
  q.fewer += Number(equal < base);
}
export async function field(game, rescue, quiet, root, packet, contract, ids, reps, arms) {
  const by = new Map(packet.rows.filter((x) => !x[1]).map((x) => [x[0], x]));
  const plan = new Map(contract.grants.map(([k, v, p, c]) => [JSON.stringify([k, v, p]), c]));
  const schedules = JSON.parse(readFileSync(root + '/engines.json')),
    loaded = new Map(),
    out = [];
  assert.equal(arms[0], 'after');
  for (const i of ids) {
    const hero = packet.rows[i],
      [prog, co] = schedules[i];
    const addr = prog + '/' + co;
    if (!loaded.has(addr)) loaded.set(addr, await game.native(root + '/' + prog, root + '/' + addr));
    const engine = loaded.get(addr);
    for (let batch = 1; batch <= 2; batch++) {
      const totals = Object.fromEntries(arms.map((m) => [m, stats()]));
      for (let rep = 0; rep < reps; rep++)
        for (const [t, trio] of packet.teams.entries()) {
          const seed = 53000000 + batch * 100000 + 1000 * rep + t;
          const roster = [hero, ...trio.map((a) => by.get(a))].map(([k, v, role, options], z) => [
            k,
            v,
            toolsOnBody(choose([k, v, role, options], seed, z), engine),
          ]);
          const base = roster.map((e) => e[2]);
          const chosen = roster.map((e) => select(e, plan, 'allThree'));
          const cards = empower(chosen, engine, 'cooperate');
          let control;
          for (const name of arms) {
            const done =
              control && !control.entered
                ? control
                : play(game, rescue, quiet, engine, base, chosen, cards, seed, name);
            if (name === 'after') control = done;
            add(totals[name], done, control);
          }
        }
      out.push({ id: hero.slice(0, 3), i, batch, totals });
    }
  }
  return out;
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [root, p, hook, grants, to, ids, reps, arms] = process.argv.slice(2);
  const read = (f) => JSON.parse(readFileSync(f));
  const load = (x) => import(pathToFileURL(resolve(dirname(hook), x)).href);
  writeFileSync(
    to,
    JSON.stringify(
      await field(
        await load(hook),
        await load('../rescue/lily_panel.mjs'),
        await load('lily_panel.mjs'),
        root,
        read(p),
        read(grants),
        JSON.parse(ids),
        +reps,
        JSON.parse(arms),
      ),
    ),
    { flag: 'wx' },
  );
}

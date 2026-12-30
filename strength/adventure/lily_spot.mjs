// Repeat from the exact post-combat snapshot. Disabling a power here does
// not remove it from an earlier fight, reroll the door, or teach a new one.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

export function changed(card, arm) {
  const c = { ...card, skill: card.skill.slice(), access: { ...card.access } };
  if (arm === 'untrained-bonus') c.skill[0] -= Math.max(1, c.stat[5]);
  if (['no-guidance', 'no-origin', 'no-combination'].includes(arm)) delete c.access.Guidance;
  if (['no-word', 'no-origin', 'no-combination'].includes(arm)) delete c.access['Healing Word'];
  if (['no-mind', 'no-combination'].includes(arm)) c.noMind = true;
  if (['sustain', 'cooperate', 'opportunistic'].includes(arm)) c.guidanceMode = arm;
  return c;
}

function account(sheets, state, site, seed, mode, room) {
  const team = [changed(sheets[0], mode), ...sheets.slice(1)];
  const run = room.encounter(team, state, site, seed, 'untilNight', true);
  const at = (seconds) =>
    run.trace.filter((q) => q[0] < site.now + seconds && q[1] === 'destroy').length;
  return {
    count: 1,
    all: run.final.all,
    lost: run.final.lost,
    equal: run.final.equal,
    tried: run.spent.tried,
    hd: run.spent.hd,
    seconds: run.spent.seconds,
    durationUses: run.trace.filter((q) => q[1] === 'already-guided').length,
    saves: run.trace.filter((q) => q[1] === 'concentration').length,
    broken: run.trace.filter((q) => q[1] === 'concentration' && q[2] === '0' && q[4] < q[3]).length,
    short: run.spent.short,
    magic: run.spent.magic,
    cures: run.spent.cures,
    pool: run.spent.pool,
    guide: run.trace.filter((q) => q[1] === 'guidance' && q[2] === '0').length,
    word: run.trace.filter((q) => q[1] === 'cast' && q[2] === '0' && q[3] === 'Healing Word').length,
    mind: run.trace.filter((q) => q[1] === 'tactical-mind' && q[2] === '0' && q[4]).length,
    early: Number(at(60) === 4),
    five: Number(at(300) === 4),
  };
}

function add(t, r) {
  for (const [k, x] of Object.entries(r)) t[k] = (t[k] ?? 0) + x;
}

export async function inspect(dir, packet, scripts, rowNum, b, rep) {
  const u = async (key) => import(pathToFileURL(scripts + '/lily_' + key + '.mjs').href);
  const game = await u('engagement'),
    room = await u('panel'),
    { toolsOnBody } = await u('dispatch');
  const [prog, co] = JSON.parse(readFileSync(dir + '/engines.json'))[rowNum];
  const engine = await game.native(dir + '/' + prog, dir + '/' + prog + '/' + co);
  const row = packet.rows[rowNum];
  const base = prog === 'named' ? false : true;
  const modes = base
    ? ['active', 'untrained-bonus', 'no-mind']
    : [
        'active',
        'no-guidance',
        'no-word',
        'no-mind',
        'no-origin',
        'no-combination',
        'sustain',
        'cooperate',
        'opportunistic',
      ];
  const totals = Object.fromEntries(modes.map((k) => [k, {}]));
  const before = {};
  const arms = packet.rows.filter((row) => !row[1]);
  const by = new Map(arms.map((row) => [row[0], row]));
  for (const [i, trio] of packet.teams.entries()) {
    const seed = 53000000 + b * 100000 + 1000 * rep + i;
    const team = [row, ...trio.map((k) => by.get(k))].map((r, j) =>
      toolsOnBody(room.choose(r, seed, j), engine),
    );
    if (base) assert.equal(team[0].skill[0], 4);
    else
      assert.ok(
        team[0].freeWord && Object.hasOwn(team[0].access, 'Guidance') && team[0].levels.Fighter === 5,
      );
    if (!base) {
      assert.ok(team.slice(1).every((t) => !Object.hasOwn(t.access, 'Guidance')));
      const profile = engine.actors[team[0].proof];
      assert.equal(profile.save[2], team[0].stat[2] + 3);
      team[0] = { ...team[0], guideSave: profile.save[2] };
    }
    let link = null;
    const v = game.journey(engine, team, seed, 'paired', game.CONDITIONAL, (x) => {
      link = x;
    });
    if (base) {
      const q = game.journey(
        engine,
        [changed(team[0], 'untrained-bonus'), ...team.slice(1)],
        seed,
        'paired',
      );
      add(before, { entered: q.entered, started: q.started, all: q.all });
    }
    add(before, { joined: v.entered, continued: v.started, complete: v.all });
    if (!v.started) continue;
    assert.ok(link);
    for (const mode of modes) {
      const q = account(team, link.hand, link.site, seed, mode, room);
      if (mode === 'active') assert.deepEqual([q.all, q.equal, q.lost], [v.all, v.equal, v.lost]);
      add(totals[mode], q);
    }
  }
  return { subject: row[0], b, rep, totals, before };
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [dir, file, scripts, out, num, pass, beg, end] = process.argv.slice(2);
  const packet = JSON.parse(readFileSync(file)),
    x = [];
  for (let rep = +beg; rep < +end; rep++) x.push(await inspect(dir, packet, scripts, +num, +pass, rep));
  writeFileSync(out, JSON.stringify(x), { flag: 'wx' });
}

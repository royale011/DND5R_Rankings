// Read-only counter-check. Use the exact same selected profiles and enemy
// binding, then deliberately truncate a replay or start below full health.
// These are not additional starts, hero observations or changes to the day.
import { native, visit, CONDITIONAL, clash } from './lily_engagement.mjs';
import { choose } from './lily_panel.mjs';
import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';

export function replay(engine, group, seed, mode) {
  let first = null,
    incoming = 0;
  const testEngine = {
    ...engine,
    battle: (day, enemies, settings) => {
      if (mode === 'critical') for (const actor of day.party) actor.hp = 1;
      const prior = settings.phase;
      const who = settings.tower.attack.bind(settings.tower);
      settings.tower.attack = (...args) => {
        incoming++;
        return who(...args);
      };
      settings.phase = (t, i, r, f) => {
        prior(t, i, r, f);
        if (r === 2 && first === null) first = enemies.filter((e) => e.hp > 0).length;
      };
      return engine.battle(day, enemies, settings);
    },
  };
  const out = clash(testEngine, group, seed, 'paired');
  const current = out.q.foes.filter((e) => e.hp > 0 && !(e.tag === 'kitchen' && out.frame.departed));
  const alive = out.day.party.some((a) => a.hp > 0);
  assert.equal(out.local, alive && !current.length);
  assert.equal(out.q.won, out.local && !out.frame.departed);
  if (out.frame.departed) assert.ok(out.q.foes[1].hp > 0);
  return { incoming, ongoing: !!first, local: out.local, won: out.q.won, rounds: out.q.turns, alive };
}

export async function audit(extra, profiles) {
  const engine = await native(extra + '/native');
  const packet = JSON.parse(readFileSync(profiles));
  const selection = new Map(packet.rows.filter((p) => !p[1]).map((p) => [p[0], p]));
  let seen = 0,
    danger = 0,
    ended = 0,
    local = 0,
    wiped = 0,
    attacks = 0,
    longest = 0;
  const rounds = {};
  for (const batch of [1, 2])
    for (const [ix, trio] of packet.teams.entries()) {
      const seed = 51238000 + batch * 1000 + ix;
      for (const who of engine.names) {
        const group = [who, ...trio].map((n, k) => choose(selection.get(n), seed, k));
        if (!visit(group, seed, { ...CONDITIONAL, inventory: engine.tools }).entered) continue;
        const a = replay(engine, group, seed, 'observed');
        seen++;
        danger += Number(a.ongoing);
        ended += Number(a.won);
        local += Number(a.local);
        attacks += a.incoming;
        longest = Math.max(longest, a.rounds);
        rounds[a.rounds] = (rounds[a.rounds] ?? 0) + 1;
        const b = replay(engine, group, seed, 'critical');
        wiped += Number(!b.alive);
      }
    }
  assert.equal(seen, 4853);
  assert.equal(ended, 2966);
  assert.equal(local, seen);
  assert.ok(danger > 0 && wiped > 0 && attacks > 0 && longest <= 16);
  return { seen, danger, ended, local, wiped, attacks, longest, rounds };
}
const [root, profiles] = process.argv.slice(2);
console.log(await audit(root, profiles));

// T13 only. An ally can hit a locked door if noise, frontage and remaining actions permit.
// Separate material assumptions are alternate scenarios, never a choice after the attack.
import assert from 'node:assert/strict';
import { face } from './outpost_gate.mjs';
import { RefreshWindow } from './refresh_window.mjs';

// In the conditional morning only, T9 is still available for one uninterrupted
// hour and the party has verified that the next visit is not time-limited.
export function morning(session, window, basis) {
  const [reported] = session.forecast.known;
  assert.ok(Number.isInteger(reported) && reported >= 1 && reported <= 20);
  return window.attempt(
    session,
    {
      ...basis,
      source: 'ValdaPlayerPack/It Happened Like This',
      renewsOnShort: true,
      wantsNew: reported >= 7 && reported <= 14,
    },
    (kind) => session.pause(kind),
  );
}

export const plans = {
  checks: { start: 0, spaces: 0 },
  alone: { start: 1, spaces: 1 },
  pair: { start: 1, spaces: 2 },
  switch: { start: 2, spaces: 2 },
  trained: { start: 2, spaces: 2, needExtra: true },
  narrow: { start: 2, spaces: 1 },
  wood: { start: 2, spaces: 2, noPiercing: true },
};
export function prepareDoor(policy, actors, arms, cover) {
  assert.ok(Object.hasOwn(plans, policy) && typeof cover === 'boolean');
  const { start, spaces, noPiercing } = plans[policy];
  const team = [];
  if (cover && spaces) {
    for (const a of actors) {
      if (a.hp <= 0) continue;
      const entries = Object.entries(a.card.levels);
      assert.ok(entries.length === 1 && entries[0][1] === 5);
      const [name] = entries[0],
        item = arms[name];
      assert.ok(item);
      if (noPiercing && item.type === 'P') continue;
      const mod = a.card.stat[item.ability];
      assert.ok(Number.isInteger(mod) && (item.name !== 'Greataxe' || mod >= 2));
      // Only visible kit, trained ability and available attacks, no AC, HP or hidden roll.
      const estimate = (item.sides + 1 + 2 * mod) * item.count;
      team.push({ ...item, mod, estimate, id: a.id });
    }
  }
  if (plans[policy].needExtra && !team.some((a) => a.count > 1)) team.length = 0;
  team.sort((a, b) => b.estimate - a.estimate || b.mod - a.mod || Number(a.id) - Number(b.id));
  return {
    start,
    crew: team.slice(0, spaces),
    hp: 18,
    rounds: 0,
    blows: 0,
    hits: 0,
    critical: 0,
    substituted: 0,
    own: 0,
  };
}
export function attackDoor(session, door, round, seed, draw = face) {
  assert.ok(door.hp > 0 && Number.isInteger(round) && round >= 1 && round <= 3);
  if (!door.crew.length || round < door.start) return null;
  assert.equal(round, door.start + door.rounds);
  door.rounds++;
  for (const a of door.crew) {
    for (let j = 0; j < a.count; j++) {
      const roll = (size, k) => draw(seed, size, 'T13-weapon', a.id, round, j, k);
      // During this unopposed interval, allow at most one Portent per six seconds.
      const actor = session.present[0];
      const info = {
        at: session.now,
        tag: 'T13-strike',
        id: a.id,
        canSee: true,
        ready: !!actor && actor.hp > 0,
      };
      const use = session.forecast.declare(info);
      door.substituted += Number(use !== null);
      door.blows++;
      door.own += Number(a.id === '0');
      const die = use ?? roll(20, 0);
      if (die === 1 || (die !== 20 && die + a.mod + 3 < 15)) {
        if (use !== null) session.forecast.failed(info.tag, info.id, info.at);
        continue;
      }
      door.hits++;
      door.critical += Number(die === 20);
      const injury = roll(a.sides, 1) + (die === 20 ? roll(a.sides, 2) : 0) + a.mod;
      door.hp = Math.max(0, door.hp - Math.max(0, injury));
      if (door.hp === 0) return true;
    }
  }
  return false;
}

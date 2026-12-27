// A named post keeps the equipment required by the adventure.
// No knowledge of future turns, other locations, or referee goals is used.
import assert from 'node:assert/strict';

export function arm(guard, kind) {
  const modern = kind !== 'MM';
  const explicit = guard.archer || ['east-runner', 'cutter'].includes(guard.role);
  const captain = guard.id === 'Yarrack';
  const giant = guard.id === 'Great Ulfe';
  const tough = modern && !captain && !giant;
  const ordinary = tough && !explicit && kind !== 'kit';
  guard.load = {
    tough,
    dark: !modern || kind === 'night' || giant ? 60 : 0,
    melee: ordinary ? 'Mace' : 'Greataxe',
    ranged: guard.archer ? 'Longbow' : ordinary ? 'Heavy Crossbow' :
      captain && modern && kind !== 'kit' ? null : 'Javelin',
  };
  if (ordinary) {
    guard.weapon = 'Mace';
    guard.ammo = {arrows: 0, bolts: 20, javelins: 0};
  } else if (!guard.load.ranged) {
    guard.ammo.javelins = 0;
  }
}

export function weaponFor(guard, opportunity, melee) {
  if (opportunity) {
    return ['Mace', 'Greataxe', 'Javelin'].includes(guard.weapon)
      ? guard.weapon : 'Unarmed Strike';
  }
  return melee ? guard.load.melee : guard.load.ranged;
}

export function usable(guard, name, melee) {
  if (!name) return null;
  const str = guard.e.m.save[0];
  const meleeOnly = {max: 5, near: 5, ammo: null, bonus: str + 2, flat: str};
  const table = {
    'Longbow': {max: 600, near: 150, die: 8, ammo: 'arrows', bonus: 3, flat: 1},
    'Heavy Crossbow': {max: 400, near: 100, die: 10, ammo: 'bolts', bonus: 3, flat: 1},
    'Mace': {...meleeOnly, die: 6},
    'Greataxe': {...meleeOnly, die: 12},
    'Javelin': melee ? {...meleeOnly, die: 6} :
      {...meleeOnly, max: 120, near: 30, die: 6, ammo: 'javelins'},
    'Unarmed Strike': {...meleeOnly, die: 0, flat: str + 1},
  };
  assert.ok(Object.hasOwn(table, name));
  return table[name];
}

export function pack(guard, allies, target, distance, bridge) {
  if (!guard.load.tough) return false;
  return allies.some(other => other !== guard && other.e.hp > 0 &&
    !other.e.stopped && !other.e.sealed && !bridge.state(other) &&
    ['ramp', 'fort', 'bridge', 'east', 'cave5'].includes(other.zone) &&
    distance(other.point, target) <= 5 + 1e-8);
}

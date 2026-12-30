/* Rules shared by the two entry points of the revised adventure experiment.
   A turn owns its riders. An additional attack or action does not start a turn. */
export function level(p, cls) {
  return p.named ? p.named.class_levels[cls] ?? 0 : p.cls === cls ? p.level : 0;
}

function has(p, cls, subclass) {
  return level(p, cls) >= 3 && (p.named ? p.named.subclass[cls] : p.short) === subclass;
}

export function begin(a) {
  a.careerTurn = {sneak: false, freeDie: false, slayer: false, aiming: false, nick: false,
    missed: new Set(), prior: a.careerTurn?.missed ?? new Set()};
}

// Enemy instances are distinct even when the stat block and name match.
export function studied(a, enemy) {
  if (!a.careerTurn || level(a.p, 'Fighter') < 13 || enemy.m.type === 'object') return false;
  const same = a.careerTurn.missed.delete(enemy);
  return a.careerTurn.prior.delete(enemy) || same;
}

export function miss(a, enemy) {
  if (a.careerTurn && level(a.p, 'Fighter') >= 13 && enemy.m.type !== 'object') {
    a.careerTurn.missed.add(enemy);
  }
}

export function canUseMind(a) {
  return a.wind > 0 && level(a.p, 'Fighter') >= 2;
}

export function canDash(p) {
  return level(p, 'Monk') >= 2 || level(p, 'Rogue') >= 2;
}

export function maneuver(a) {
  if (!has(a.p, 'Fighter', 'Battle Master')) return 0;
  const n = level(a.p, 'Fighter');
  if (n >= 15 && a.careerTurn && !a.careerTurn.freeDie) {
    a.careerTurn.freeDie = true;
    return 8;
  }
  if (!a.maneuver) return 0;
  a.maneuver--;
  return n >= 18 ? 12 : n >= 10 ? 10 : 8;
}

export function heavy(p, weapon, target, extra) {
  if (target.type === 'object' || !p.named?.features.includes('Great Weapon Master')) return 0;
  // Only the Attack action, including Surge and Haste. A single bonus swing
  // or an attack as part of casting True Strike does not grant this bonus.
  if (extra && extra !== true && extra !== 'haste') return 0;
  return ['Greatsword', 'Longbow'].includes(weapon?.name) ? p.pb : 0;
}

export function markedDie(a, enemy) {
  const ranger = level(a.p, 'Ranger');
  return ranger && a.con === "Hunter's Mark" && a.mark === enemy && enemy.m.type !== 'object'
    ? (ranger >= 20 ? 10 : 6) : 0;
}

export function slayer(a, enemy, weapon) {
  if (!has(a.p, 'Ranger', 'Hunter') || a.careerTurn?.slayer || enemy.m.type === 'object'
      || enemy.hp >= enemy.m.hp || weapon?.unarmed) return false;
  // The legacy single-class Hunter preset uses Colossus Slayer. A named
  // Hunter must explicitly have picked it in the prepared character.
  if (a.p.named && (!weapon || a.p.named.prey !== 'Colossus Slayer')) return false;
  if (!a.careerTurn) begin(a);
  a.careerTurn.slayer = true;
  return true;
}

const finesseOrRanged = new Set(['Dagger','Rapier','Scimitar','Shortsword','Dart','Shortbow',
  'Longbow','Light Crossbow','Hand Crossbow','Heavy Crossbow','Pistol','Musket','Sling','Whip']);

export function sneak(a, enemy, weapon, ally, edge) {
  const n = level(a.p, 'Rogue');
  if (!n || a.careerTurn?.sneak || enemy.m.type === 'object' || edge < 0 || (!edge && !ally)) return 0;
  if (a.p.named && !finesseOrRanged.has(weapon?.name)) return 0;
  if (!a.careerTurn) begin(a);
  a.careerTurn.sneak = true;
  return Math.ceil(n / 2);
}

// The study records a weapon purchase before play. Shared/tactical items
// are never imported as extra permanent equipment through this entry point.
export function arrow(a, weapon) {
  if (weapon?.name !== 'Longbow' || a.arrows === undefined) return true;
  if (!a.arrows) return false;
  a.arrows--;
  a.w?.sceneCount?.('career/arrow');
  return true;
}

export function nick(a, weapon, extra) {
  const blade = a.p.named?.offhand;
  if (extra || a.hp <= 0 || a.careerTurn.nick || !blade) return false;
  if (weapon?.name !== 'Shortsword' || blade.name !== 'Scimitar' || blade.mastery !== 'Nick' ||
      a.p.named.style !== 'Two-Weapon Fighting') return false;
  a.careerTurn.nick = true;
  a.w?.sceneCount?.('career/nick');
  return true;
}

// No AC, incoming rolls or quest value enter a weapon choice. Keep the archer
// at range when possible. The melee styles can actually use their paid blade.
export function closeIfPossible(a, close) {
  if (!a.p.named?.style) return close;
  return close || a.arrows === 0 || a.p.named.style !== 'Archery';
}

// Sensitivity only: the host of the experiment explicitly offers a minute
// and access to the battlefield. A rest or a new encounter never creates arrows.
export function retrieve(day, initial, cleared, pursuit) {
  if (!cleared || pursuit) return;
  let wait = false;
  for (const [i, before] of initial) {
    const a = day.party[i];
    if (!a.p.named?.recoverArrows || a.dead || a.hp <= 0 || before === undefined) continue;
    const gain = Math.floor((before - a.arrows) / 2);
    if (gain <= 0) continue;
    if (!wait) {
      day.tick();
      day.hours += 1/60;
      day.w.sceneCount?.('career/minutes');
      wait = true;
    }
    a.arrows += gain;
    day.w.sceneCount?.('career/recovered',gain);
  }
}

// An initiative turn can belong to a foe or a companion. Do not call
// Actor.round on bystanders: their actions and reactions are still spent.
export function initiative(party, ongoing=true) {
  for(const actor of party) {
    actor.battleTurn=ongoing;
    actor.slotTurn=false;
    const turn=actor.careerTurn;
    if(turn) {
      turn.sneak=false;
      turn.freeDie=false;
      turn.slayer=false;
    }
  }
}

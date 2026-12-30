// Local XPHB service rules. The study owns geometry, turns, payments and rest
// receipts; this module does not manufacture action or preparation windows.
export const TURN = 6;
export const PRAYER = 'Prayer of Healing';
export const PRAYER_SECONDS = 600;
export const PRAYER_RANGE = 30;
export const INVISIBILITY = 'Invisibility';
export const GREATER = 'Greater Invisibility';
const HOUR = 3600;
const durations = {[INVISIBILITY]: HOUR, [GREATER]: 60, 'Wall of Force': 600};
export const incapacitated = a => a.dead || a.hp <= 0 || a.incapacitated || a.special?.incapacitated;

export function concentrationOf(actor) {
  let effect = null;
  const end = () => { effect = null; actor.con = ''; };
  function current(now) {
    if (incapacitated(actor)) end();
    if (effect && actor.con !== effect.spell) effect = null;
    if (effect && now >= effect.until) end();
    return effect;
  }
  return {
    start(spell) { end(); actor.con = spell; },
    finish(spell, target, now) {
      if (!durations[spell] || actor.con !== spell || incapacitated(actor)) throw Error('missing cast concentration');
      effect = {spell, target, until: now + durations[spell]};
      return effect.until;
    },
    maintains(spell) { return !incapacitated(actor) && actor.con === spell; },
    barrier(now) { return current(now)?.spell === 'Wall of Force'; },
    invisible(id, now) {
      const e = current(now);
      return !!e && e.target === id && (e.spell === INVISIBILITY || e.spell === GREATER);
    },
    targetActed(id, now, kind) {
      const e = current(now);
      if (e?.spell === INVISIBILITY && e.target === id && ['attack-roll', 'damage-dealt', 'cast'].includes(kind)) end();
    },
    expire: current,
    end,
  };
}

// Times refer to the recipient, not the caster or available slots. Keep the
// last use visible even after the recipient's Long Rest reopens eligibility.
export function prayerHistory(initial, now) {
  const rows = new Map(Object.entries(initial).map(([id, row]) => {
    const {lastLongRestFinished, lastAffectedAt} = row;
    if (![lastLongRestFinished, lastAffectedAt].every(t => t === null || (Number.isSafeInteger(t) && t <= now()))) {
      throw Error(`explicit Prayer and long-rest history required for ${id}`);
    }
    return [id, {...row}];
  }));
  function record(id) {
    const row = rows.get(id);
    if (!row) throw Error(`no Prayer history for ${id}`);
    return row;
  }
  function read(id) {
    const row = record(id);
    return {...row, eligible: row.lastAffectedAt === null ||
      (row.lastLongRestFinished !== null && row.lastLongRestFinished > row.lastAffectedAt)};
  }
  return {
    read,
    affected(id) {
      if (!read(id).eligible) throw Error('Prayer recipient already affected');
      record(id).lastAffectedAt = now();
    },
    // Called only at application of a real recipient rest receipt.
    observeRest(event) {
      if (event.kind === 'long-rest' && event.completed === true && event.at === now()) {
        record(event.actorId).lastLongRestFinished = event.at;
      }
    },
  };
}

// Grant short-rest benefits, not a physical period or a preparation window.
// Actor.rest(false) also advances owner turns, drops concentration, and makes
// its own HD/slot choices. Don't import those side effects into the spell.
export function prayerBenefit(actor, rank, dice, healAmount) {
  const {cls, level} = actor.p;
  if (!['Rogue', 'Bard', 'Cleric', 'Paladin'].includes(cls) || actor.dead || !Number.isInteger(rank) || rank < 2 || rank > 9) {
    throw Error('unreviewed Prayer recipient or rank');
  }
  const snapshot = () => ({hp: actor.hp, maxHp: actor.p.hp, hitDice: actor.hd,
    channel: actor.channel, inspiration: actor.inspire});
  const before = snapshot();
  if ((cls === 'Cleric' && level >= 2) || (cls === 'Paladin' && level >= 3)) {
    actor.channel = Math.min(actor.tab['Channel Divinity'], actor.channel + 1);
  }
  if (cls === 'Bard' && level >= 5) actor.inspire = Math.max(1, actor.p.stat[5]);
  const rolls = Array.from({length: rank}, () => dice.die(8)); // 2d8 at second level, no ability modifier
  const hpRegained = healAmount(actor, rolls.reduce((sum, die) => sum + die, 0));
  // Fixture policy: after spell healing, spend at most one HD if still hurt.
  let hitDie = null;
  if (actor.hp < actor.p.hp && actor.hd > 0) {
    const faces = actor.p.hitDieFaces || (cls === 'Paladin' ? 10 : 8);
    const roll = dice.die(faces), modifier = actor.p.stat[2];
    actor.hd--;
    hitDie = {faces, roll, modifier, hpRegained: healAmount(actor, Math.max(1, roll + modifier))};
  }
  return {before, after: snapshot(), rolls, hpRegained, hitDie};
}

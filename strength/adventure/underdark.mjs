// This is a capability window, not a decision made with the final score in hand.
// The controller supplies distances and visible facts from one audited world.
// A concrete turn still has to spend the quoted resources and resolve reactions.
import { newSource } from "./irradiance.mjs";

function check(ok) {
  if (!ok) throw new Error("unbound publication state");
}
function active(card, kind, min) {
  check(
    Number.isSafeInteger(card.level) && card.level >= 1 && card.level <= 20,
  );
  return card.source === newSource && card.path === kind && card.level >= min;
}
function inside(feet, limit) {
  check(Number.isFinite(feet) && feet >= 0);
  return feet <= limit;
}
function domain(card, level) {
  return (
    active(card, "Freedom", level) ||
    active(card, "Theurgy/Freedom", { 3: 3, 6: 10, 17: 14 }[level])
  );
}
export function freedomSave(card, save) {
  if (!domain(card, 6)) return save;
  check(Number.isSafeInteger(save.dex) && typeof save.trained === "boolean");
  if (save.trained) return { ...save, chooseOther: true };
  return {
    ...save,
    trained: true,
    dex: save.dex + 2 + Math.floor((card.level - 1) / 4),
  };
}

export function invokeLiberty(card, allies) {
  if (
    !domain(card, 3) ||
    !card.main ||
    card.incapacitated ||
    !card.symbol ||
    !(card.channel > 0)
  )
    return null;
  const allowed = new Set(["charmed", "frightened", "grappled", "restrained"]);
  if (card.level >= 9)
    for (const k of ["paralyzed", "petrified", "stunned"]) allowed.add(k);
  const seen = new Set(),
    effects = [];
  for (const ally of allies) {
    check(ally.id && !seen.has(ally.id));
    seen.add(ally.id);
    if (!ally.eligible || !inside(ally.feet, 30) || !ally.remove) continue;
    check(allowed.has(ally.remove) && ally.conditions.includes(ally.remove));
    // Ending one condition does not certify that an ally can move or that
    // the intended path is safe. The ally elects whether to spend a reaction.
    effects.push({
      id: ally.id,
      remove: ally.remove,
      offerReaction:
        !!ally.reaction && !!ally.canActAfter && ally.speedAfter > 0,
    });
  }
  if (!effects.length) return null;
  return {
    after: { ...card, main: false, channel: card.channel - 1 },
    effects,
  };
}
export function freeStep(card, cast) {
  if (
    !domain(card, 6) ||
    !card.bonus ||
    !card.ready ||
    card.incapacitated ||
    !cast.legal ||
    cast.level !== 0
  )
    return null;
  check(
    typeof cast.name === "string" &&
      cast.name &&
      Number.isFinite(card.speed) &&
      card.speed >= 0,
  );
  return {
    after: { ...card, bonus: false, ready: false },
    cantrip: cast.name,
    budget: card.speed,
    opportunityAttacks: false,
  };
}
export function word(card, allies) {
  if (
    !domain(card, 17) ||
    !card.main ||
    !card.wordReady ||
    card.incapacitated ||
    !card.legalCast
  )
    return null;
  const targets = allies
    .filter((a) => a.eligible && inside(a.feet, 30))
    .map((t) => t.id);
  check(new Set(targets).size === targets.length);
  return {
    after: { ...card, main: false, wordReady: false },
    spell: "Freedom of Movement",
    targets,
    speedIncrease: 30,
    seconds: 3600,
  };
}
export function furiousLight(card, event) {
  if (!active(card, "Irradiance", 3) || !card.raging) return null;
  const radius = card.level >= 14 ? 30 : 20;
  const lit = inside(event.feet, radius) && event.inLight;
  const mark = !!(event.reckless && event.hit);
  return {
    resist: "radiant",
    radius,
    marked: mark,
    markUntil: mark ? "end-next-owner-turn" : null,
    suppressInvisible: mark || !!(lit && event.enemy && card.level >= 6),
    dispelDarkness: !!(lit && card.level >= 6 && event.magicalDarkness),
    attackerAdvantage: !!(mark && event.attackerSees),
  };
}
export function consume(card, hit, faces) {
  if (
    !active(card, "Irradiance", 14) ||
    !card.raging ||
    !hit.hit ||
    !hit.strength ||
    hit.paidThisTurn
  )
    return null;
  const limit = card.level < 16 ? 3 : 4;
  if (!faces.length || faces.length > limit || faces.length > card.hitDice)
    return null;
  check(
    Number.isSafeInteger(card.hitDice) &&
      faces.every((n) => Number.isSafeInteger(n) && n >= 1 && n <= 12),
  );
  return {
    after: { ...card, hitDice: card.hitDice - faces.length },
    paidThisTurn: true,
    type: "radiant",
    amount: faces.reduce((a, b) => a + b, 0),
  };
}
export function sporeReach(card, spell) {
  if (spell.range !== "touch" || !active(card, "Spores", 3)) return spell.range;
  return card.level >= 10 ? 20 : 10;
}
export function sporeHeal(card, event, patient) {
  if (
    !active(card, "Spores", 6) ||
    !event.justDied ||
    event.construct ||
    !event.corpse ||
    !["small", "medium"].includes(event.size) ||
    !inside(event.feet, 30) ||
    !(card.uses > 0) ||
    !(
      patient.self ||
      (patient.visible && inside(patient.feetFromCorpse, 30))
    ) ||
    patient.dead ||
    !patient.canHeal
  )
    return null;
  check(
    Number.isSafeInteger(card.uses) &&
      card.uses <= Math.max(1, card.wisdom) &&
      patient.hp >= 0 &&
      patient.hp <= patient.max,
  );
  return {
    after: { ...card, uses: card.uses - 1 },
    corpseDestroyed: true,
    patient: patient.id,
    hp: Math.min(patient.max, patient.hp + 4 * card.level),
  };
}
export function sporeHit(card, trigger) {
  if (
    !active(card, "Spores", 3) ||
    !card.awake ||
    card.incapacitated ||
    !trigger.visible ||
    !card.reaction ||
    !["entered", "started"].includes(trigger.kind) ||
    !inside(trigger.feet, card.level >= 10 ? 20 : 10)
  )
    return null;
  const faces =
    card.level >= 14 ? 10 : card.level >= 10 ? 8 : card.level >= 6 ? 6 : 4;
  return {
    after: { ...card, reaction: false },
    target: trigger.id,
    save: "con",
    dice: [2, faces],
    type: "necrotic",
    blindIfDamaged: card.level >= 10,
    until: "end-target-next-turn",
  };
}

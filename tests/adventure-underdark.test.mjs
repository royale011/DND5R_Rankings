import assert from "node:assert/strict";
import {
  oldSource,
  newSource,
  invigorate,
  empoweredStrike,
  adept,
  explosive,
} from "../strength/adventure/irradiance.mjs";
import {
  freedomSave,
  invokeLiberty,
  word,
  freeStep,
  furiousLight,
  consume,
  sporeReach,
  sporeHeal,
  sporeHit,
} from "../strength/adventure/underdark.mjs";
const w = {
  level: 9,
  printing: newSource,
  bonus: true,
  uses: 4,
  intelligence: 5,
  hitDice: 9,
  spend: 2,
  dc: 17,
  reaction: true,
};
const friend = { feet: 30, willing: true, visible: true, temp: 0 };
const die = () => 4;
const current = invigorate(w, friend, die),
  earlier = invigorate({ ...w, printing: oldSource }, friend, die);
assert.deepEqual(
  [current.temp, current.after.uses, current.after.hitDice],
  [17, 3, 9],
);
assert.deepEqual(
  [earlier.temp, earlier.strengthChecks, earlier.after.hitDice],
  [13, true, 7],
);
for (const change of [{ feet: 31 }, { willing: false }, { visible: false }]) {
  assert.equal(invigorate(w, { ...friend, ...change }, assert.fail), null);
}
assert.equal(invigorate({ ...w, uses: 0 }, friend, assert.fail), null);
assert.equal(invigorate(current.after, friend, assert.fail), null);
assert.equal(invigorate(w, { ...friend, temp: 30 }, die).accepted, false);
const hit = {
  sameGrant: true,
  temp: 4,
  hit: true,
  strength: true,
  usedThisTurn: false,
};
assert.equal(empoweredStrike(current, hit), 5);
for (const change of [
  { temp: 0 },
  { sameGrant: false },
  { strength: false },
  { hit: false },
  { usedThisTurn: true },
]) {
  assert.equal(empoweredStrike(current, { ...hit, ...change }), 0);
}
const event = {
  before: 4,
  after: 0,
  seen: true,
  feet: 60,
  area: [
    { id: "ally", inArea: true, feet: 10, saved: false },
    { id: "enemy", inArea: true, feet: 10, saved: true },
    { id: "beyond", feet: 15, inArea: false },
  ],
};
const burst = explosive(w, event, die);
assert.deepEqual(
  burst.hits.map((h) => h.beforeResistance),
  [16, 0],
);
assert.equal(
  explosive({ ...burst.after, reaction: true }, event, assert.fail),
  null,
);
assert.equal(explosive(w, { ...event, seen: false }, assert.fail), null);
assert.equal(explosive(w, { ...event, after: 1 }, assert.fail), null);
assert.equal(explosive({ ...w, level: 5 }, event, assert.fail), null);
assert.throws(() =>
  explosive(w, { ...event, area: [event.area[0], event.area[0]] }, die),
);
const spell = {
  spell: true,
  type: "poison",
  convert: true,
  level: 10,
  printing: newSource,
};
assert.deepEqual(adept(spell), { type: "radiant", ignoreResistance: true });
assert.equal(adept({ ...spell, printing: oldSource }).type, "poison");
assert.equal(adept({ ...spell, type: "force" }).type, "force");

const cleric = {
  level: 7,
  path: "Freedom",
  source: newSource,
  channel: 1,
  main: true,
  symbol: true,
  bonus: true,
  ready: true,
  speed: 30,
};
const map = { ...cleric, path: "Theurgy/Freedom" };
const s = { trained: false, dex: 2 };
assert.equal(freedomSave(cleric, s).dex, 5);
assert.equal(freedomSave(map, s).dex, 2);
assert.equal(freedomSave({ ...map, level: 10 }, s).dex, 6);
assert.equal(freedomSave(cleric, { trained: true, dex: 5 }).chooseOther, true);
const ally = {
  id: "A",
  eligible: true,
  feet: 30,
  conditions: ["charmed", "paralyzed"],
  remove: "charmed",
  reaction: true,
  canActAfter: false,
  speedAfter: 0,
};
const quote = invokeLiberty(cleric, [ally]);
assert.equal(quote.effects[0].offerReaction, false);
assert.equal(invokeLiberty(quote.after, [ally]), null);
assert.throws(() => invokeLiberty(map, [{ ...ally, remove: "paralyzed" }]));
assert.equal(
  invokeLiberty({ ...map, level: 9 }, [{ ...ally, remove: "paralyzed" }])
    .effects.length,
  1,
);
assert.equal(invokeLiberty(cleric, [{ ...ally, feet: 35 }]), null);
const cantrip = { name: "Guidance", level: 0, legal: true };
assert.equal(freeStep(map, cantrip), null);
const step = freeStep(cleric, cantrip);
assert.equal(step.budget, 30);
assert.equal(freeStep({ ...step.after, bonus: true }, cantrip), null);
assert.equal(freeStep(cleric, { ...cantrip, level: 1 }), null);
assert.equal(
  word({ ...cleric, level: 14, wordReady: true, legalCast: true }, [ally]),
  null,
);
assert.deepEqual(
  word({ ...map, level: 14, wordReady: true, legalCast: true }, [ally]).targets,
  ["A"],
);

const barb = { source: newSource, path: "Irradiance", level: 6, raging: true };
const light = { feet: 20, enemy: true, inLight: true, magicalDarkness: true };
assert(furiousLight(barb, light).suppressInvisible);
assert(!furiousLight({ ...barb, level: 5 }, light).suppressInvisible);
assert(!furiousLight(barb, { ...light, feet: 25 }).dispelDarkness);
assert.equal(furiousLight({ ...barb, raging: false }, light), null);
assert(
  !furiousLight(barb, {
    ...light,
    hit: true,
    reckless: true,
    attackerSees: false,
  }).attackerAdvantage,
);
assert.equal(
  consume({ ...barb, level: 14, hitDice: 3 }, hit, [1, 2, 3]).amount,
  6,
);
assert.equal(consume({ ...barb, level: 16, hitDice: 1 }, hit, [2, 2]), null);

const druid = {
  source: newSource,
  path: "Spores",
  level: 7,
  uses: 2,
  wisdom: 3,
  reaction: true,
  awake: true,
};
assert.equal(sporeReach(druid, { range: "touch" }), 10);
assert.equal(sporeReach({ ...druid, level: 10 }, { range: "touch" }), 20);
assert.equal(sporeReach(druid, { range: "self" }), "self");
const casualty = {
  justDied: true,
  corpse: true,
  size: "medium",
  construct: false,
  feet: 30,
};
const patient = {
  id: "P",
  hp: 0,
  max: 48,
  feetFromCorpse: 30,
  visible: true,
  canHeal: true,
};
assert.equal(sporeHeal(druid, casualty, patient).hp, 28);
assert.equal(sporeHeal(druid, { ...casualty, construct: true }, patient), null);
assert.equal(sporeHeal(druid, { ...casualty, justDied: false }, patient), null);
assert.equal(sporeHeal(druid, casualty, { ...patient, dead: true }), null);
const trigger = { id: "enemy", visible: true, feet: 10, kind: "started" };
assert.equal(sporeHit({ ...druid, awake: false }, trigger), null);
assert.deepEqual(sporeHit(druid, trigger).dice, [2, 6]);
assert.equal(sporeHit(sporeHit(druid, trigger).after, trigger), null);
assert.equal(sporeHit({ ...druid, level: 11 }, trigger).blindIfDamaged, true);

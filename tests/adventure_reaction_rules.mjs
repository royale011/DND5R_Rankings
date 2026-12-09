// Executed by test_adventure_reaction_rules.py against disposable imports of
// the exact generated modules. No dice, hit, damage or reaction method is mocked.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';

const [packet, originalPath, derivedPath] = process.argv.slice(2);
const {world, profiles} = JSON.parse(readFileSync(packet, 'utf8'));
world.window = world.cards.map(c => c.briefing === '可过夜准备' ? 3 : c.briefing === '事前简报' ? 1 : 0);
world.clericSet = new Set(world.clericList);
const dayIndex = world.window.indexOf(0);
assert.notEqual(dayIndex, -1);
const certified = {uncannyDodgeVisibility: true}; // authority seam for this source probe only
const sight = uncannyDodgeVisibility => ({uncannyDodgeVisibility});
const unexpected = sight(() => assert.fail('visibility queried on an ineligible hit'));

async function engine(path) {
  const url = pathToFileURL(path);
  const {enemy, hostileTurn, reaction} = await import(url);
  const {Day} = await import(new URL('./actions.mjs', url));
  const {Actor, Dice, prepareProfiles} = await import(new URL('./actors.mjs', url));
  return (key, seed = 1) => {
    const raw = profiles[key];
    assert.equal(raw.cls + raw.level, key);
    assert.equal(raw.short, '');
    assert.ok(!raw.named && !raw.publication);
    const ps = prepareProfiles(Array.from({length: 4}, () => structuredClone(raw)), world);
    const day = new Day(world, ps, raw.level, dayIndex, 0, 'ordinary', seed);
    const a = day.party[0];
    assert.ok(a instanceof Actor && a.p === ps[0]);
    assert.equal(a.hp, raw.hp);
    assert.equal(a.react, true);
    return {day, a, dice: new Dice(seed), enemy: n => enemy(day, n), hostileTurn, reaction};
  };
}
const original = await engine(originalPath), derived = await engine(derivedPath);
const results = [];

function strike(ctx, name, face, raw, damage, react, opt = certified, e = ctx.enemy(name)) {
  const {day, a, dice, hostileTurn} = ctx;
  const {hp, bonus, spent} = a, slots = [...a.slots];
  assert.strictEqual(e.m, world.monsters[name]);
  assert.equal(e.m.swings, 1);
  // Read an independent native dice stream. It never supplies rolls to Day.
  dice.uniform(); // choose the only target
  assert.equal(dice.die(20), face);
  if (raw === 0) assert.ok(face !== 20 && face + e.m.hit < a.p.ac);
  else {
    assert.ok(face === 20 || face > 1 && face + e.m.hit >= a.p.ac);
    const [[n, sides, flat]] = e.m.dice;
    assert.equal(dice.sum(face === 20 ? 2*n : n, sides) + flat, raw);
  }
  hostileTurn(day, e, [0], 1, opt);
  assert.strictEqual(day.currentAttacker, e);
  assert.strictEqual(day.party[0], a);
  assert.equal(day.r.x, dice.x, `${name}: native attack stream advancement`);
  assert.equal(a.hp, hp - damage, `${name}: native HP loss`);
  assert.equal(a.react, react, `${name}: native reaction balance`);
  assert.deepEqual([a.bonus, a.spent, a.slots], [bonus, spent, slots], 'no extra payments');
  return {d20: face, raw, hpLoss: hp - a.hp, reactionAvailable: a.react};
}

for (const [edition, make] of [['original', original], ['derived', derived]]) {
  const fixed = edition === 'derived';
  // Guard's ordinary one-handed spear; Avarice's printed ranged Fire Bolt.
  strike(make('Rogue4'), 'Guard', 14, 5, 5, true, unexpected);
  strike(make('Rogue4'), 'Avarice', 14, 13, 13, true, unexpected);
  const spear = strike(make('Rogue5'), 'Guard', 14, 5, 2, false);
  const bolt = strike(make('Rogue5'), 'Avarice', 14, 13, fixed ? 6 : 13, !fixed);
  const crit = strike(make('Rogue5', 17), 'Avarice', 20, 29, fixed ? 14 : 29, !fixed);
  strike(make('Rogue5', 3), 'Avarice', 2, 0, 0, true, unexpected);

  // Native hostileTurn uses the Mage's first-turn Fireball save, not an attack.
  const save = make('Rogue5', 5);
  save.dice.uniform();
  assert.equal(save.dice.sum(8, 6), 32);
  const d20 = save.dice.die(20);
  assert.equal(d20, 4);
  assert.ok(d20 + save.a.p.save[1] < 14);
  const mage = save.enemy('Mage');
  save.hostileTurn(save.day, mage, [0], 1, unexpected);
  assert.equal(mage.blast, true);
  assert.equal(save.day.r.x, save.dice.x);
  assert.equal(save.a.hp, 6);
  assert.equal(save.a.react, true);
  results.push({edition, spear, bolt, crit, fireball: {saveD20: d20, hpLoss: 32, reactionAvailable: true}});

  // Neither the Monk's physical defense nor Barbarian Rage uses the new gate.
  strike(make('Monk5'), 'Guard', 14, 5, 0, false, unexpected);
  strike(make('Monk5'), 'Avarice', 14, 13, 13, true, unexpected);
  for (const [enemy, raw, loss] of [['Guard', 5, 2], ['Avarice', 13, 13]]) {
    const raging = make('Barbarian5');
    raging.a.rageOn = true;
    strike(raging, enemy, 14, raw, loss, true, unexpected);
  }
}

// UNKNOWN, even if truthy, is an explicit fault, not an adjudicated no.
for (const opt of [{}, sight('yes'), sight(() => undefined), sight(() => null)]) {
  const ctx = derived('Rogue5'), hp = ctx.a.hp;
  assert.throws(() => ctx.hostileTurn(ctx.day, ctx.enemy('Guard'), [0], 1, opt), /Uncanny Dodge visibility unknown/);
  assert.equal(ctx.a.hp, hp);
  assert.equal(ctx.a.react, true);
}
strike(derived('Rogue5'), 'Guard', 14, 5, 5, true, sight(false));
for (const visible of [false, true]) {
  const ctx = derived('Rogue5'), e = ctx.enemy('Avarice'), sibling = ctx.enemy('Avarice');
  e.sight = !visible; // the attacker's own sight is unrelated
  let queries = 0;
  strike(ctx, 'Avarice', 14, 13, visible ? 6 : 13, !visible, sight(({attacker, defender, day}) => {
    assert.strictEqual(day, ctx.day);
    assert.strictEqual(attacker, e);
    assert.notStrictEqual(attacker, sibling); // same printed row, different actual enemy
    assert.strictEqual(defender, ctx.a);
    queries++;
    return visible;
  }), e);
  assert.equal(queries, 1);
}

// The second hit falls before any owner turn. Actor.round() (not the rule
// overlay) then refreshes the reaction for a third hit.
const consecutive = derived('Rogue5');
const hits = [strike(consecutive, 'Avarice', 14, 13, 6, false),
              strike(consecutive, 'Avarice', 10, 6, 6, false, unexpected)];
consecutive.a.round();
assert.equal(consecutive.a.react, true);
hits.push(strike(consecutive, 'Avarice', 12, 11, 5, false));
results.push({spendAndRefresh: hits});

for (const marker of ['incapacitated', 'special.incapacitated', 'dead']) {
  const ctx = derived('Rogue5');
  // Test normalized markers with a stale true reaction flag, even when the
  // outer native target selector still sees positive HP.
  if (marker === 'special.incapacitated') ctx.a.special.incapacitated = true;
  else ctx.a[marker] = true;
  strike(ctx, 'Avarice', 14, 13, 13, true, unexpected);
}
{
  const ctx = derived('Rogue5');
  ctx.a.hit(ctx.a.hp, ctx.day.rd[0]);
  assert.equal(ctx.a.hp, 0);
  assert.equal(ctx.a.dead, false);
  assert.equal(ctx.a.react, true);
  const e = ctx.enemy('Guard');
  // hostileTurn already filters out 0 HP. Probe the injury seam itself too.
  ctx.day.currentAttacker = e;
  ctx.reaction(ctx.day, 0, ctx.day.r.sum(1, 6) + 1, e.m, true, false, true, 'piercing', unexpected.uncannyDodgeVisibility, e);
  assert.equal(ctx.a.hp, 0);
  assert.equal(ctx.a.react, true);
}
{
  // The current save caller gets its own full native test above. Also feed the
  // exact damage seam a rolled physical *nonattack* to rule out attack OR
  // physical. This is Catapult's printed failed-save damage, not a new route.
  const ctx = derived('Rogue5');
  const amount = ctx.day.r.sum(3, 8);
  assert.ok(amount > 0 && amount < ctx.a.hp);
  ctx.reaction(ctx.day, 0, amount, ctx.enemy('Mage').m, true, false, false, 'bludgeoning', unexpected.uncannyDodgeVisibility);
  assert.equal(ctx.a.hp, 38 - amount);
  assert.equal(ctx.a.react, true);
}
console.log(JSON.stringify(results));
console.log('Also verified: level 4, miss, known false vs unknown, pair direction, downed/dead/incapacitated, physical nonattack, Monk and Rage.');

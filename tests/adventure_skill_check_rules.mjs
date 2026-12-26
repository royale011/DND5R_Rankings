import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';

const [, , packetPath, originalPath, derivedPath] = process.argv;
const {world, profiles} = JSON.parse(readFileSync(packetPath, 'utf8'));
// Same briefing-window derivation as the current vector driver. No sheet,
// table, resource balance or RNG is overridden.
world.window = world.cards.map(c => c.briefing === '可过夜准备' ? 3 : c.briefing === '事前简报' ? 1 : 0);
world.clericSet = new Set(world.clericList);
const dayIndex = world.window.indexOf(0);
assert.notEqual(dayIndex, -1);

const skill = 'Investigation', seed = 2026;
async function engine(path) {
  const url = pathToFileURL(path);
  const {Day} = await import(url);
  const {prepareProfiles, Dice} = await import(new URL('./actors.mjs', url));
  return level => {
    const raw = profiles[level];
    assert.equal(raw.cls, 'Fighter');
    assert.equal(raw.level, level);
    const prepared = prepareProfiles(Array(4).fill(raw), world);
    const day = new Day(world, prepared, level, dayIndex, 0, 'rush', seed);
    const actor = day.party[0];
    assert.equal(actor.p.mod[skill], -1);
    assert.equal(actor.p.floor[skill], 1);
    assert.ok(!actor.p.adv[skill]);
    assert.equal(actor.wind, level === 11 ? 4 : 2);
    // An independent instance of the same native stream, not injected in Day.
    const dice = new Dice(seed ^ 0x94d0796);
    assert.equal(day.rd[0].x, dice.x);
    return {day, actor, dice};
  };
}

const original = await engine(originalPath), derived = await engine(derivedPath);

function check({day, actor, dice}, dc, job, result, wind) {
  const {hp, bonus, react, spent} = actor;
  assert.equal(day.check([0], skill, dc, {time: false, job}), result, job);
  assert.equal(day.credit.has(job), result, `${job}: credit`);
  assert.equal(actor.wind, wind, `${job}: Second Wind`);
  assert.equal(day.rd[0].x, dice.x, `${job}: native RNG advancement`);
  assert.equal(actor.hp, hp, `${job}: no healing`);
  assert.equal(actor.bonus, bonus, `${job}: no bonus action spent`);
  assert.equal(actor.react, react, `${job}: no reaction spent`);
  assert.equal(actor.spent, spent, `${job}: no spell payment`);
}

// Same real profile, same DC, same native d20. Before: an erroneous d10
// turns 17 into 18 and spends one use. After: no d10 draw or debit at level 1.
const old1 = original(1), new1 = derived(1);
assert.equal(old1.dice.die(20), 18);
assert.equal(new1.dice.die(20), 18);
assert.equal(old1.dice.die(10), 1);
assert.equal(old1.day.skillValue(0, skill, 18), 0.26);
assert.equal(new1.day.skillValue(0, skill, 18), 0.1);
check(old1, 18, 'legacy erroneous rescue', true, 1);
check(new1, 18, 'level 1 ordinary failure', false, 2);
const plain = derived(1);
assert.equal(plain.dice.die(20), 18);
check(plain, 17, 'level 1 ordinary success', true, 2);

// Level 2: unmodified policy attempts on a failed check. A d10 that
// doesn't reach DC is rolled but not spent. A natural success skips it.
for (const make of [original, derived]) {
  const miss = make(2);
  assert.equal(miss.dice.die(20), 18);
  assert.equal(miss.dice.die(10), 1);
  check(miss, 19, 'level 2 unsuccessful attempt', false, 2);
  const success = make(2);
  assert.equal(success.dice.die(20), 18);
  check(success, 17, 'level 2 ordinary success', true, 2);

  const game = make(2);
  const {day, actor, dice} = game;
  assert.equal(day.skillValue(0, skill, 18), 0.26);
  assert.equal(dice.die(20), 18);
  assert.equal(dice.die(10), 1);
  check(game, 18, 'level 2 legal rescue', true, 1);
  const rescue = (job, remaining) => {
    // A DC one above the base total makes any real d10 a successful boost.
    const dc = dice.die(20) + actor.p.mod[skill] + 1;
    dice.die(10);
    check(game, dc, job, true, remaining);
  };
  rescue('last use', 0);
  const unavailable = dice.die(20) + actor.p.mod[skill] + 1;
  check(game, unavailable, 'exhausted counter', false, 0);
  assert.equal(day.rest('safe'), true);
  assert.equal(actor.wind, 1);
  assert.equal(actor.shortCount, 1);
  assert.equal(day.hours, 1);
  rescue('short-rest use', 0);
  day.overnight();
  assert.equal(actor.wind, 2);
  assert.equal(day.hours, 9);
  rescue('long-rest use', 1);
}

// Genuine paid Fighter alternative: the existing Honed d6 takes priority.
// Then the paid path can still spend wind when Honed is already used.
for (const make of [original, derived]) {
  const game = make(11);
  const {actor, dice} = game;
  assert.equal(actor.p.officialPaidFeat ?? actor.p.paidFeat, 'Tactical Combatant');
  assert.equal(dice.die(20), 18);
  assert.equal(dice.die(6), 1);
  check(game, 18, 'paid Honed without Wind', true, 4);
  assert.equal(actor.special.tacticalCheck, true);
  const dc = dice.die(20) + actor.p.mod[skill] + 1;
  dice.die(10);
  check(game, dc, 'paid fallback with Wind', true, 3);
}

console.log('Native Fighter seed 2026, Investigation DC 18: roll 18 − 1 = 17; old L1 rescued and spent, derived L1 failed and kept both, L2 rescued with d10=1 and spent one.');

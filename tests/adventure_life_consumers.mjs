// GM-directed inputs on the scene's enrolled PC, not printed attacks or scene results.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {dirname, join, resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const [scene, dir, runtimeDir] = process.argv.slice(2);
const child = resolve(dir), runtime = resolve(runtimeDir);
const load = (root, file) => import(pathToFileURL(join(root, file)));
const packet = JSON.parse(readFileSync(join(runtime, 'packet.json')));
const {Actor, Day, Dice} = await load(runtime, 'adventure/native-battle.mjs');
const {AdventureSession} = await load(runtime, 'adventure/session.mjs');
const {dexHalf} = await load(runtime, join(dirname(packet.nativePath), 'routes.mjs'));
assert(['machines', 'ritual'].includes(scene));
const entry = await load(child, scene === 'machines' ? 'machines.mjs' : 'adventure/ritual.mjs');
const {day, party, session} = (entry.openMachines ?? entry.openRitual)();

const index = day.party.findIndex(a => a.p.cls === 'Rogue');
const {id, actor, io} = party.actors[index];
assert(day instanceof Day && actor instanceof Actor && session instanceof AdventureSession);
assert.equal(actor.hit, Actor.prototype.hit);
assert.equal(actor, day.party[index]);
assert.equal(actor.sccDay, day);
assert(session.ownsActorIO(id, io));

function checkLife(expected) {
  assert.equal(party.actors[index].actor, actor);
  assert.equal(party.actors[index].io, io);
  assert(session.ownsActorIO(id, io));
  for (const state of [actor, io.snapshot().state, session.view(id).observation.own.state]) {
    for (const [field, value] of Object.entries(expected)) assert.equal(state[field], value, `${scene}: ${field}`);
  }
}

const dice = day.r;
assert(dice instanceof Dice);
let rolls = 0;
const save = modifier => {
  rolls++;
  return dice.die(20) + modifier >= 1; // Easy control save, still uses the real die.
};
// An able Rogue gets a real save (and Evasion when the default level grants it).
const standingDamage = dice.sum(1, 4) + 2;
const standingRng = dice.x;
assert.equal(dexHalf(day, actor, standingDamage, save), actor.p.level >= 7 ? 0 : Math.floor(standingDamage / 2));
assert.equal(rolls, 1);
assert.notEqual(dice.x, standingRng);

const down = {hp: 0, temp: 12, stable: true, dead: false, successes: 0, failures: 0};
Object.assign(actor, down);
checkLife(down);
const raw = dice.sum(1, 4) + 2;
const postDamage = dice.x;
const damage = dexHalf(day, actor, raw, save);
assert.equal(damage, raw);
assert.equal(rolls, 1, '0 HP auto-fails DEX before rolling or applying Evasion');
actor.hit(damage, dice);
assert.equal(dice.x, postDamage);
const injured = {...down, temp: down.temp - damage, stable: false, failures: 1};
checkLife(injured); // THP still positive, one application, one failure, not dead.

// A separate applied critical with the same amount must count, exactly twice.
actor.hit(damage, dice, false, {critical: true});
assert.equal(dice.x, postDamage);
checkLife({...injured, temp: injured.temp - damage, failures: 3, dead: true});
assert.deepEqual(session.assessment().executionFaults, []);
console.log(`${scene}: enrolled ${id}, DEX automatic failure, ${damage} damage, one failure then two on a separate critical`);

if (scene === 'ritual') {
  // A separate, unmodified scene run: native damage still interrupts Fly,
  // applies local fall damage and transfers the NPC once, on the same step.
  const trial = entry.openRitual();
  entry.playRitual(trial);
  const events = trial.session.audit();
  const landings = events.filter(e => e.adapterId === '3e-native-reading' && e.detail?.fall > 0);
  assert(landings.length > 0);
  const seen = new Set();
  for (const fall of landings) {
    const [move] = fall.changes;
    const target = move.id;
    assert(!seen.has(target));
    seen.add(target);
    const hit = events.find(e => e.nativeStep === fall.nativeStep && e.effects?.some(
      o => o.subject === target && o.field === 'flight' && o.value === 'ended'));
    assert(hit && hit.at === fall.at);
    assert.equal(fall.before[target].state.concentratedOn, 'Fly');
    assert.equal(fall.after[target].state.concentratedOn, null);
    assert.equal(fall.after[target].state.hp, Math.max(0, fall.before[target].state.hp - hit.detail.damage - fall.detail.fall));
    assert.equal(fall.after[target].state.position, move.at);
    assert.equal(trial.session.position(target).at, move.at);
  }
  assert.deepEqual(trial.session.assessment().executionFaults, []);
}

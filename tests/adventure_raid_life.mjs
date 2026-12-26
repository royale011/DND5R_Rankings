// GM-directed damage to one enrolled Raid character, not a Sanctuary encounter or default AoE.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';

const child = path.resolve(process.argv[2]);
const read = file => JSON.parse(readFileSync(file));
const load = file => import(pathToFileURL(file));
const parent = path.join(path.dirname(child), read(path.join(child, 'binding.json')).native);
const packet = read(path.join(parent, 'packet.json'));
const {Actor, Day} = await load(path.join(parent, 'adventure/native-battle.mjs'));
const {dexHalf} = await load(path.join(parent, path.dirname(packet.nativePath), 'routes.mjs'));
const {openRaid} = await load(path.join(child, 'raid.mjs'));

const {day, party, session} = openRaid({seed: 1});
const {id, actor, io} = party.actors[0];
assert.equal(id, 'member-1');
assert(day instanceof Day);
assert(actor instanceof Actor);
assert.equal(actor, day.party[0]);
assert.equal(actor.hit, Actor.prototype.hit);
assert(session.ownsActorIO(id, io));
assert.deepEqual([actor.p.cls, actor.p.level, actor.p.hp], ['Rogue', 1, 10]);

function checkState(expected) {
  for (const state of [actor, io.snapshot().state]) {
    for (const [key, value] of Object.entries(expected)) assert.equal(state[key], value, key);
  }
}
const before = {hp: 0, temp: 8, stable: true, successes: 0, failures: 0, dead: false};
Object.assign(actor, before);
checkState(before);
const dice = day.r;
const raw = dice.sum(1, 4) + 2;
assert.equal(raw, 3);
const postDamage = dice.x;
let saves = 0;
const amount = dexHalf(day, actor, raw, modifier => {
  saves++;
  return dice.die(20) + modifier >= 10;
});
assert.equal(saves, 0);
assert.equal(amount, raw);
actor.hit(amount, dice);
assert.equal(dice.x, postDamage);
checkState({...before, temp: before.temp - amount, stable: false, failures: 1});
assert.deepEqual(session.assessment().executionFaults, []);
console.log(`1D GM-directed ${id}: ${raw} damage, no DEX roll; temp 8 -> ${actor.temp}, failures ${actor.failures}.`);

// Bind the released native skill sheet, including Acrobatics re-read from the
// original character generator. No planned(), task permissions or known grants.
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';

const [setupFile, sourceFile, expected, dest] = process.argv.slice(2);
const setup = JSON.parse(readFileSync(setupFile));
const actorFile = resolve(setupFile, '..', setup.parent, 'runtime/standard/tier-adventure-days/trial/actors.mjs');
const {prepareProfiles, Actor, commoner, SK} = await import(pathToFileURL(actorFile));
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const data = readFileSync(sourceFile);
assert.equal(digest(data), expected, 'profile packet changed');
assert.deepEqual(Object.keys(SK), ['Athletics','Stealth','Tools','Investigation','Arcana','Perception',
  'Survival','Insight','Persuasion','Deception','Intimidation','Nature','Medicine']);
const worlds = Object.fromEntries(Object.entries(setup.worlds).map(([id,w]) => [id,
  {...w, clericSet:new Set(w.clericList), adventurePrepared:{study:{prepared:[], arcanum:[]}}}]));
const readout = (p, w, [mod, trained]) => {
  const actor = new Actor(p, w, 0, 0, 'original');
  assert(actor.hp > 0 && !actor.dead && !actor.incapacitated && actor.exhaust === 0);
  assert.equal(actor.prepared.size, 0);
  assert.equal(actor.arcanum.size, 0);
  const rank = p.named?.class_levels ?? {[p.cls]:p.level};
  const reliable = rank.Rogue >= 7 && trained;
  const skills = {};
  const extra = new Set(p.trained);
  if(trained) extra.add('Acrobatics');
  for(const k of [...Object.keys(SK),'Acrobatics']){
    const bonus = k === 'Acrobatics' ? mod : p.mod[k];
    const floor = Math.max(p.floor[k] ?? 1, k === 'Acrobatics' && reliable ? 10 : 1);
    assert(Number.isSafeInteger(bonus) && Number.isSafeInteger(floor) && floor >= 1 && floor <= 20);
    skills[k] = [bonus, floor, p.adv[k] === true, extra.has(k)];
  }
  return {hp:actor.hp, skills, speed:p.speed, rank, cha:p.stat[5], wind:actor.wind,
    inspire:actor.inspire, pb:p.pb, traits:p.skillTraits};
};
const entries = [];
for(const line of data.toString().trimEnd().split('\n')){
  const {profile,acrobatics,cohort,...receipt} = JSON.parse(line);
  const w = worlds[cohort];
  const [p] = prepareProfiles([{...profile,adventureActorId:'study'}], w);
  assert.equal(p.level, receipt.level);
  assert.equal(p.cls, profile.cls);
  const row = {...receipt, actor:readout(p, w, acrobatics)};
  if(receipt.key === 'Ref'){
    row.helpers = ['Guard','Guide'].map(job=>{
      const npc = commoner(p, job);
      return readout(npc, w, [npc.stat[1], false]);
    });
  }
  entries.push(JSON.stringify(row));
}
writeFileSync(dest, entries.join('\n')+'\n', {flag:'wx'});

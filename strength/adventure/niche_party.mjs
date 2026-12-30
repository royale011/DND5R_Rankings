// Inspect the four live sheets, including the actual IO prices in this
// loan arrangement. No items are installed and no ability is granted.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';

const here=resolve(process.argv[2]);
const moduleFor=name=>import(pathToFileURL(resolve(here,'adventure',name+'.mjs')));
const {begin}=await moduleFor('well_dice');
const {openAmbush}=await moduleFor('ambush');
const {selected,picks}=await moduleFor('ambush_turns');
const q=JSON.parse(readFileSync(0,'utf8'));
begin(q.seed,'event');
const live=openAmbush({deal:q,seed:q.seed,level:q.level,policy:'parley',returnMode:'adaptive'});
const name='Find Familiar';
const people=live.party.actors.map((m,i)=>{
  const a=m.actor,p=a.p,pick=picks[q.level][i],card=selected(pick);
  const prices=m.sourceInventory.filter(t=>t.resource===name&&t.families?.length).flatMap(t=>
    t.families.map(route=>{
      const options=m.io.enumerate({actorId:m.id,claim:{spell:name,route,grantId:t.grantId,rank:1}},m.io.snapshot());
      return {source:t.basis,route,offers:options.length};
    }));
  const prepared=[...a.prepared].sort();
  const origin=card.originRefs.filter(t=>t.includes('races.json'));
  assert.equal(p.level,q.level);
  return {who:m.id,cls:p.cls,maximum:p.hp,speed:p.speed,observe:p.mod.Perception,sneak:p.mod.Stealth,armor:card.armor,
    pick,origin,prepared,prices};
});
console.log(JSON.stringify(people));

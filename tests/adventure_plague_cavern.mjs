import assert from 'node:assert/strict';
import {test} from 'node:test';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const load=name=>import(pathToFileURL(resolve(process.argv[2],'adventure',name)).href);
const {openCavern}=await load('plague-cavern-host.mjs');
const {reachCavern,extractInvestigators,confrontXanthoria,decideCure,task,walk}=await load('plague_cavern_policy.mjs');
const DAY=86400;
const cave=h=>h.report().cavern;
const events=(h,k)=>h.records.filter(x=>x.kind==='cavern:'+k);
const health=(h,id)=>h.report().health.find(x=>x.id===id);
const spells=(h,id)=>h.party.actors.find(x=>x.id===id).io.snapshot().state;
const noFault=h=>assert.deepEqual(h.session.assessment().executionFaults,[]);

// Encounter seed is selected independently of any hidden deadline. The route
// plays every action regardless of the reformation roll.
const seed=2;
function episode({extract=2}={}){
  const h=openCavern({seed});reachCavern(h);extractInvestigators(h,extract);confrontXanthoria(h);return h;
}

test('real relief and extraction, then voluntary sacrifice, sampled spread, and delayed recurrence',()=>{
  const h=episode(), c=cave(h);
  assert.deepEqual(h.party.actors.map(m=>m.id),['Wizard','Cleric','Warlock','Rogue']);
  for(const m of h.party.actors)assert.ok(h.session.ownsActorIO(m.id,m.io));
  assert.ok(h.report().partial.medicineReserve&&h.report().partial.provisions);
  assert.ok(c.guardAt&&c.extractedAt&&c.investigators.every(x=>x.at==='out-of-contact'&&!x.dead));
  assert.ok(h.session.audit().some(x=>x.payment?.paid&&x.adapterId==='cavern:cast'));
  assert.ok(events(h,'damage').some(x=>x.id==='Xanthoria'&&x.after===0));
  assert.equal(c.phase,'destroyed-body');assert.equal(c.regionalSource,false);
  const due=c.defeat.due;
  assert.equal(due-c.defeat.at,c.defeat.days*DAY);assert.ok(c.defeat.days>=1&&c.defeat.days<=10);
  decideCure(h);
  assert.equal(cave(h).sprite.state,'willing');assert.equal(cave(h).seal,null);
  h.session.advanceTo(h.session.now+6);
  const cut=cave(h).seal.at;assert.ok(health(h,'Thunderwing').dead);
  assert.equal(cave(h).debts[0].status,'owed');assert.equal(cave(h).debts[0].debtor,'Rogue');
  assert.ok(h.disease.actual('isolated-regional-case').infection);
  assert.equal(h.disease.contagious('isolated-regional-case'),false);
  const declare={adapterId:'cavern:cast',...h.claim('Cleric','Revivify',{rank:3}),target:'Thunderwing'};
  const before=spells(h,'Cleric').slots;
  assert.throws(()=>h.act('Cleric',declare),/cannot be restored/);
  assert.deepEqual(spells(h,'Cleric').slots,before);
  assert.equal(h.inventory.inspect('revivify-diamond').quantity,1);
  h.session.advanceTo(cut+DAY-1);assert.equal(cave(h).spread,null);
  h.session.advanceTo(cut+DAY);assert.equal(cave(h).spread.result,'ceased');
  assert.ok(cave(h).spread.livingCases.includes('isolated-regional-case'));
  if(due>cut+DAY){h.session.advanceTo(due-1);assert.equal(cave(h).regionalSource,false);h.session.advanceTo(due);}
  assert.equal(cave(h).recurrence.at,Math.max(due,cut+DAY));
  assert.equal(cave(h).regionalSource,true);assert.equal(cave(h).completeChapter,false);
  assert.ok(health(h,'Xanthoria').dead);
  noFault(h);
});

test('one extraction and real guard clearance do not prevent flight or reformation',()=>{
  const h=episode({extract:1}), c=cave(h);
  assert.ok(c.guardAt);assert.equal(c.extractedAt,null);
  assert.equal(h.session.position('investigator-a').at,'out-of-contact');
  assert.equal(h.session.position('investigator-b').at,'junction');
  assert.throws(()=>task(h,'Rogue','ask',{plea:'persuasion',dc:1}),/no persuasion/);
  decideCure(h,'demand');
  assert.equal(cave(h).sprite.state,'fleeing');
  assert.ok(!h.publicView('Rogue').visibleBodies.some(x=>x.id==='Thunderwing'));
  h.session.advanceTo(c.defeat.due-1);
  assert.equal(cave(h).sprite.at,'forest-refuge');assert.equal(cave(h).recurrence,null);
  h.session.advanceTo(c.defeat.due);
  assert.equal(cave(h).spread.result,'ongoing');assert.equal(cave(h).recurrence.result,'reformed');
  assert.equal(h.session.position('Xanthoria').at,'forest-refuge');assert.equal(health(h,'Xanthoria').hp,225);
  h.session.advanceTo(c.defeat.due+60);assert.equal(h.session.position('Xanthoria').at,'new-lair');
  assert.equal(cave(h).regionalSource,false);assert.ok(events(h,'sprite-flight').length>=4);
  noFault(h);
});

test('knowledge, intent and physical release are not interchangeable',()=>{
  const h=openCavern({seed});reachCavern(h);
  assert.throws(()=>task(h,'Rogue','read-pages'),/no access/);
  assert.throws(()=>task(h,'Rogue','open-hands'),/presently willing/);
  walk(h,'Rogue','junction');
  assert.throws(()=>walk(h,'Rogue','cave',{escort:'investigator-a'}),/actual freed/);
  assert.equal(cave(h).extractedAt,null);assert.equal(cave(h).phase,'alive');
  assert.throws(()=>h.session.schedule({at:h.session.now,adapterId:'plague:world',sourceRef:'foreign',token:'fabricated'} )&&
    h.session.advanceTo(h.session.now)&&assert.fail('unchecked foreign token'),/unchecked foreign token|foreign/);
  assert.equal(cave(h).seal,null);
});

test('after acquiring the actual notes, a promise still does not perform the sacrifice',()=>{
  const h=episode(), c=cave(h);
  task(h,'Rogue','ask',{plea:'bunny-promise',commitment:'raise-Bunny Blossom'});
  assert.equal(cave(h).debts[0].promise,'raise-Bunny Blossom');
  assert.equal(cave(h).seal,null);assert.ok(health(h,'Bunny Blossom').dead);
  h.session.advanceTo(c.defeat.due);
  assert.equal(cave(h).recurrence.result,'reformed');assert.equal(cave(h).regionalSource,false);
  noFault(h);
});

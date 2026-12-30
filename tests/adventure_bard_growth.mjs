// Actual Cold Actor and payment IO. This proves a transaction, not Bless's
// target/effect handling or a complete day/character population measurement.
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const [dir,pick,fixed,nine,twenty,evidenceFile]=process.argv.slice(2),load=n=>import(pathToFileURL(`${dir}/adventure/${n}.mjs`));
const [{openParty},{Actor,Dice},{createInformationState,createInformationResolver}]=await Promise.all(['party_source','native','information'].map(load));
let now=0,revision=0,canSpeak=true,freeHand=true,hasSymbol=false;
const symbol={id:'declared-holy-symbol',holder:'bard',valueCp:500,held:true};
const inventory={read:()=>({revision,canSpeak,freeHand,held:hasSymbol?[symbol]:[],carried:hasSymbol?[symbol]:[]}),
  allows:(spell,c)=>(!c.verbal||canSpeak)&&(!c.somatic||freeHand)&&c.materials.every(m=>
    spell==='Bless'&&hasSymbol&&symbol.held&&symbol.holder==='bard'&&!m.consumed&&m.minCp===500&&m.minCp<=symbol.valueCp)};
const party=openParty({clock:()=>now,dice:new Dice(924),members:[{id:'bard',pick,inventory,lastLongRestFinished:null},
  {id:'fixed',pick:fixed,inventory:{read:()=>({revision:0}),allows:()=>true},lastLongRestFinished:null},
  {id:'level9',pick:nine,inventory:{read:()=>({revision:0}),allows:()=>true},lastLongRestFinished:null},
  {id:'level20',pick:twenty,inventory:{read:()=>({revision:0}),allows:()=>true},lastLongRestFinished:null}],
  createInformationState,bindInformation:state=>createInformationResolver({state,adapters:{now:()=>now}})});
const [b,old,l9,l20]=party.actors;assert(b.actor instanceof Actor && old.actor instanceof Actor);
const a=b.access();assert.equal(a.fixedPrepared.length,14); // 15 paid ordinary choices; Wall of Force also from the paid feat.
assert.equal(a.alwaysPrepared.length,5);assert(a.prepared.includes('Bless'));assert(!old.access().prepared.includes('Bless'));
assert(!l9.sourceInventory.some(g=>g.resource==='Bless'&&g.families?.length));
assert(!b.access().fullLongPreparation);assert.equal(b.access().longBook.length,0);
assert.equal(l20.access().fixedPrepared.length,22);
assert.deepEqual(l20.access().alwaysPrepared,['Power Word Heal','Power Word Kill']);
for(const spell of l20.access().alwaysPrepared){
  const fixedSource=l20.sourceInventory.find(g=>g.resource===spell&&g.basis==='bard-words-of-creation');
  assert(fixedSource && !fixedSource.families.length);
  assert.deepEqual(l20.io.enumerate({claim:{spell,grantId:fixedSource.grantId,route:'slot'}},l20.io.snapshot()),[],
    'a retained independent fixed source is not a silently implemented payment/effect');
}
const g=b.sourceInventory.find(g=>g.resource==='Bless'&&g.basis==='paid-selection');assert(g?.families.includes('slot'));
const req={claim:{spell:'Bless',grantId:g.grantId,route:'slot',rank:1}},quotes=()=>b.io.enumerate(req,b.io.snapshot());
const initial=b.io.snapshot(),oldState=old.io.snapshot();assert.deepEqual(quotes(),[],'real material not supplied');
hasSymbol=true;revision++;canSpeak=false;revision++;assert.deepEqual(quotes(),[],'V still required');
canSpeak=true;freeHand=false;revision++;assert.deepEqual(quotes(),[],'S still required');freeHand=true;revision++;
const snapshot=b.io.snapshot(),q=quotes().find(q=>q.cost.rank===1);assert(q);assert.equal(q.cost.duration,6);
assert.equal(q.cost.ruleRef.name,'Magical Secrets');assert.equal(q.cost.cast.components.materials[0].minCp,500);
assert.equal(b.io.commit(req,{...q,expectedVersion:snapshot.version}),true);
assert.equal(b.actor.slots[0],initial.state.slots[0]-1);
const paid=b.io.snapshot();
assert.equal(b.io.commit(req,{...q,expectedVersion:snapshot.version}),false,'used quote cannot spend again');
assert.deepEqual(old.io.snapshot(),oldState);now+=q.cost.duration;
const before=b.access();const identity=b.actor;
assert.throws(()=>b.prepare({kind:'long-rest',completed:true,at:now},['Bless']),/not at/);
party.rests.begin('bard','short');now+=3600;const sr=party.rests.apply(party.rests.finish('bard').recovery);
assert.equal(sr.status,'applied');assert.throws(()=>b.prepare(sr.event,['Misty Step']),/no reviewed preparation window/);
assert.equal(b.actor,identity);assert.deepEqual(b.access().prepared,before.prepared);
const afterShort=b.io.snapshot();
party.rests.begin('bard','long');now+=28800;const lr=party.rests.apply(party.rests.finish('bard').recovery);
assert.equal(lr.status,'applied');assert.throws(()=>b.prepare(lr.event,['Misty Step']),/no reviewed preparation window/);
assert(now<86400);assert.equal(b.actor,identity);assert.deepEqual(b.access().prepared,before.prepared);
assert.equal(b.actor.p.level,10);assert.deepEqual(old.io.snapshot(),oldState);
const packet=JSON.parse(readFileSync(`${dir}/packet.json`));
assert.equal(packet.selections[pick].sourcePacket.journal[9].replaced[0].chosen.uid,'Bless|XPHB');
assert.equal(packet.selections[pick].sourcePacket.phase,'initial-build-before-briefing');
if(evidenceFile)writeFileSync(evidenceFile,JSON.stringify({edition:dir,pick,fixed,nine,twenty,at:now,
  initial,quote:q,paid,afterShort,afterLong:b.io.snapshot(),shortRest:sr.event,longRest:lr.event,
  sourceSelection:packet.selections[pick].sourcePacket,
  level20Independent:packet.selections[twenty].sourcePacket.independentFixed,
  effectsExecuted:false,scope:'Actual source casting transaction/rest guards, not Bless target effect or a class rating'},null,2));
console.log('Cold Bard growth: real low-rank MS payment, unchanged fixed Bard/level9, V/S/M, quote replay and same-day real SR/LR no-swap guards passed.');

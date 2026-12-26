import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';

const url=pathToFileURL(process.argv[2]+'/adventure/');
const load=n=>import(new URL(n+'.mjs',url));
const {openParty}=await load('party_source');
const {loadEdition}=await load('native_source');
const {Actor,Dice}=await load('native');
const {createInformationResolver,createInformationState}=await load('information');
const {episode}=await load('oath_replay');
const {packet}=loadEdition(), {picks}=packet.oathReplay;

let now=0, materials=true, revision=0;
const inventory={read:()=>({revision}),allows:(_n,c)=>materials||!c.materials.length};
const picksByLevel=Object.keys(packet.selections);
const party=openParty({clock:()=>now,dice:new Dice(41),members:picksByLevel.map((pick,i)=>({
  id:'test-'+i,pick,inventory,lastLongRestFinished:null})),createInformationState,
  bindInformation:state=>createInformationResolver({state,adapters:{now:()=>now}})});
const byPick=p=>party.actors[picksByLevel.indexOf(p)];
const grants=(a,basis)=>a.sourceInventory.filter(g=>g.basis===basis);
const find=(a,basis,n)=>grants(a,basis).find(g=>g.resource===n);
const request=(g,route='slot')=>({claim:{grantId:g.grantId,spell:g.resource,route}});
function offers(a,r){
  const before=a.io.snapshot(), quotes=a.io.enumerate(r,before);
  assert.deepEqual(a.io.snapshot(),before,'quote is not a payment');
  return quotes.map(q=>({...q,expectedVersion:before.version}));
}
function recover(a,kind){
  party.rests.begin(a.id,kind);
  now+=kind==='long'?8*3600:3600;
  const result=party.rests.apply(party.rests.finish(a.id).recovery);
  assert.equal(result.status,'applied');
  return result.event;
}
const expected={Devotion:'Aid',Glory:'Enhance Ability',Ancients:'Misty Step',Vengeance:'Misty Step'};
const mainPicks=picks.filter(p=>packet.selections[p].level===5);
for(const pick of picks){
  const a=byPick(pick), sel=packet.selections[pick];
  assert.ok(a.actor instanceof Actor);
  assert.equal(a.identity,sel.identity);
  assert.equal(a.actor.p.short,sel.profile.short);
  assert.equal(a.actor.p.prime,a.actor.p.stat[5]);
  assert.deepEqual(a.actor.slots,sel.profile.slots);
  assert.equal(a.subclass.active,a.actor.p.level>=3);
  assert.equal(a.subclass.casting.ability,'cha');
  assert.equal(a.subclass.casting.featureRef.name,'Spellcasting');
  const count=sel.level===2?0:sel.level===5?4:10;
  assert.equal(grants(a,'subclass-always').length,count);
  assert.equal(a.occupancy.confirmedVacancies,0);
  assert.deepEqual(a.access().ordinaryPrepared,[...sel.profile.releasable].sort());
  assert.ok(sel.bindingGaps.some(g=>g.resource==='Divine Smite'));
  assert.ok(!a.sourceInventory.some(g=>g.resource==='Divine Smite'&&g.families?.includes('slot')));
  if(sel.level!==5)assert.equal(episode(pick).status,'unsupported');
}
assert.equal(party.attestSources().complete,false);
assert.equal(party.attestSources().rankEligible,false);
const d=byPick(mainPicks.find(p=>p.includes('Devotion'))), g=byPick(mainPicks.find(p=>p.includes('Glory')));
const v=byPick(mainPicks.find(p=>p.includes('Vengeance'))), a=byPick(mainPicks.find(p=>p.includes('Ancients')));
const base=byPick('Paladin:5:0:0:0:0'), early=byPick(picks.find(p=>p.includes(':2:')));
const aid=find(d,'subclass-always','Aid'), aidRequest=request(aid);
assert.equal(find(d,'class-list','Aid'),undefined,'oath Aid does not buy ordinary Aid');
assert.equal(grants(base,'subclass-always').length,0);
assert.deepEqual(offers(base,aidRequest),[]);
assert.deepEqual(offers(early,aidRequest),[]);
assert.deepEqual(offers(g,aidRequest),[],'other actor has ordinary Aid, not this oath grant');
assert.deepEqual(offers(v,request(find(a,'subclass-always','Misty Step'))),[],'same spell, different oath');
assert.deepEqual(offers(d,request(aid,'free')),[]);
assert.deepEqual(offers(d,{claim:{...aidRequest.claim,spell:'Zone of Truth'}}),[]);
materials=false;revision++;
assert.deepEqual(offers(d,aidRequest),[]);
materials=true;revision++;
const [aidTicket]=offers(d,aidRequest);assert.ok(aidTicket);
const short=d.actor.p.short;
d.actor.p.short='Vengeance';
assert.deepEqual(offers(d,aidRequest),[]);
assert.equal(d.io.commit(aidRequest,aidTicket),false);
d.actor.p.short=short;
assert.ok(d.io.commit(aidRequest,aidTicket));
assert.equal(d.io.commit(aidRequest,aidTicket),false);
assert.deepEqual(d.actor.slots,[4,1,0,0,0]);
assert.deepEqual(offers(d,aidRequest),[],'one slot per turn');
const misty=request(find(v,'subclass-always','Misty Step'));
v.actor.bonus=false;
assert.deepEqual(offers(v,misty),[]);
v.actor.round();
assert.equal(offers(v,misty)[0].cost.channel,'bonus');

const ordinary=d.access().ordinaryPrepared, always=d.access().alwaysPrepared;
const replacement=ordinary.map(n=>n==='Bless'?'Purify Food and Drink':n);
assert.throws(()=>d.prepare(recover(d,'short'),replacement),/no reviewed preparation/);
assert.deepEqual(d.actor.slots,[4,1,0,0,0]);
const event=recover(d,'long');
assert.deepEqual(d.actor.slots,[4,2,0,0,0]);
assert.throws(()=>d.prepare({...event},replacement),/not at this actor/);
assert.throws(()=>g.prepare(event,replacement),/not at this actor/);
assert.throws(()=>d.prepare(event,replacement.map(n=>n==='Command'?'Compelled Duel':n)),/at most one/);
assert.throws(()=>d.prepare(event,replacement.map(n=>n==='Purify Food and Drink'?'Aid':n)),/invalid represented/);
assert.throws(()=>d.prepare(event,replacement.map(n=>n==='Purify Food and Drink'?'Find Steed':n)),/invalid represented/);
assert.deepEqual(d.access().ordinaryPrepared,ordinary);
d.prepare(event,replacement);
assert.throws(()=>d.prepare(event,ordinary),/not at this actor/);
assert.deepEqual(d.access().alwaysPrepared,always);
assert.deepEqual(d.access().ordinaryPrepared,[...replacement].sort());
const purify=request(find(d,'class-list','Purify Food and Drink'));
const [purifyTicket]=offers(d,purify);
assert.equal(purifyTicket.cost.ruleRef.name,'Spellcasting');
assert.equal(purifyTicket.cost.slotRank,1);
assert.ok(d.io.commit(purify,purifyTicket));
assert.deepEqual(d.actor.slots,[3,2,0,0,0]);

for(const pick of mainPicks){
  const sel=packet.selections[pick], spell=expected[sel.profile.short];
  const run=episode(pick), control=episode(pick,'reserve-slot'), quiet=episode(pick,'unreported'), brief=episode(pick,'short');
  for(const row of [run,control,quiet,brief]){
    assert.equal(row.status,'demonstrated');
    assert.equal(row.selection,sel.sourceId);
    assert.equal(row.delivery.item.holder,'reader');
    assert.ok(row.inventoryHistory.some(e=>e.kind==='give'&&e.actionId===row.delivery.giveAction));
    assert.deepEqual(row.initial,run.initial);
    assert.equal(row.study.action.cost[0].action,row.study.action.actionId);
    assert.deepEqual(row.rest.after.always,row.initial.always);
    assert.deepEqual(row.rest.recovered.ordinary,row.initial.ordinary);
  }
  assert.equal(run.cast.payment.actionId,run.cast.actionId);
  assert.equal(run.cast.payment.cost.spell,spell);
  assert.equal(run.cast.payment.cost.grantId,run.cast.grant.grantId);
  assert.equal(run.cast.payment.cost.ruleRef.sourceId,run.cast.grant.ruleRef.sourceId);
  assert.equal(run.cast.payment.cost.printRef.sourceId,run.cast.grant.printRef.sourceId);
  assert.equal(run.cast.grant.evidence.uid,spell.toLowerCase()+'|xphb');
  assert.deepEqual(run.cast.slotsAfter,[4,1,0,0,0]);
  assert.equal(run.report.receipt,'received');
  assert.equal(run.report.cost[0].action,run.report.actionId);
  assert.equal(run.rest.event.at-run.rest.start,28800);
  assert.equal(run.rest.event.recoveryEvidence.method,'Actor.rest');
  assert.deepEqual(run.rest.recovered.slots,[4,2,0,0,0]);
  assert.deepEqual(run.rest.added,['Purify Food and Drink']);
  assert.deepEqual(run.rest.dropped,['Bless']);
  assert.equal(run.rest.nextLegalSlot.spell,'Purify Food and Drink');
  assert.equal(control.cast,null);
  assert.deepEqual(control.rest.before.slots,[4,2,0,0,0]);
  assert.equal(quiet.report,null);
  assert.ok(quiet.study.passed);
  assert.deepEqual(quiet.rest.added,[]);
  assert.equal(brief.report.receipt,'received');
  assert.deepEqual(brief.rest.recovered.slots,[4,1,0,0,0]);
  assert.deepEqual(brief.rest.added,[]);
  if(spell==='Aid'){
    assert.equal(run.aid.actionId,run.cast.actionId);
    assert.equal(run.aid.expiredAt,run.aid.until);
    assert.equal(run.delivery.patientHP-control.delivery.patientHP,5);
    assert.equal(run.delivery.patientMaxHP-control.delivery.patientMaxHP,5);
  }else if(spell==='Enhance Ability'){
    assert.equal(run.enhancement.ability,'Intelligence');
    assert.equal(run.enhancement.expiredAt,run.enhancement.until);
    assert.deepEqual(run.study.rolls.slice(0,1),control.study.rolls);
    assert.ok(run.study.enhanced&&run.study.passed&&!control.study.passed);
    assert.deepEqual(control.rest.added,[]);
  }else{
    assert.equal(run.cast.payment.cost.channel,'bonus');
    assert.equal(run.cast.effects[0].mode,'teleport');
    assert.equal(control.walk.effects[0].mode,'movement');
    assert.ok(run.delivery.at<control.delivery.at);
  }
}

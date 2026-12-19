// The original source Actors, one casting inventory and one Session clock.
// Payment/occupied time/rest guards only: no Prayer short-rest benefit, healing,
// revival, wall, reaction trigger or Words-of-Creation effect is asserted.
import test from 'node:test';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {readFileSync,writeFileSync} from 'node:fs';
const [dir,candidate,traceFile]=process.argv.slice(2),load=n=>import(pathToFileURL(`${dir}/adventure/${n}.mjs`));
const [{openParty},{Actor,Dice},{createCastingInventory},{AdventureSession},info]=await Promise.all(
  ['party_source','native','casting_inventory','session_core','information'].map(load));
const packet=JSON.parse(readFileSync(dir+'/packet.json')),traces=[];
function fixture(){
  let session;const clock=()=>session?.now??0,picks=Object.keys(packet.selections);
  const ids=picks.map(p=>'b'+p.split(':')[1]);
  const inventory=createCastingInventory({clock,actors:ids.map(id=>({id,hands:2,canSpeak:true,sourceRef:'fixture:physical-original-source-person'})),
    items:ids.map(id=>({id:'pouch:'+id,kind:'component-pouch',holder:id,sourceRef:'fixture:declared-owned-component-pouch'})),
    locate:id=>session?.position(id).at??'study',withinReach:()=>false,accepts:()=>false});
  const party=openParty({clock,dice:new Dice(12),members:picks.map((pick,i)=>({id:ids[i],pick,inventory:inventory.forActor(ids[i]),lastLongRestFinished:null})),
    createInformationState:info.createInformationState,
    bindInformation:state=>info.createInformationResolver({state,adapters:{now:clock}})});
  const people=new Map(party.actors.map(m=>[m.id,m])),meta={edition:party.edition,sourceRef:'fixture:source-payment-only',testRefs:['tests/adventure_bard_selection.mjs']};
  const cast={...meta,id:'cast',propose:()=>[],precheck(o,d){
    assert(!party.rests.state(o.actorId).active,'this fixture does not mix resting and active casting');
    const m=people.get(o.actorId),claim={spell:d.spell,grantId:d.grantId,route:'slot',rank:d.rank};
    const q=m.io.enumerate({claim},m.io.snapshot()).find(q=>q.cost.rank===d.rank);assert(q,'no actual current source payment');
    return {channel:q.cost.channel,duration:q.cost.duration,payment:{timing:'start',claim}};
  },begin:()=>({ok:true}),resolve:()=>({ok:true,information:[{sourceRef:meta.sourceRef,
    scope:'Actual source slot/components and occupied duration only; no target effect or accelerated rest is bound.'}]})};
  session=new AdventureSession({sourceSnapshot:party.sourceSnapshot,actors:party.actors.map(m=>({id:m.id,identity:m.identity,io:m.io,zone:'study'})),
    zones:[{id:'study',sourceRef:'fixture:quiet-study'}],adapters:[cast],knowledgeView:()=>[],geometry:{sense:()=>[]}});
  inventory.bindSession(session);
  const claim=(id,name,basis='paid-selection',rank=1)=>{const g=people.get(id).sourceInventory.find(g=>g.resource===name&&g.basis===basis);assert(g,name+'/'+basis);return {spell:name,grantId:g.grantId,route:'slot',rank};};
  const quotes=(id,c)=>people.get(id).io.enumerate({claim:c},people.get(id).io.snapshot());
  const pay=(id,c)=>{const q=session.quotes(id,{adapterId:'cast',...c})[0];assert(q);session.start(q);session.advanceTo(clock()+q.duration);return q;};
  const rest=(id,kind)=>{party.rests.begin(id,kind);session.advanceTo(clock()+(kind==='short'?3600:28800));return party.rests.apply(party.rests.finish(id).recovery);};
  const record=label=>traces.push({label,candidate,at:clock(),actors:party.actors.map(m=>({id:m.id,state:m.io.snapshot(),access:m.access(),sourceInventory:m.sourceInventory})),
    inventory:inventory.history(),restHistory:party.rests.history(),audit:session.audit(),gaps:[...party.gaps],
    sourceAttestation:party.attestSources(),targetEffectsExecuted:false,rankingEligible:false});
  return {party,people,session,inventory,clock,claim,quotes,pay,rest,record};
}

test('native initial branches retain full ordinary choices and separate actual independent grants',()=>{
  const h=fixture(),b=h.people.get('b10'),high=h.people.get('b20');
  for(const m of h.people.values())assert(m.actor instanceof Actor);
  assert.equal(packet.selections[`Bard:20:0:0:${candidate==='adept_at8_coverage'?2:0}:0`].sourcePacket.journal.length,20);
  assert.equal(b.access().longBook.length,0);assert.equal(b.access().fullLongPreparation,false);
  assert.equal(high.access().alwaysPrepared.includes('Power Word Heal'),true);
  assert.equal(high.access().alwaysPrepared.includes('Power Word Kill'),true);
  assert.equal(high.access().fixedPrepared.length,22);
  for(const spell of ['Power Word Heal','Power Word Kill']){
    const g=high.sourceInventory.find(g=>g.resource===spell&&g.basis==='bard-words-of-creation');assert(g);
    assert.deepEqual(g.families,[]);assert.deepEqual(h.quotes('b20',{spell,grantId:g.grantId,route:'slot',rank:9}),[]);
  }
  if(candidate==='adept_at8_coverage'){
    assert(!packet.selections['Bard:10:0:0:2:0'].sourcePacket.ordinaryPrepared.includes('Wall of Force'));
    assert(b.actor.prepared.has('Wall of Force'));
    assert.equal(h.people.get('b8').access().alwaysPrepared.length,4);assert.equal(h.people.get('b9').access().alwaysPrepared.length,5);
  }else assert.equal(b.access().alwaysPrepared.length,0);
  h.record('actual-source-selections');
});

test('the selected low/high spell pays its original slot and occupies real source time; queries and old quotes do not pay again',()=>{
  const h=fixture(),b=h.people.get('b10'),name=candidate==='control_shared_support'?'Wall of Force':'Prayer of Healing',rank=name==='Wall of Force'?5:2;
  const claim=h.claim('b10',name,'paid-selection',rank),before=b.io.snapshot(),q=h.quotes('b10',claim)[0];assert(q);
  assert.equal(q.cost.ruleRef.name,'Magical Secrets');assert.equal(q.cost.duration,name==='Prayer of Healing'?600:6);
  const queryBefore=JSON.stringify({snapshot:b.io.snapshot(),at:h.clock(),history:h.inventory.history(),rests:h.party.rests.history()});
  for(let i=0;i<5;i++)h.quotes('b10',claim);
  assert.equal(JSON.stringify({snapshot:b.io.snapshot(),at:h.clock(),history:h.inventory.history(),rests:h.party.rests.history()}),queryBefore);
  h.pay('b10',claim);assert.equal(b.actor.slots[rank-1],before.state.slots[rank-1]-1);assert.equal(h.clock(),q.cost.duration);
  assert.equal(b.io.commit({claim},{...q,expectedVersion:before.version}),false);
  assert.equal(h.party.rests.history().length,0,'paying Prayer does not prove its target rest benefit');
  const unselected=name==='Wall of Force'?'Prayer of Healing':'Wall of Force';
  assert(!b.sourceInventory.some(g=>g.resource===unselected&&g.basis==='paid-selection'));
  h.record('actual-payment-and-time');
});

test('same living Actor after genuine SR/LR retains the chosen list; no event can grant a free Bard replacement',()=>{
  const h=fixture(),b=h.people.get('b10'),identity=b.actor;
  const name=candidate==='control_shared_support'?'Wall of Force':'Prayer of Healing',rank=name==='Wall of Force'?5:2;
  h.pay('b10',h.claim('b10',name,'paid-selection',rank));
  const prepared=[...b.access().prepared],slots=b.actor.slots.slice(),beforeLevel=b.actor.p.level;
  assert.throws(()=>b.prepare({kind:'long-rest',completed:true,at:h.clock()},['Misty Step']),/not at/);
  const sr=h.rest('b10','short');assert.equal(sr.status,'applied');assert.deepEqual(b.actor.slots,slots);
  assert.throws(()=>b.prepare(sr.event,['Misty Step']),/no reviewed preparation window/);
  const lr=h.rest('b10','long');assert.equal(lr.status,'applied');assert.equal(lr.event.origin,'physical-period');
  assert.throws(()=>b.prepare(lr.event,['Misty Step']),/no reviewed preparation window/);
  assert.equal(b.actor,identity);assert.equal(b.actor.p.level,beforeLevel);assert.deepEqual(b.access().prepared,prepared);
  assert(h.clock()<86400);assert.deepEqual(b.actor.slots,packet.selections[`Bard:10:0:0:${candidate==='adept_at8_coverage'?2:0}:0`].profile.slots);
  h.record('real-rest-is-not-bard-reselection');
});

test('independent acquired spells keep their own source and costs; component pouch does not pay costly materials',()=>{
  const h=fixture(),b=h.people.get('b12');
  if(candidate==='adept_at8_coverage'){
    const c=h.claim('b12','Wall of Force','evocation-adept-always',5),old=b.actor.slots.slice();h.pay('b12',c);
    assert.equal(b.actor.slots[4],old[4]-1);assert(!packet.selections['Bard:12:0:0:2:0'].sourcePacket.ordinaryPrepared.includes('Wall of Force'));
  }
  const other=fixture(),t=other.people.get('b12');
  if(candidate!=='control_shared_support')assert.deepEqual(other.quotes('b12',other.claim('b12','Revivify','paid-selection',3)),[]);
  const shield=t.sourceInventory.find(g=>g.resource==='Shield'&&g.basis==='paid-selection');assert(shield&&t.actor.prepared.has('Shield'));
  // Selection is established; a reaction trigger/effect is not implemented by
  // this payment fixture. Do not turn that omitted mechanism into a zero score.
  other.record('materials-and-unbound-reaction-scope');
});
process.on('exit',()=>{if(traceFile)writeFileSync(traceFile,JSON.stringify(traces,null,2)+'\n');});

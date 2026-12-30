import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {readFileSync} from 'node:fs';
const [dir]=process.argv.slice(2);
const {openMemoryScene,assumptions}=await import(pathToFileURL(`${dir}/memory.mjs`));
const {native,rules}=JSON.parse(readFileSync(`${dir}/memory.json`));
const {Dice}=await import(new URL(`../${native}/adventure/native.mjs`,pathToFileURL(`${dir}/memory.mjs`)));
const fog=r=>r.known('city-witness').facts;
const claims=(r,id='cleric')=>r.known(id).facts.filter(f=>f.predicate==='reportedClaim');
const directFog=(r,id='cleric')=>r.known(id).facts.filter(f=>f.predicate==='fog-seen');
const clean=r=>assert.deepEqual(r.session.assessment().executionFaults,[]);
const decline=r=>{clean(r);return r.session.audit().find(e=>e.adapterId==='fog-ended'&&e.type==='world');};
const quote=(r,adapterId,match=()=>true)=>{
  const d=r.view().attempts.find(d=>d.adapterId===adapterId&&match(d));assert.ok(d,adapterId);return r.session.quotes('cleric',d)[0];
};
const last=r=>r.dialogues().at(-1);
function lost(opts={}){
  const r=openMemoryScene({seed:1,...opts});r.session.advanceTo(10);
  const original=fog(r);assert.equal(original.length,1);assert.equal(original[0].value,true);
  const ownSighting=directFog(r);assert.equal(ownSighting.length,1,'an awake caster actually sees the city fog');
  r.session.advanceTo(300);assert.deepEqual(fog(r),[]);
  assert.deepEqual(directFog(r),ownSighting,'only the selected resident forgets');assert.deepEqual(claims(r),[]);
  assert.equal(decline(r).information[0].face,new Dice(1).die(20));
  assert.equal(decline(r).information[0].dc,16);
  assert.ok(r.known('Ahn-Jun').facts.length,'source-protected magistrate keeps the observation');
  return {r,original};
}
function testimonyChain(r){
  assert.deepEqual(claims(r),[],'restoration alone has not communicated testimony');
  assert.deepEqual(r.receipts(),[]);assert.deepEqual(claims(r,'intake-clerk'),[]);
  const start=r.session.now,slots=r.party.actors[0].actor.slots.slice(),dust=r.dust(),ownSighting=directFog(r);
  r.execute('interview');assert.equal(r.session.now,start+6);assert.equal(last(r).event.status,'resolved');
  assert.equal(claims(r).length,1);assert.equal(claims(r)[0].subject,'city-witness');
  assert.deepEqual(claims(r)[0].value,{subject:'city-square',predicate:'fog-seen',value:true});
  assert.deepEqual(directFog(r),ownSighting,'the independent reply does not replace or add a personal sighting');
  assert.deepEqual(last(r).event.trace.costs,[{actor:'cleric',actionId:last(r).actionId,exclusiveSeconds:6}]);
  assert.deepEqual(r.receipts(),[],'an interview is not delivery to the clerk');
  assert.ok(!r.view().attempts.some(d=>d.adapterId==='report'),'the actual listener is in another room');
  r.execute('walk',d=>d.to==='intake');assert.equal(r.session.now,start+12);
  assert.equal(r.session.position('cleric').at,'intake');
  assert.ok(r.known('cleric').facts.some(f=>f.subject==='intake-clerk'&&f.predicate==='identity'));
  assert.deepEqual(claims(r,'intake-clerk'),[],'arrival alone is not a report');
  assert.deepEqual(r.party.actors[0].actor.slots,slots);assert.equal(r.dust(),dust);
}
assert.equal(assumptions.notRAW,true);assert.equal(rules['Divine Intervention'].row.level,10);
const normal=openMemoryScene(),unselected=openMemoryScene({selected:false});
assert.deepEqual(normal.view(),unselected.view(),'private target choice is not a preparation hint');
assert.equal(normal.session.now,0);assert.ok(normal.known('cleric').facts.some(f=>f.subject==='city-witness'&&f.predicate==='identity'));
assert.ok(!normal.known('cleric').facts.some(f=>f.subject==='intake-clerk'),'a partition hides the clerk');
const initial=normal.known('cleric'),audit=normal.session.audit(),snap=normal.party.actors[0].io.snapshot();
for(let i=0;i<3;i++)normal.view();
assert.deepEqual(normal.known('cleric'),initial);assert.deepEqual(normal.session.audit(),audit);
assert.deepEqual(normal.party.actors[0].io.snapshot(),snap);assert.equal(normal.session.now,0);
unselected.session.advanceTo(300);assert.equal(fog(unselected).length,1);assert.equal(decline(unselected).information[0].face,null);
normal.session.advanceTo(300);assert.deepEqual(normal.view(),unselected.view(),'unspoken private memory loss does not leak through action proposals');
assert.ok(!normal.view().attempts.some(d=>d.adapterId==='interview'&&d.target==='Ahn-Jun'),'source protection is not permission for unconditional disclosure');
assert.equal(normal.info.resolve({actor:'cleric',opportunity:'interview',args:{target:'city-witness',question:'What did you observe in the fog?'}}).status,'denied');
assert.deepEqual(claims(normal),[],'calling the information authority without a Session interval cannot obtain testimony');
const goodSeed=Array.from({length:100},(_,i)=>i+1).find(seed=>new Dice(seed).die(20)>=16);
assert.ok(goodSeed);const saved=openMemoryScene({seed:goodSeed});saved.session.advanceTo(300);
assert.equal(decline(saved).information[0].failed,false);assert.equal(fog(saved).length,1);
assert.equal(directFog(normal).length,1);assert.equal(directFog(normal,'intake-clerk').length,1);
assert.deepEqual(claims(normal),[]);assert.deepEqual(claims(normal,'intake-clerk'),[]);
for(const kind of ['short','long']){
  const r=openMemoryScene();r.party.rests.begin('cleric',kind);r.session.advanceTo(300);
  assert.deepEqual(directFog(r),[],'an actual resting caster is not automatically credited with a sighting');
  assert.deepEqual(claims(r),[]);assert.deepEqual(r.receipts(),[]);assert.deepEqual(fog(r),[]);
  r.party.rests.abandon('cleric');r.view();assert.deepEqual(directFog(r),[],'waking after the fog cannot backfill a sighting');clean(r);
}
{
  const r=openMemoryScene();r.party.actors[0].actor.incapacitated=true;r.session.advanceTo(300);
  assert.deepEqual(directFog(r),[],'incapacitation prevents the actual fog observation');clean(r);
}
for(const [level,spell] of [[6,'Remove Curse'],[9,'Greater Restoration']]){
  const {r,original}=lost({level}),m=r.party.actors[0],actor=m.actor,io=m.io;
  assert.ok(!r.view().attempts.some(d=>d.route==='intervention'),'feature not yet acquired');
  const event=r.prepare(spell);
  assert.equal(event.at,29100);assert.equal(event.recoveryEvidence.method,'Actor.rest');
  assert.equal(r.party.actors[0].actor,actor);assert.equal(r.party.actors[0].io,io);
  assert.deepEqual(fog(r),[],'rest and preparation do not remove a source curse');
  assert.ok(m.access().prepared.includes(spell));
  const slots=actor.slots.slice(),dust=r.dust(),own=r.view(),beforeAudit=r.session.audit();
  const q=quote(r,'memory:'+spell,d=>d.target==='city-witness');
  assert.equal(q.cost.slotRank,level===6?3:5);assert.equal(q.duration,6);
  assert.deepEqual(r.view(),own,'preview does not spend or restore');assert.deepEqual(r.session.audit(),beforeAudit);
  const id=r.cast(spell);
  const completion=r.session.audit().find(e=>e.actionId===id&&e.type==='completion');
  assert.ok(completion.payment.paid);assert.equal(completion.at,event.at+6);
  assert.equal(actor.slots[q.cost.slotRank-1],slots[q.cost.slotRank-1]-1);
  assert.equal(r.dust(),dust-Number(spell==='Greater Restoration'));
  assert.deepEqual(fog(r),original);
  assert.equal(r.memory.accept({id:'invented',actor:'city-witness',kind:'restore',curse:'Dae Won-Ha:Faded Memories',sourceRef:'forged',at:r.session.now}).status,'rejected');
  testimonyChain(r);const begin=r.session.now;
  const pendingReport=quote(r,'report'),sameQuote=quote(r,'report');
  assert.deepEqual(claims(r,'intake-clerk'),[]);r.session.start(pendingReport);
  assert.throws(()=>r.session.start(sameQuote),/occupied/,'quoting twice does not buy two speech intervals');
  r.session.advanceTo(begin+5);assert.deepEqual(r.receipts(),[]);assert.deepEqual(claims(r,'intake-clerk'),[]);
  r.session.advanceTo(begin+6);
  assert.equal(last(r).event.status,'resolved');assert.equal(r.receipts().length,1);
  assert.equal(last(r).received.status,'received');assert.equal(claims(r,'intake-clerk').length,1);
  assert.deepEqual(claims(r,'intake-clerk')[0].value,claims(r)[0].value);
  assert.equal(claims(r,'intake-clerk')[0].provenance.via,'speech');assert.equal(claims(r,'intake-clerk')[0].provenance.from,'cleric');
  assert.equal(last(r).received.facts[0].at,begin+6);
  assert.equal(r.info.receive(last(r).event).status,'rejected','a receipt cannot be applied twice');
  assert.equal(claims(r,'intake-clerk').length,1);assert.deepEqual(r.session.outcome(),[],'receipt is not a fabricated city score');
  clean(r);assert.equal(r.rankEligible,false);
}
{
  const {r}=lost({level:9,dust:0});r.prepare('Greater Restoration');const slots=r.party.actors[0].actor.slots.slice();
  assert.ok(!r.view().attempts.some(d=>d.spell==='Greater Restoration'));
  assert.throws(()=>r.cast('Greater Restoration'),/no current source remedy/);
  assert.deepEqual(r.party.actors[0].actor.slots,slots);assert.deepEqual(fog(r),[]);clean(r);
}
for(const route of ['slot','intervention']){
  const {r}=lost({level:route==='slot'?6:10}),m=r.party.actors[0];
  if(route==='slot')r.prepare('Remove Curse');
  const q=quote(r,'memory:Remove Curse',d=>d.target==='city-witness'&&d.route===route),slots=m.actor.slots.slice();
  r.session.start(q);m.actor.incapacitated=true;r.session.advanceTo(q.at+6);
  assert.deepEqual(fog(r),[]);assert.deepEqual(claims(r),[]);assert.deepEqual(r.receipts(),[]);
  if(route==='slot')assert.equal(m.actor.slots[2],slots[2]-1,'interruption keeps the legitimately paid slot');
  else{assert.deepEqual(m.actor.slots,slots);assert.equal(m.actor.di,false,'interruption does not refund Divine Intervention');}
  assert.ok(!r.session.audit().some(e=>e.adapterId===q.attempt.adapterId&&e.type==='completion'));clean(r);
}
for(const level of [6,10]){
  const {r}=lost({level,distance:10});if(level===6)r.prepare('Remove Curse');
  const before=r.party.actors[0].io.snapshot();
  assert.throws(()=>r.cast('Remove Curse'),/no current source remedy/);
  assert.deepEqual(r.party.actors[0].io.snapshot(),before);assert.deepEqual(fog(r),[]);clean(r);
}
{
  const {r}=lost();r.prepare('Remove Curse');r.party.rests.begin('cleric','short');
  assert.ok(!r.view().attempts.some(d=>['memory:Remove Curse','interview','walk'].includes(d.adapterId)));
  r.party.rests.abandon('cleric');const q=quote(r,'memory:Remove Curse');r.session.start(q);
  assert.throws(()=>r.party.rests.begin('cleric','short'),/rest overlaps/);r.session.advanceTo(q.at+6);
  const speech=quote(r,'interview');r.session.start(speech);
  assert.throws(()=>r.party.rests.begin('cleric','long'),/rest overlaps/);
  assert.throws(()=>r.session.start(quote(r,'walk',d=>d.to==='intake')),/occupied/);
  r.session.advanceTo(speech.at+6);clean(r);
}
for(const route of ['slot','intervention']){
  const {r,original}=lost({level:10,dust:route==='slot'?1:0}),m=r.party.actors[0],before=m.io.snapshot().state;
  assert.ok(m.access().prepared.includes('Greater Restoration'),'preserve the actual initial build');
  assert.ok(!m.access().prepared.includes('Remove Curse'),'this real build leaves Remove Curse unprepared');
  const q=quote(r,'memory:Greater Restoration',d=>d.route===route&&d.target==='city-witness');
  const repeated=quote(r,'memory:Greater Restoration',d=>d.route===route&&d.target==='city-witness');
  assert.equal(q.cost.slotRank,route==='slot'?5:null);assert.equal(q.cost.channel,'main');assert.equal(q.duration,6);
  assert.equal(q.cost.cast.components.materials.length,route==='slot'?1:0);
  if(route==='intervention'){
    assert.equal(q.cost.ruleRef.name,'Divine Intervention');
    assert.equal(q.cost.ruleRef.pointer,rules['Divine Intervention'].ref.pointer);
  }
  r.session.start(q);assert.throws(()=>r.session.start(repeated),/stale quote version/);
  r.session.advanceTo(q.at+6);assert.deepEqual(fog(r),original);
  if(route==='slot'){
    assert.equal(m.actor.slots[4],before.slots[4]-1);assert.equal(r.dust(),0);assert.equal(m.actor.di,true);
    assert.ok(r.view().attempts.some(d=>d.route==='intervention'),'slot use preserves the distinct feature route');
  }else{
    assert.deepEqual(m.actor.slots,before.slots);assert.equal(m.actor.di,false);assert.equal(r.dust(),0);
    assert.ok(!r.view().attempts.some(d=>d.route==='intervention'),'the single feature use remains spent');
    assert.throws(()=>r.cast('Remove Curse','city-witness','intervention'),/no current source remedy/);
  }
  assert.equal(r.party.rests.history().length,0,'no invented initial preparatory rest');assert.deepEqual(claims(r),[]);clean(r);
}
{
  const {r,original}=lost({level:10,dust:0}),m=r.party.actors[0],initial=m.access().ordinaryPrepared;
  assert.ok(initial.includes('Greater Restoration'));assert.ok(!initial.includes('Remove Curse'));
  // An actual eight-hour rest pays for swapping a real existing preparation.
  const event=r.restPrepare(initial.map(s=>s==='Greater Restoration'?'Remove Curse':s));
  assert.equal(event.at,29100);assert.equal(event.recoveryEvidence.method,'Actor.rest');
  assert.ok(!m.access().prepared.includes('Greater Restoration'));assert.ok(m.access().prepared.includes('Remove Curse'));
  const before=m.actor.slots.slice();r.cast('Greater Restoration','city-witness','intervention');
  assert.deepEqual(m.actor.slots,before);assert.equal(m.actor.di,false);assert.deepEqual(fog(r),original);
  assert.equal(r.dust(),0);assert.ok(!r.view().attempts.some(d=>d.spell==='Greater Restoration'&&d.route==='slot'));clean(r);
}
{
  const {r,original}=lost({level:10,dust:0}),m=r.party.actors[0];
  assert.ok(!m.access().prepared.includes('Remove Curse'));
  r.cast('Remove Curse','city-witness','intervention');assert.deepEqual(fog(r),original);assert.equal(m.actor.di,false);
  const rests=r.party.rests;rests.begin('cleric','short');r.session.advanceTo(rests.nextBoundary('cleric'));
  assert.equal(rests.apply(rests.finish('cleric').recovery).status,'applied');assert.equal(m.actor.di,false);
  r.prepare('Remove Curse');assert.equal(m.actor.di,true,'only an actual completed long rest recovers DI');
  assert.ok(r.view().attempts.some(d=>d.route==='intervention'));clean(r);
}
{
  const {r}=lost({level:10});const at=r.session.now,slots=r.party.actors[0].actor.slots.slice();
  r.execute('interview');assert.equal(r.session.now,at+6);assert.equal(last(r).event.status,'no-answer');
  assert.deepEqual(claims(r),[]);assert.deepEqual(r.receipts(),[]);assert.deepEqual(r.party.actors[0].actor.slots,slots);clean(r);
}
{
  const r=openMemoryScene({seed:1});r.session.advanceTo(296);assert.equal(fog(r).length,1);
  const q=quote(r,'interview');r.session.start(q);assert.deepEqual(claims(r),[]);
  const ownSighting=directFog(r);assert.equal(ownSighting.length,1,'an awake caster actually sees the city fog');
  r.session.advanceTo(300);assert.deepEqual(fog(r),[]);
  assert.deepEqual(directFog(r),ownSighting,'only the selected resident forgets');assert.deepEqual(claims(r),[]);r.session.advanceTo(302);
  assert.equal(last(r).event.status,'no-answer','forgetting before the reply finishes prevents cached testimony');
  assert.deepEqual(claims(r),[]);assert.deepEqual(r.receipts(),[]);clean(r);
}
for(const opts of [{witnessWilling:false},{witnessCommon:false}]){
  const {r}=lost({level:10,dust:0,...opts});r.cast('Greater Restoration','city-witness','intervention');r.execute('interview');
  assert.equal(last(r).event.status,'no-answer');assert.deepEqual(claims(r),[]);assert.deepEqual(r.receipts(),[]);clean(r);
}
{
  const {r,original}=lost({level:6,interviewBlocked:true,reportBlocked:false});r.prepare('Remove Curse');
  const q=quote(r,'memory:Remove Curse',d=>d.target==='city-witness'&&d.route==='slot');
  assert.equal(q.cost.cast.components.verbal,true,'the local interview channel does not remove Verbal components');
  assert.equal(r.party.actors[0].io.snapshot().state.inventory.canSpeak,true);
  r.cast('Remove Curse');assert.deepEqual(fog(r),original,'restoration can succeed with a blocked interview channel');
  const start=r.session.now,slots=r.party.actors[0].actor.slots.slice();r.execute('interview');
  assert.equal(r.session.now,start+6);assert.equal(last(r).event.status,'failed');
  assert.deepEqual(claims(r),[]);assert.deepEqual(r.receipts(),[]);assert.deepEqual(r.party.actors[0].actor.slots,slots);
  r.execute('walk',d=>d.to==='intake');
  assert.ok(!r.view().attempts.some(d=>d.adapterId==='report'),'an open report channel cannot supply missing resident testimony');clean(r);
}
for(const opts of [{reportBlocked:true},{receiverCommon:false},{receiverDepartureAt:321}]){
  const {r}=lost({level:10,dust:0,...opts});r.cast('Greater Restoration','city-witness','intervention');testimonyChain(r);
  assert.equal(r.session.now,318);const q=quote(r,'report');r.session.start(q);r.session.advanceTo(324);
  assert.equal(last(r).event.status,'failed');assert.equal(last(r).received,null);
  assert.deepEqual(r.receipts(),[]);assert.deepEqual(claims(r,'intake-clerk'),[]);
  if(opts.receiverDepartureAt)assert.equal(r.session.position('intake-clerk').at,'away');
  clean(r);
}
{
  const {r}=lost({level:10,dust:0,receiverPresent:false});r.cast('Greater Restoration','city-witness','intervention');
  r.execute('interview');r.execute('walk',d=>d.to==='intake');
  assert.ok(!r.known('cleric').facts.some(f=>f.subject==='intake-clerk'));
  assert.throws(()=>r.execute('report'),/no current source action/);assert.deepEqual(r.receipts(),[]);clean(r);
}
for(const method of ['interview','report']){
  const {r}=lost({level:10,dust:0});r.cast('Greater Restoration','city-witness','intervention');
  if(method==='report')testimonyChain(r);
  const q=quote(r,method);r.session.start(q);r.session.advanceTo(q.at+3);
  r.party.actors[0].actor.incapacitated=true;r.session.advanceTo(q.at+6);
  assert.equal(last(r).event.status,'interrupted');assert.deepEqual(r.receipts(),[]);
  if(method==='interview')assert.deepEqual(claims(r),[]);
  assert.deepEqual(claims(r,'intake-clerk'),[]);clean(r);
}
console.log('Actual source fog/save/protection; native slot and Divine Intervention payment/preparation/recovery; Session-timed interview, travel and reported-claim receipt; refusal, memory loss during reply, blocked/absent listener, interruption and replay regressions.');

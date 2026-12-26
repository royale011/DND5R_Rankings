// Exercise the addressed party edition, not a planner with injected grants.
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {AdventureSession} from '../strength/adventure/session.mjs';
const [dir,...picks]=process.argv.slice(2);
const load=n=>import(pathToFileURL(`${dir}/adventure/${n}.mjs`));
const {openParty}=await load('party_source'),{Dice,Actor}=await load('native');
const {createInformationState,createInformationResolver}=await load('information');
let session,reading,held=true,inventoryRevision=0;
const clock=()=>session?.now??0;
const inventory={read:()=>({revision:inventoryRevision}),readableBook:id=>id==='p0',
  allows:(_n,c)=>c.materials.every(m=>!m.consumed && m.minCp===0),
  artificerFocus:id=>id==='p1' && held?{uid:"Tinker's Tools|XPHB",held:true}:null};
const party=openParty({members:picks.map((pick,i)=>({id:'p'+i,pick,inventory,lastLongRestFinished:null})),
  clock,dice:new Dice(807),createInformationState,bindInformation:state=>createInformationResolver({state,
    opportunities:[{id:'inspect-bars',label:'Look through the bars',method:'observe'}],adapters:{now:clock,
      quote:({actor})=>({ok:actor==='p0',token:w.io.snapshot().version}),
      pay:({request,token,reservation})=>({ok:request.actor===reservation.actorId && token===w.io.snapshot().version,costs:[]}),
      geometry:({actor})=>({ok:session.position(actor).at==='gate',scope:'view-through-bars',senses:['sight']}),
      perceive:({scope})=>({observations:scope==='view-through-bars'?[{sense:'sight',subject:'gate',predicate:'latch',value:'beyond reach'}]:[]})
    }})});
const [w,a,c,k,f]=party.actors,rest=party.rests,info=party.information;
const members=new Map(party.actors.map(m=>[m.id,m]));
const refs=party.actors.map(m=>m.actor),ledger=info.ledger;
const meta={sourceRef:'test:gate',testRefs:['tests/adventure_cantrip_rest.mjs'],edition:party.edition,propose:()=>[]};
const okay=()=>({ok:true});
session=new AdventureSession({sourceSnapshot:party.sourceSnapshot,
  actors:party.actors.map(m=>({id:m.id,identity:m.identity,io:m.io,zone:'gate'})),zones:[{id:'gate',sourceRef:meta.sourceRef}],
  geometry:{sense:()=>[]},knowledgeView:id=>info.projectDecision(id).facts,adapters:[
    {...meta,id:'cast',precheck:(obs,d)=>members.get(obs.actorId).io.plan(obs,d),begin:okay,resolve:okay},
    {...meta,id:'observe',precheck:()=>({channel:'main',duration:6,payment:null}),begin:()=>({ok:true,apply:true}),
      resolve:()=>({ok:true,apply:true}),apply(ctx){
        if(ctx.phase==='begin'){
          const p=info.prepare({actor:ctx.actorId,opportunity:'inspect-bars'});assert.equal(p.status,'pending');
          reading=p.handle;assert(info.charge(reading,{actorId:ctx.actorId,actionId:ctx.actionId}));
        }else assert.equal(info.finish(reading,{status:'completed'}).status,'resolved');
      }}]});
const claim=(m,n,basis='class-cantrip',route='cantrip',rank=0)=>{
  const g=m.sourceInventory.find(g=>g.resource===n && g.basis===basis);
  assert.ok(g?.grantId,`${m.identity} ${basis} ${n}`);return {grantId:g.grantId,spell:n,route,rank};
};
const quotes=(m,claim)=>m.io.enumerate({actorId:m.id,claim},m.io.snapshot());
const ticket=(m,claim)=>{const s=m.io.snapshot(),[q]=quotes(m,claim);assert(q);return {...q,expectedVersion:s.version};};
const sessionQuote=(m,claim)=>session.quotes(m.id,{adapterId:'cast',...claim})[0];
const perform=q=>{const id=session.start(q);session.advanceTo(clock()+q.duration);
  assert.ok(session.audit().some(e=>e.actionId===id && e.type==='completion'),session.audit().at(-1).reason);return id;};
const cast=(m,claim)=>{const q=sessionQuote(m,claim);assert.equal(q.cost.rank,claim.rank);
  const id=perform(q);assert.equal(session.audit().filter(e=>e.actionId===id && e.type==='payment' && e.accepted).length,1);};
const uid=n=>n+'|XPHB';
const swap=(m,e,from,to)=>m.replaceCantrip(e,uid(from),uid(to));
const native=(m,n)=>m.actor.can(n,0,{adventureFamily:'cantrip'});
const finish=m=>{
  const {status,recovery}=rest.finish(m.id);assert.equal(status,'finished');
  const applied=rest.apply(recovery);assert.equal(applied.status,'applied');assert.throws(()=>rest.apply(recovery));return applied.event;
};
const advance=s=>session.advanceTo(clock()+s),hour=3600;
const baseline=[w.access(),a.access()],initialSlots=[w.actor.slots.slice(),a.actor.slots.slice()];
const fire=claim(w,'Fire Bolt'),mage=claim(w,'Mage Hand'),guide=claim(a,'Guidance'),bolt=claim(a,'Fire Bolt');
for(const m of party.actors)assert(m.actor instanceof Actor);
assert.deepEqual(quotes(w,mage),[]);assert.deepEqual(quotes(a,bolt),[]);
assert.throws(()=>swap(w,null,'Fire Bolt','Mage Hand'));
cast(w,fire);cast(a,guide);assert.deepEqual([w.actor.slots,a.actor.slots],initialSlots);
// Genuine expenditure first. Recovery belongs exclusively to the rest IO.
cast(w,claim(w,'Magic Missile','spellbook','slot',1));cast(a,claim(a,'Cure Wounds','class-list','slot',1));
assert.notDeepEqual(w.actor.slots,initialSlots[0]);assert.notDeepEqual(a.actor.slots,initialSlots[1]);
assert.deepEqual(session.view(w.id).observation.facts,[]);
perform(session.quotes(w.id,{adapterId:'observe'})[0]);
const seen=session.view(w.id).observation.facts;assert.equal(seen[0].value,'beyond reach');
assert.deepEqual(session.view(a.id).observation.facts,[]);

// Both genuine forms of short recovery, including one earned by an interrupted long rest.
rest.begin(w.id,'short');rest.begin(a.id,'long');advance(hour);
const short=finish(w);assert.equal(short.kind,'short-rest');assert.throws(()=>swap(w,short,'Fire Bolt','Mage Hand'));
const interrupted=rest.apply(rest.interrupt(a.id,{kind:'initiative',sourceRef:'test:alarm'})).event;
assert.equal(interrupted.kind,'short-rest');assert.equal(interrupted.origin,'interrupted-long-rest');
assert.throws(()=>swap(a,interrupted,'Guidance','Fire Bolt'));assert.deepEqual(a.access(),baseline[1]);
assert.notDeepEqual(a.actor.slots,initialSlots[1]);rest.abandon(a.id);

for(const m of party.actors)rest.begin(m.id,'long');advance(8*hour-1);
assert.equal(rest.finish(w.id).status,'unfinished');advance(1);
const [we,ae,ce,ke,fe]=party.actors.map(finish);
assert.deepEqual([w.actor.slots,a.actor.slots],initialSlots);
assert.equal(we.recoveryEvidence.method,'Actor.rest');assert.equal(info.acceptRecovery(we).status,'rejected');
assert.equal(info.ledger,ledger);assert.deepEqual(session.view(w.id).observation.facts,seen);
assert.throws(()=>swap(c,ce,'Light','Guidance'));assert.throws(()=>swap(k,ke,'Eldritch Blast','Guidance'));
assert.throws(()=>swap(f,fe,'Fire Bolt','Mage Hand')); // source Wizard, but unknown legacy positions
assert(!k.actor.p.known.has('Guidance'));assert(!k.access().grants.some(g=>g.resource==='Guidance' && g.acquisition==='acquired'));
for(const e of [ae,{...we},{...we,id:'forged'}])assert.throws(()=>swap(w,e,'Fire Bolt','Mage Hand'));
for(const [from,to] of [['Mending','Fire Bolt'],['Message','Guidance'],['Mage Hand','Light'],['Fire Bolt','Magic Missile']])
  assert.throws(()=>swap(w,we,from,to));
assert.throws(()=>w.replaceCantrip(we,uid('Fire Bolt'),'Mage Hand|PHB'));
assert.throws(()=>swap(a,ae,'Mending','Fire Bolt')); // Tinker's Magic, not a position
assert.equal(w.access(),baseline[0]);assert.equal(a.access(),baseline[1]);

// An actual ordinary change followed by the cantrip change on the same event.
const prep=(m,e,from,to)=>{const old=m.access().ordinaryPrepared;assert(old.includes(from) && !m.access().prepared.includes(to));
  m.prepare(e,old.map(n=>n===from?to:n));assert(m.actor.prepared.has(to) && !m.actor.prepared.has(from));};
prep(w,we,'Passwall','Haste');
const before=w.io.snapshot(),prior=w.access(),survivor=claim(w,'Light');
const staleSession=sessionQuote(w,survivor),staleNative=ticket(w,survivor);
const picked=session.view(w.id).observation.facts.some(x=>x.predicate==='latch' && x.value==='beyond reach')?'Mage Hand':'Ray of Frost';
const change=swap(w,we,'Fire Bolt',picked);assert.equal(change.eventId,we.id);assert.equal(change.actorId,w.id);
assert.equal(change.ruleRef.pointer.includes('/entries/'),true);assert.deepEqual(w.access().cantripChanges,[change]);
assert.equal(w.access().revision,prior.revision+1);assert.notEqual(w.io.snapshot().version,before.version);
assert.deepEqual(w.io.snapshot().state,before.state);assert(!w.io.commit({claim:survivor},staleNative));
assert.throws(()=>session.start(staleSession),/stale/);assert.throws(()=>swap(w,we,picked,'Fire Bolt'));
assert.throws(()=>w.prepare(we,prior.ordinaryPrepared));assert.deepEqual(w.access().prepared,prior.prepared);
assert(!w.actor.p.known.has('Fire Bolt') && w.actor.p.known.has(picked));assert.equal(native(w,'Fire Bolt'),null);
assert.deepEqual(native(w,picked),['cantrip',0]);assert.deepEqual(quotes(w,fire),[]);
assert.deepEqual(quotes(w,claim(w,picked,'elective')),[]); // source list entry still cannot pay

// Reverse order, and a blind legal choice. Replaying even after ordinary prep fails.
assert.deepEqual(session.view(a.id).observation.facts,[]);
const abefore=a.io.snapshot();swap(a,ae,'Guidance','Fire Bolt');assert.deepEqual(a.io.snapshot().state,abefore.state);
assert.equal(a.actor.p.taskPermissions.guidance,false);assert(a.actor.p.taskPermissions.mending);
assert(!a.actor.p.known.has('Guidance') && a.actor.p.known.has('Fire Bolt'));assert.equal(native(a,'Guidance'),null);
assert.deepEqual(native(a,'Mending'),['cantrip',0]);assert(!a.access().grants.some(g=>g.resource==='Mending' && g.acquisition==='acquired'));
assert.deepEqual(quotes(a,guide),[]);assert.deepEqual(native(a,'Fire Bolt'),['cantrip',0]);
prep(a,ae,'Faerie Fire','Grease');assert.throws(()=>swap(a,ae,'Fire Bolt','Guidance'));assert.throws(()=>a.prepare(ae,baseline[1].ordinaryPrepared));
for(const [i,m] of [w,a].entries()){
  const b=baseline[i],s=m.access(),incoming=i?bolt:mage,outgoing=i?guide:fire;
  assert(b.classCantrips.includes(outgoing.spell) && !b.classCantrips.includes(incoming.spell));
  assert(s.classCantrips.includes(incoming.spell) && !s.classCantrips.includes(outgoing.spell));
  assert.equal(s.classCantrips.length,b.classCantrips.length);assert.deepEqual(b.cantripChanges,[]);
  const unchanged=g=>g.id!==outgoing.grantId && g.id!==incoming.grantId;
  assert.deepEqual(s.grants.filter(unchanged),b.grants.filter(unchanged));
  assert.equal(s.grants.find(g=>g.id===outgoing.grantId).acquisition,'eligible');
  assert.equal(s.grants.find(g=>g.id===incoming.grantId).acquisition,'acquired');
  for(const field of ['longBook','shortBook','alwaysPrepared','fixedPrepared','arcanum'])assert.equal(s[field],b[field]);
  assert.deepEqual(m.actor.slots,initialSlots[i]);assert.equal(m.actor,refs[i]);
}
const toolTicket=ticket(a,bolt);assert(toolTicket.cost.cast.components.materials.some(x=>x.text==='Artificer spellcasting tool in hand'));
held=false;inventoryRevision++;assert.deepEqual(quotes(a,bolt),[]);assert(!a.io.commit({claim:bolt},toolTicket));held=true;inventoryRevision++;
cast(w,mage);cast(a,bolt);assert.deepEqual([w.actor.slots,a.actor.slots],initialSlots);
// Later days use the *current* lane, not the initial acquisition journal. An
// otherwise unused window expires with the clock, or immediately on starting a rest.
advance(16*hour);rest.begin(a.id,'long');rest.begin(w.id,'long');advance(8*hour);
const w2=finish(w),a2=finish(a);assert.throws(()=>swap(a,ae,'Fire Bolt','Guidance'));
swap(a,a2,'Fire Bolt','Guidance');assert.deepEqual(a.access().cantripChanges.map(x=>x.eventId),[ae.id,a2.id]);
assert(a.actor.p.taskPermissions.guidance);assert.deepEqual(quotes(a,bolt),[]);cast(a,guide);
assert.throws(()=>swap(w,w2,picked,'Fire Bolt'));assert.equal(w.access().cantripChanges.length,1);
advance(16*hour);rest.begin(w.id,'long');advance(8*hour);const w3=finish(w);rest.begin(w.id,'short');
assert.throws(()=>swap(w,w3,picked,'Fire Bolt'));assert.deepEqual(session.assessment().executionFaults,[]);

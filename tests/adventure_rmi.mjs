import test from 'node:test';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {writeFileSync} from 'node:fs';
const [dir,traceFile]=process.argv.slice(2),{workshop}=await import(pathToFileURL(`${dir}/adventure/rmi_scene.mjs`));
const W='Wand of Magic Missiles|XDMG',A='Artificer',traces=[];
const member=h=>h.people.get(A),at=h=>h.session.now;
const close=h=>{const t=h.session.currentTurn(A);if(t)h.session.advanceTo(t.at+6);};
function rest(h){
  close(h);
  for(const x of h.inventory.forActor(A).read().held){
    h.ownTurn(A);h.run(A,{adapterId:'inventory:stow',itemId:x.id});close(h);
  }
  const prior=h.party.rests.state(A).lastLongRestFinished;
  if(prior!==null&&at(h)<prior+57600)h.session.advanceTo(prior+57600);
  const start=at(h);h.beginRest(A);assert.equal(member(h).actor.incapacitated,true);assert.equal(h.inventory.forActor(A).read().held.length,0);
  h.session.advanceTo(start+21600);h.light(A);assert.equal(member(h).actor.incapacitated,false);
  h.run(A,{adapterId:'inventory:hold',itemId:'tools'});h.session.advanceTo(start+28800);
  return h.finishRest(A);
}
function fresh(options={}){const h=workshop(options),event=rest(h),receipt=member(h).rmi.create(event,[W]);return {h,event,id:receipt.created[0]};}
function equip(h,id,who=A){
  h.ownTurn(who);
  if(who===A&&h.inventory.forActor(A).read().held.some(x=>x.id==='tools'))h.run(A,{adapterId:'inventory:stow',itemId:'tools'});
  if(who===A&&!h.inventory.inspect('shield').held){h.run(A,{adapterId:'inventory:hold',itemId:'shield'});h.ownTurn(A);}
  h.run(who,{adapterId:'inventory:take',itemId:id});
}
const targets=n=>Array.from({length:n+2},(_,i)=>['Fighter','Barbarian','Rogue'][i%3]);
function cast(h,id,n=1,who=A){h.ownTurn(who);return h.run(who,{adapterId:'rmi:cast',itemId:id,charges:n,targets:targets(n)});}
const capture=(h,label)=>traces.push({label,at:at(h),items:h.world.inspect(),actions:clone(h.records),
  actors:h.party.actors.map(m=>({id:m.id,selection:m.selection,hp:m.actor.hp,ac:m.actor.p.ac,slots:m.actor.slots.slice(),exhaust:m.actor.exhaust,prepared:[...m.actor.prepared],gear:[...m.actor.p.gear]})),
  rests:h.party.rests.history(),events:h.session.audit(),assessment:h.session.assessment()});
const clone=x=>structuredClone(x);

test('real EFA source grows five plans, no old virtual equipment; real LR/held tools creates once without extra recovery',()=>{
  const h=workshop(),a=member(h).actor,identity=a;
  assert.equal(a.p.level,6);assert.equal(a.p.cls,'Artificer');assert.deepEqual([...a.p.gear],[]);
  assert.equal(member(h).rmi.view().knownPlans.length,5);assert(!a.prepared.has('Magic Missile'));
  assert.throws(()=>member(h).rmi.create({kind:'long-rest',completed:true,at:0},[W]));
  a.exhaust=2; // actual existing native state boundary, not a simulated cause of exhaustion
  const event=rest(h);assert.equal(a.exhaust,1);const snap=member(h).io.snapshot();
  const made=member(h).rmi.create(event,[W]);assert.equal(a,identity);assert.equal(a.exhaust,1);
  assert.deepEqual(member(h).io.snapshot().state,snap.state);
  assert.equal(h.inventory.inspect(made.created[0]).rmi.charges,7);
  assert.equal(h.inventory.inspect(made.created[0]).rmi.attunementRequired,false);
  assert.equal(h.inventory.inspect(made.created[0]).holder,null);
  assert.throws(()=>member(h).rmi.create(event,[W]));assert.throws(()=>member(h).rmi.create({...event},[W]));
  capture(h,'source-lr-creation');
});

test('WWM spends no original slot/components/preparation; real darts damage the same source recipients',()=>{
  const {h,id}=fresh({voice:false});equip(h,id);h.ownTurn(A);
  assert.equal(h.inventory.forActor(A).read().freeHand,false);assert.equal(h.inventory.forActor(A).read().canSpeak,false);
  const before=member(h).actor.slots.slice(),prepared=[...member(h).actor.prepared];
  const d={adapterId:'rmi:cast',itemId:id,charges:3,targets:targets(3)};
  const state=JSON.stringify({snap:member(h).io.snapshot(),dice:h.dice.x,history:h.world.inspect(),time:at(h)});
  const q=h.session.quotes(A,d)[0];for(let i=0;i<6;i++)h.session.quotes(A,d);
  assert.equal(JSON.stringify({snap:member(h).io.snapshot(),dice:h.dice.x,history:h.world.inspect(),time:at(h)}),state);
  h.session.start(q);assert.equal(h.inventory.inspect(id).rmi.charges,4);h.session.advanceTo(at(h)+6);
  assert.deepEqual(member(h).actor.slots,before);assert.deepEqual([...member(h).actor.prepared],prepared);
  assert.equal(member(h).actor.slotTurn,false);assert(!prepared.includes('Magic Missile'));
  const effect=h.records.find(x=>x.kind==='magic-missile');assert.equal(effect.hits.length,5);
  assert(effect.changes.every(x=>x.before-x.after===x.damage&&x.after>0));
  assert.equal(h.session.assessment().scorable,true);capture(h,'real-paid-darts');
});

test('one activation cannot spend four/seven charges; missing holding rejects before costs',()=>{
  const {h,id}=fresh();h.ownTurn(A);
  assert.throws(()=>h.session.quotes(A,{adapterId:'rmi:cast',itemId:id,charges:1,targets:targets(1)}),/held/);
  equip(h,id);h.ownTurn(A);const before=h.inventory.inspect(id);
  for(const n of [0,4,7,1.5,true])assert.throws(()=>h.session.quotes(A,{adapterId:'rmi:cast',itemId:id,charges:n,targets:targets(Number(n))}));
  assert.deepEqual(h.inventory.inspect(id),before);
});

test('Charge spends real slot and BA, not a spell slot cast flag; ownership and action remain separate',()=>{
  const {h,id}=fresh();equip(h,id);h.ownTurn(A);
  const m=member(h),slots=m.actor.slots.slice();
  const castQ=h.session.quotes(A,{adapterId:'rmi:cast',itemId:id,charges:3,targets:targets(3)})[0];h.session.start(castQ);
  const chargeQ=h.session.quotes(A,{adapterId:'rmi:charge',itemId:id,rank:1})[0];h.session.start(chargeQ);
  assert.equal(h.inventory.inspect(id).rmi.charges,5);assert.equal(m.actor.slots[0],slots[0]-1);
  assert.equal(m.actor.bonus,false);assert.equal(m.actor.slotTurn,false);
  assert.throws(()=>h.session.quotes(A,{adapterId:'rmi:charge',itemId:id,rank:1}),/no actual/);
  h.session.advanceTo(at(h)+6);assert.equal(h.session.assessment().scorable,true);capture(h,'charge-actual-slot-and-ba');
});

test('Charge can expend a slot in the same real turn as one actual slot-cast transaction',()=>{
  const {h,id}=fresh();equip(h,id);cast(h,id,3);h.ownTurn(A);
  const m=member(h),g=m.sourceInventory.find(x=>x.resource==='Cure Wounds'&&x.basis==='class-list');
  const spell=h.session.quotes(A,{adapterId:'ordinary:cast',spell:'Cure Wounds',grantId:g.grantId,route:'slot',rank:1})[0];
  h.session.start(spell);assert.equal(m.actor.slotTurn,true);
  h.session.start(h.session.quotes(A,{adapterId:'rmi:charge',itemId:id,rank:2})[0]);
  assert.deepEqual(m.actor.slots.slice(0,2),[3,1]);assert.equal(m.actor.slotTurn,true);
  assert.equal(h.inventory.inspect(id).rmi.charges,6);h.session.advanceTo(at(h)+6);
  capture(h,'ordinary-slot-cast-plus-nonspell-charge');
});

test('real tools and separately sourced self-made Wand focus keep ordinary EFA spell payments available',()=>{
  const {h,id}=fresh(),m=member(h),g=m.sourceInventory.find(g=>g.resource==='Cure Wounds'&&g.basis==='class-list');assert(g);
  const req={claim:{spell:'Cure Wounds',grantId:g.grantId,route:'slot',rank:1}};
  assert(m.io.enumerate(req,m.io.snapshot()).length,'actual held tools support the original EFA source');
  const web=m.sourceInventory.find(g=>g.resource==='Web'&&g.basis==='class-list'),webReq={claim:{spell:'Web',grantId:web.grantId,route:'slot',rank:2}};
  assert(m.io.enumerate(webReq,m.io.snapshot()).length,'certified held tool focus also replaces ordinary Web M');
  equip(h,id);h.ownTurn(A);assert(m.io.enumerate(req,m.io.snapshot()).length,'own held RMI Wand has its separate source focus permission');
  assert(m.io.enumerate(webReq,m.io.snapshot()).length,'own RMI Wand replaces ordinary M but not costly materials');
  const before=m.actor.slots.slice();h.run(A,{adapterId:'ordinary:cast',spell:'Cure Wounds',grantId:g.grantId,route:'slot',rank:1});
  assert.equal(m.actor.slots[0],before[0]-1);capture(h,'tools-and-rmi-wand-class-focus-payment-only');
});

test('a normal holder without Artificer casting may use the Wand, but not Charge its creator item',()=>{
  const {h,id}=fresh();equip(h,id);h.ownTurn(A);h.run(A,{adapterId:'inventory:give',itemId:id,to:'Fighter'});
  assert.equal(h.inventory.inspect(id).holder,'Fighter');assert.equal(h.people.get('Fighter').rmi.view().items[0].charges,null);
  assert.throws(()=>h.session.quotes(A,{adapterId:'rmi:cast',itemId:id,charges:1,targets:targets(1)}),/held/);
  h.ownTurn('Fighter');assert.throws(()=>h.session.quotes('Fighter',{adapterId:'rmi:charge',itemId:id,rank:1}),/no actual/);
  const slots=h.people.get('Fighter').actor.slots.slice();
  h.run('Fighter',{adapterId:'rmi:cast',itemId:id,charges:1,targets:['Barbarian','Rogue','Barbarian']});
  assert.deepEqual(h.people.get('Fighter').actor.slots,slots);assert.equal(h.inventory.inspect(id).rmi.charges,6);
  assert.equal(h.session.assessment().scorable,true);capture(h,'real-transfer-recipient-use');
});

test('target loss does not refund or retarget its dart; other declared valid darts still resolve',()=>{
  const {h,id}=fresh();equip(h,id);h.ownTurn(A);
  const q=h.session.quotes(A,{adapterId:'rmi:cast',itemId:id,charges:1,targets:targets(1)})[0];h.session.start(q);
  h.run('Fighter',{adapterId:'workshop:screen'});const hp=h.people.get('Fighter').actor.hp;h.session.advanceTo(at(h)+3);
  assert.equal(h.inventory.inspect(id).rmi.charges,6);assert.equal(h.people.get('Fighter').actor.hp,hp);
  const effect=h.records.find(x=>x.kind==='magic-missile');assert.deepEqual(effect.hits.map(x=>x.id),['Barbarian','Rogue']);
  capture(h,'lost-target-no-refund');
});

for(const mover of ['Fighter',A])test(`already paid Wand casting during ${mover} movement preserves cost and reports unresolved geometry`,()=>{
  const {h,id}=fresh();equip(h,id);h.ownTurn(A);const start=at(h);
  const actionId=h.session.start(h.session.quotes(A,{adapterId:'rmi:cast',itemId:id,charges:1,targets:targets(1)})[0]);
  assert.equal(h.inventory.inspect(id).rmi.charges,6);const diceAfterPayment=h.dice.x;
  h.session.advanceTo(start+5);h.ownTurn(mover);
  h.session.start(h.session.quotes(mover,{adapterId:'workshop:screen'})[0]);
  const hp=h.party.actors.map(m=>m.actor.hp);h.session.advanceTo(start+6);
  assert.equal(h.session.position(mover).at,'bench','the old endpoint is not a witnessed intermediate position');
  assert.deepEqual(h.party.actors.map(m=>m.actor.hp),hp);assert.equal(h.dice.x,diceAfterPayment);
  assert.equal(h.inventory.inspect(id).rmi.charges,6);
  assert(h.world.inspect().history.some(x=>x.kind==='wand-paid'&&x.actionId===actionId&&x.charges===1));
  const gap=h.records.find(x=>x.kind==='cast-geometry-gap');assert(gap?.chargesRetained);assert.equal(gap.damageAdjudicated,false);
  assert.deepEqual(gap.originalTargets,targets(1));assert.deepEqual(gap.movingActors,[mover]);
  assert.equal(h.session.assessment().scorable,false);assert.match(h.session.assessment().executionFaults.at(-1).reason,/intermediate path geometry/);
  assert(!h.records.some(x=>x.kind==='magic-missile'||x.kind==='target-lost'));
  h.session.advanceTo(start+8);assert.equal(h.session.position(mover).at,'screened');
  assert.equal(h.inventory.inspect(id).rmi.charges,6);assert.equal(h.session.assessment().scorable,false);
  capture(h,`paid-during-${mover}-movement-gap`);
});

test('actual missile damage interrupts sleep and a resumed Long Rest really needs its extra hour',()=>{
  const {h,id}=fresh();equip(h,id);h.ownTurn(A);
  const m=h.people.get('Fighter'),identity=m.actor,io=m.io,start=at(h),hp=m.actor.hp;
  h.beginRest(m.id);assert.equal(m.actor.incapacitated,true);cast(h,id);
  const wounded=m.actor.hp,state=h.party.rests.state(m.id);assert(wounded<hp);
  assert.equal(state.active,null);assert.equal(state.paused.interruptions,1);assert.equal(state.paused.rested,6);
  assert.equal(m.actor.incapacitated,false);assert.equal(m.actor,identity);assert.equal(m.io,io);
  assert(!h.records.some(x=>x.kind==='interrupted-rest-recovery'));
  assert.throws(()=>h.finishRest(m.id),/not resting/);assert.equal(m.actor.hp,wounded);
  h.party.rests.resume(m.id);assert.equal(m.actor.incapacitated,true);
  h.session.advanceTo(start+28800);
  assert.deepEqual(h.party.rests.finish(m.id),{status:'unfinished',recovery:null});assert.equal(m.actor.hp,wounded);
  assert.equal(h.party.rests.state(m.id).lastLongRestFinished,null);
  h.session.advanceTo(start+32400);const event=h.finishRest(m.id);
  assert.equal(event.kind,'long-rest');assert.equal(event.at,start+32400);assert.equal(m.actor.hp,hp);
  assert.equal(m.actor.incapacitated,false);assert.equal(m.actor,identity);assert.equal(m.io,io);
  assert.equal(h.inventory.inspect(id).rmi.charges,6);assert.equal(h.session.assessment().scorable,true);
  capture(h,'damage-interrupts-and-real-nine-hour-rest');
});

test('ending the actual sleep source after damage preserves independently existing incapacity',()=>{
  const {h,id}=fresh();equip(h,id);h.ownTurn(A);const m=h.people.get('Fighter');
  m.actor.incapacitated=true; // independent existing-state boundary; no cause or removal is fabricated
  h.beginRest(m.id);cast(h,id);
  assert.equal(h.party.rests.state(m.id).active,null);assert.equal(h.party.rests.state(m.id).paused.interruptions,1);
  assert.equal(m.actor.incapacitated,true);assert(m.actor.hp>0&&m.actor.hp<m.actor.p.hp);
  assert.equal(h.session.assessment().scorable,true);capture(h,'sleep-ends-independent-incapacity-stays');
});

test('an interrupted hour earns and consumes its real Short Rest receipt without manufacturing Long Rest completion',()=>{
  const {h,id}=fresh();equip(h,id);h.ownTurn(A);const m=h.people.get('Fighter'),start=at(h),count=m.actor.shortCount;
  h.beginRest(m.id);h.session.advanceTo(start+3600);cast(h,id);
  const effect=h.records.find(x=>x.kind==='magic-missile'),change=effect.changes.find(x=>x.id===m.id);
  assert(change.after<change.before);
  const recovered=h.records.find(x=>x.kind==='interrupted-rest-recovery');assert(recovered);
  assert.equal(recovered.at,effect.at);assert.equal(recovered.event.kind,'short-rest');
  assert.equal(recovered.event.origin,'interrupted-long-rest');assert.equal(recovered.hpBefore,change.after);
  assert.equal(recovered.hpAfter,m.actor.hp);assert.equal(recovered.hitDiceAfter,m.actor.hd);
  assert.equal(recovered.event.recoveryEvidence.method,'in-place source martial recovery');
  assert.equal(recovered.event.recoveryEvidence.hitDiceSpent,0);
  assert.equal(recovered.hpAfter,recovered.hpBefore);assert.equal(recovered.hitDiceAfter,recovered.hitDiceBefore);
  assert.equal(m.actor.shortCount,count);assert.equal(m.actor.incapacitated,false);
  const state=h.party.rests.state(m.id);assert.equal(state.active,null);assert.equal(state.paused.interruptions,1);
  assert.equal(state.lastLongRestFinished,null);
  const before={hp:m.actor.hp,hd:m.actor.hd,count:m.actor.shortCount,dice:h.dice.x};
  assert.throws(()=>h.party.rests.apply(recovered.event),/foreign or already attempted/);
  h.session.advanceTo(at(h)+6);assert.deepEqual({hp:m.actor.hp,hd:m.actor.hd,count:m.actor.shortCount,dice:h.dice.x},before);
  assert.equal(h.session.assessment().scorable,true);capture(h,'actual-damage-earned-short-recovery');
});

function lightWithTools(){
  const {h,id}=fresh();h.ownTurn(A);h.run(A,{adapterId:'inventory:stow',itemId:'tools'});
  h.run(A,{adapterId:'inventory:take',itemId:id});h.ownTurn(A);const start=at(h);
  h.beginRest('Fighter');h.session.advanceTo(start+21600);h.light('Fighter');
  h.ownTurn(A);h.run(A,{adapterId:'inventory:give',itemId:'tools',to:'Fighter'});
  assert.equal(h.inventory.inspect('tools').held,true);assert.equal(h.inventory.inspect('tools').holder,'Fighter');
  return {h,id,start,m:h.people.get('Fighter')};
}
const sleepBoundarySnapshot=(h,m)=>({at:at(h),state:h.party.rests.state(m.id),history:h.party.rests.history(),
  item:h.inventory.inspect('tools'),physical:h.inventory.forActor(m.id).read(),ac:m.actor.p.ac,hp:m.actor.hp,incapacitated:m.actor.incapacitated});

test('resume sleep with actually received tools is an atomic gap, then a real stow preserves original rest progress',()=>{
  const {h,id,m}=lightWithTools();cast(h,id);const before=sleepBoundarySnapshot(h,m),rested=before.state.paused.rested;
  assert.equal(before.state.active,null);assert.equal(before.state.paused.interruptions,1);
  assert.throws(()=>h.party.rests.resume(m.id),/execution gap: entering sleep with held items/);
  assert.deepEqual(sleepBoundarySnapshot(h,m),before);
  h.ownTurn(m.id);h.run(m.id,{adapterId:'inventory:stow',itemId:'tools'});
  assert.equal(h.inventory.inspect('tools').holder,m.id);assert.equal(h.inventory.inspect('tools').held,false);
  h.session.advanceTo(h.session.currentTurn(m.id).at+6);const resumedAt=at(h);
  h.party.rests.resume(m.id);assert.equal(m.actor.incapacitated,true);
  assert.equal(h.party.rests.state(m.id).active.rested,rested);assert.equal(h.party.rests.state(m.id).active.interruptions,1);
  const due=resumedAt+32400-rested;h.session.advanceTo(due-1);assert.equal(h.party.rests.finish(m.id).status,'unfinished');
  h.session.advanceTo(due);assert.equal(h.finishRest(m.id).at,due);assert.equal(m.actor.incapacitated,false);
  assert.equal(h.inventory.inspect('tools').held,false);assert.equal(h.inventory.inspect(id).rmi.charges,6);
  capture(h,'held-resume-gap-then-real-stow-and-rest');
});

test('light-to-sleep checks before sync and an explicit light tool drop allows the same period to continue',()=>{
  const {h,m,start}=lightWithTools();h.session.advanceTo(at(h)+1);const before=sleepBoundarySnapshot(h,m);
  assert.throws(()=>h.party.rests.activity(m.id,'sleep'),/execution gap: entering sleep with held items/);
  assert.deepEqual(sleepBoundarySnapshot(h,m),before);
  const q=h.session.quotes(m.id,{adapterId:'inventory:drop',itemId:'tools'})[0];assert(q);
  assert.deepEqual(sleepBoundarySnapshot(h,m),before,'a physical drop quote does not release the item or advance the rest');
  const actionId=h.run(m.id,{adapterId:'inventory:drop',itemId:'tools'});
  assert(h.session.audit().some(e=>e.actionId===actionId&&e.type==='completion'));
  assert.equal(h.inventory.inspect('tools').holder,null);assert.equal(h.inventory.inspect('tools').held,false);
  assert.equal(h.inventory.inspect('tools').zone,'bench');
  h.party.rests.activity(m.id,'sleep');assert.equal(m.actor.incapacitated,true);
  assert.equal(h.party.rests.state(m.id).active.startedAt,start);assert.equal(h.party.rests.state(m.id).active.interruptions,0);
  h.session.advanceTo(start+28800);assert.equal(h.finishRest(m.id).at,start+28800);
  assert.equal(h.inventory.inspect('tools').holder,null);capture(h,'light-sleep-gap-then-actual-drop');
});

test('direct begin sleep cannot bypass the held shield boundary, while an ordinary awake Short Rest keeps it equipped',()=>{
  const h=workshop(),m=member(h),before={state:h.party.rests.state(A),history:h.party.rests.history(),item:h.inventory.inspect('shield'),physical:h.inventory.forActor(A).read(),ac:m.actor.p.ac};
  for(const begin of [()=>h.beginRest(A),()=>h.party.rests.begin(A,'long'),()=>h.party.rests.begin(A,'short',{activity:'sleep'})]){
    assert.throws(begin,/execution gap: entering sleep with held items/);
    assert.deepEqual({state:h.party.rests.state(A),history:h.party.rests.history(),item:h.inventory.inspect('shield'),physical:h.inventory.forActor(A).read(),ac:m.actor.p.ac},before);
  }
  h.party.rests.begin(A,'short');assert.equal(m.actor.incapacitated,false);assert.equal(h.inventory.inspect('shield').held,true);
  h.session.advanceTo(3600);assert.equal(h.finishRest(A).kind,'short-rest');assert.equal(m.actor.p.ac,18);
  h.ownTurn(A);h.run(A,{adapterId:'inventory:stow',itemId:'shield'});assert.equal(at(h),3606);assert.equal(m.actor.p.ac,16);
  close(h);h.beginRest(A);assert.equal(m.actor.incapacitated,true);assert.equal(h.inventory.inspect('shield').held,false);
  capture(h,'direct-sleep-gap-does-not-disarm-short-rest');
});

test('an explicit light resume may keep tools and only a later sleep transition needs physical stowing',()=>{
  const {h,id,m}=lightWithTools();cast(h,id);const rested=h.party.rests.state(m.id).paused.rested;
  h.party.rests.resume(m.id,{activity:'light'});assert.equal(m.actor.incapacitated,false);assert.equal(h.inventory.inspect('tools').held,true);
  assert.equal(h.party.rests.state(m.id).active.rested,rested);assert.equal(h.party.rests.state(m.id).active.interruptions,1);
  h.run(m.id,{adapterId:'inventory:stow',itemId:'tools'});assert.equal(h.inventory.inspect('tools').holder,m.id);assert.equal(h.inventory.inspect('tools').held,false);
  h.party.rests.activity(m.id,'sleep');assert.equal(m.actor.incapacitated,true);
  const r=h.party.rests.state(m.id).active,due=at(h)+32400-r.rested;
  h.session.advanceTo(due);assert.equal(h.finishRest(m.id).at,due);assert.equal(h.inventory.inspect('tools').held,false);
  capture(h,'held-light-resume-then-explicit-stow');
});

test('a positive-HP target that would cross zero retains payment/dice and an explicit unresolved event gap',()=>{
  const {h,id}=fresh();equip(h,id);h.people.get('Fighter').actor.hp=1;
  const rng=h.dice.x;cast(h,id,1);
  assert.equal(h.inventory.inspect(id).rmi.charges,6);assert.notEqual(h.dice.x,rng);
  assert.equal(h.people.get('Fighter').actor.hp,1,'unresolved damage is not adjudicated as a harmless hit or synthetic death');
  const pending=h.records.find(x=>x.kind==='damage-event-gap');assert(pending?.paid);assert.equal(pending.hpAdjudicated,false);
  assert.equal(h.session.assessment().scorable,false);assert.match(h.session.assessment().executionFaults.at(-1).reason,/damage\/death event/);
  capture(h,'paid-zero-crossing-gap');
});

test('no private-charge oracle in Session quotes; insufficient actual activation spends its action, not fake charges',()=>{
  const {h,id}=fresh();equip(h,id);
  for(const n of [3,3,1])cast(h,id,n);
  if(!h.inventory.inspect(id).alive){assert.equal(h.world.inspect().history.findLast(x=>x.kind==='wand-paid').lastDie,1);return;}
  assert.equal(h.inventory.inspect(id).rmi.charges,0);h.ownTurn(A);
  const q=h.session.quotes(A,{adapterId:'rmi:cast',itemId:id,charges:1,targets:targets(1)})[0];assert(q);
  const action=h.session.start(q);assert(h.session.audit().some(e=>e.actionId===action&&e.type==='failure'&&!e.modelError));
  assert.equal(h.inventory.inspect(id).rmi.charges,0);
  assert.deepEqual(h.session.quotes(A,{adapterId:'rmi:cast',itemId:id,charges:1,targets:targets(1)}),[]);
  capture(h,'zero-charge-real-attempt');
});

test('three distinct item cap replaces the actual oldest item; unsupported known plan does not consume window',()=>{
  const h=workshop(),e=rest(h),plans=['Cap of Water Breathing|XDMG','Goggles of Night|XDMG','Alchemy Jug|XDMG'];
  assert.throws(()=>member(h).rmi.create(e,['Wand of Secrets|XDMG']),/execution gap/);
  assert.throws(()=>member(h).rmi.create(e,[...plans,W]),/at most three/);
  assert.throws(()=>member(h).rmi.create(e,[W,W]),/different/);
  const first=member(h).rmi.create(e,plans);assert(first.created.every(id=>h.inventory.inspect(id).alive));
  const e2=rest(h),next=member(h).rmi.create(e2,[W]);assert.equal(h.inventory.inspect(first.created[0]).alive,false);
  assert.equal(h.world.inspect().items.filter(x=>x.alive).length,3);assert(h.inventory.inspect(next.created[0]).alive);
  capture(h,'actual-oldest-capacity');
});

test('actual dawn recharges and is not an LR; repeated dawn cannot grant twice or disclose its private roll',()=>{
  const {h,id}=fresh();equip(h,id);cast(h,id,3);const before=h.inventory.inspect(id).rmi.charges;
  const dawn=h.world.calendarView();h.session.advanceTo(dawn.nextAt);
  const record=h.world.inspect().history.findLast(x=>x.kind==='dawn-recharge');
  assert.equal(h.inventory.inspect(id).rmi.charges,Math.min(7,before+record.die+1));
  const view=member(h).rmi.view().items.find(x=>x.id===id);assert.deepEqual([view.charges.min,view.charges.max],[6,7]);
  assert.equal(Object.hasOwn(view,'actualCharges'),false);
  assert.throws(()=>h.world.configureCalendar({origin:at(h),period:86400,sourceRef:'test:fake'}),/one initial/);
  capture(h,'actual-dawn-range-knowledge');
});

test('real long rest retains post-dawn partial charges instead of rebuilding a fresh Wand',()=>{
  const {h,id}=fresh({seed:1});equip(h,id);for(const n of [3,3,1])cast(h,id,n);
  assert(h.inventory.inspect(id).alive);assert.equal(h.inventory.inspect(id).rmi.charges,0);
  const actor=member(h).actor,e=rest(h),recharge=h.world.inspect().history.findLast(x=>x.kind==='dawn-recharge');
  assert(recharge&&recharge.after<7,'fixed seed exercises a genuinely partial recharge');
  assert.equal(h.inventory.inspect(id).rmi.charges,recharge.after);
  assert.equal(member(h).actor,actor);member(h).rmi.create(e,[]);
  assert.equal(h.inventory.inspect(id).rmi.charges,recharge.after);assert.equal(h.world.inspect().items.length,1);
  capture(h,'actual-lr-does-not-recharge-wand');
});

test('replayed calendar dawn is refused without a second die, charge gain or item mutation',()=>{
  const {h,id}=fresh();equip(h,id);cast(h,id,3);
  h.session.advanceTo(h.world.calendarView().nextAt);const before=h.inventory.inspect(id),rng=h.dice.x;
  h.session.schedule({adapterId:'rmi:world',sourceRef:'test:replayed-dawn',kind:'dawn',dawnId:'workshop-dawn-1',at:at(h)});
  h.session.advanceTo(at(h));assert.deepEqual(h.inventory.inspect(id),before);assert.equal(h.dice.x,rng);
  assert.equal(h.session.assessment().scorable,false);assert.match(h.session.assessment().executionFaults.at(-1).reason,/replayed dawn/);
});

test('creator death inside a real world event schedules expiry before a long advance can skip it',()=>{
  const {h,id}=fresh();equip(h,id);h.ownTurn(A);h.run(A,{adapterId:'inventory:give',itemId:id,to:'Fighter'});close(h);
  h.session.schedule({adapterId:'workshop:life-boundary',at:at(h)+1,person:A,sourceRef:'test:actual-native-death-field-boundary'});
  h.session.advanceTo(at(h)+1); // actual callback occurs inside Session's mutation boundary
  const timer=h.world.inspect().history.findLast(x=>x.kind==='creator-death-timer');assert(timer.days>=1&&timer.days<=4);
  h.ownTurn('Fighter');h.run('Fighter',{adapterId:'rmi:cast',itemId:id,charges:1,targets:['Barbarian','Rogue','Barbarian']});
  assert.equal(h.inventory.inspect(id).rmi.charges,6,'holder may still use the creator\'s live item during the real delay');
  const rng=h.dice.x;for(let i=0;i<5;i++)h.view('Fighter');assert.equal(h.dice.x,rng);
  assert(h.inventory.inspect(id).alive);h.session.advanceTo(timer.at-1);assert(h.inventory.inspect(id).alive);
  h.session.advanceTo(timer.at);assert.equal(h.inventory.inspect(id).alive,false);
  assert.equal(h.inventory.inspect(id).holder,null);assert.equal(h.session.assessment().scorable,true);capture(h,'actual-death-expiry');
});

test('zero HP is not a creator death and does not start a disappearance timer',()=>{
  const {h,id}=fresh();equip(h,id);h.ownTurn(A);h.run(A,{adapterId:'inventory:give',itemId:id,to:'Fighter'});close(h);
  member(h).actor.hp=0; // immediate native-state boundary; no death-save or cause is fabricated
  assert.equal(member(h).actor.dead,false);
  assert.equal(h.world.inspect().history.some(x=>x.kind==='creator-death-timer'),false);
  h.ownTurn('Fighter');h.run('Fighter',{adapterId:'rmi:cast',itemId:id,charges:1,targets:['Barbarian','Rogue','Barbarian']});
  assert.equal(h.inventory.inspect(id).rmi.charges,6);assert(h.inventory.inspect(id).alive);
  assert.equal(h.world.inspect().history.some(x=>x.kind==='creator-death-timer'),false);
});

test('last charge destruction preserves the paid spell and stops future use',()=>{
  const {h,id}=fresh({seed:5});equip(h,id);
  for(const n of [3,3,1])cast(h,id,n);
  const last=h.world.inspect().history.findLast(x=>x.kind==='wand-paid');assert.equal(last.lastDie,1);
  assert.equal(h.inventory.inspect(id).alive,false);assert.equal(h.records.filter(x=>x.kind==='magic-missile').length,3);
  h.ownTurn(A);assert.throws(()=>h.session.quotes(A,{adapterId:'rmi:cast',itemId:id,charges:1,targets:targets(1)}),/held Wand/);
  capture(h,'real-last-charge-destruction');
});

test('unknown creator incapacity is a non-action coverage gap, not a new action prohibition',()=>{
  const h=workshop(),e=rest(h);member(h).actor.incapacitated=true;
  assert.throws(()=>member(h).rmi.create(e,[W]),/consciousness provider/);
  assert.equal(h.world.inspect().items.length,0);member(h).actor.incapacitated=false;
  assert.equal(member(h).rmi.create(e,[W]).created.length,1);
});

test('holding tools after the actual LR finish cannot retroactively satisfy its creation trigger',()=>{
  const h=workshop();h.ownTurn(A);h.run(A,{adapterId:'inventory:stow',itemId:'shield'});
  const start=at(h);h.beginRest(A);h.session.advanceTo(start+28800);const e=h.finishRest(A);
  assert.throws(()=>member(h).rmi.create(e,[W]),/in hand at this rest finish/);
  h.ownTurn(A);h.run(A,{adapterId:'inventory:hold',itemId:'tools'});assert.equal(at(h),e.at);
  assert.throws(()=>member(h).rmi.create(e,[W]),/in hand at this rest finish/);
  assert.equal(h.world.inspect().items.length,0);
});

test('real sleep prevents held gifts; the final light phase can receive the actual tools before finish',()=>{
  const h=workshop();h.ownTurn(A);h.run(A,{adapterId:'inventory:give',itemId:'tools',to:'Fighter'});
  h.run(A,{adapterId:'inventory:stow',itemId:'shield'});const start=at(h);h.beginRest(A);
  assert.equal(member(h).actor.incapacitated,true);h.ownTurn('Fighter');
  assert.throws(()=>h.session.quotes('Fighter',{adapterId:'inventory:give',itemId:'tools',to:A}),/no current physical/);
  assert.equal(h.inventory.inspect('tools').holder,'Fighter');
  h.session.advanceTo(start+21600);h.light(A);assert.equal(member(h).actor.incapacitated,false);
  h.ownTurn('Fighter');h.run('Fighter',{adapterId:'inventory:give',itemId:'tools',to:A});
  h.session.advanceTo(start+28800);const e=h.finishRest(A);assert.equal(member(h).rmi.create(e,[W]).created.length,1);
});

test('a prior-turn shield completion does not consume the new turn free interaction',()=>{
  const {h,id}=fresh();h.ownTurn(A);h.run(A,{adapterId:'inventory:hold',itemId:'shield'});
  assert.equal(member(h).actor.p.ac,18);h.ownTurn(A);const before=at(h);
  h.run(A,{adapterId:'inventory:stow',itemId:'tools'});assert.equal(at(h),before);
  h.run(A,{adapterId:'inventory:take',itemId:id});assert.equal(at(h),before+6,'second object uses its actual Utilize action');
  assert.equal(h.inventory.forActor(A).read().freeHand,false);
});

test('stale activation after a real handoff cannot spend or duplicate the item',()=>{
  const {h,id}=fresh();equip(h,id);h.ownTurn(A);
  const q=h.session.quotes(A,{adapterId:'rmi:cast',itemId:id,charges:1,targets:targets(1)})[0];
  h.run(A,{adapterId:'inventory:give',itemId:id,to:'Fighter'});
  assert.throws(()=>h.session.start(q),/stale/);assert.equal(h.inventory.inspect(id).rmi.charges,7);
  assert.equal(h.inventory.inspect(id).holder,'Fighter');
});

process.on('exit',()=>{if(traceFile)writeFileSync(traceFile,JSON.stringify(traces,null,2)+'\n');});

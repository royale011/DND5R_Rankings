import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const dir=pathToFileURL(process.argv[2]+'/'),load=n=>import(new URL(n+'.mjs',dir));
const {openEvacuation,summarizeRun}=await load('evacuation'),{decide}=await load('evacuation_policy');
const card=JSON.parse(readFileSync(new URL('card.json',dir))),{Actor}=await load('../'+card.native+'/adventure/native');
const crossings=r=>r.actions.filter(a=>a.method==='spell:Plane Shift');
function play(h){const actor=h.member.actor;assert.ok(actor instanceof Actor);
  for(;;){const {declaration}=decide(h.view());if(!declaration)break;h.complete(declaration);assert.equal(h.member.actor,actor);}
  const r=h.result();assert.equal(r.assessment.scorable,true);assert.equal(r.publishable,false);assert.equal(r.sourceCoverage.complete,false);
  assert.equal(r.objective.total,1000);assert.deepEqual(r.objective.delivered,r.actual.delivered);assert.equal(r.actual.value,r.actual.delivered.length/1000);
  return r;
}
const full=openEvacuation(),{member}=full,{actor}=member;
assert.equal(actor.p.cls,'Cleric');assert.equal(actor.p.level,20);assert.ok(actor.prepared.has('Plane Shift'));assert.ok(member.access().prepared.includes('Plane Shift'));
const ordinary=member.sourceInventory.find(g=>g.resource==='Plane Shift' && g.basis==='class-list' && g.families.includes('slot'));
assert.ok(ordinary && member.access().grants.some(g=>g.id===ordinary.grantId));
assert.equal(full.initial.di,true);assert.equal(full.initial.diLongRests,0);
const before=actor.slots.slice(),first=decide(full.view());assert.equal(first.declaration.adapterId,'assemble');
assert.equal(first.prediction.kind,'forecast-only');assert.equal(full.result().actual.delivered.length,0);
full.complete(first.declaration);
const cast=decide(full.view()).declaration,{session}=full;
const [ticket]=session.quotes(member.id,cast),[stale]=session.quotes(member.id,cast);
assert.equal(ticket.cost.route,'slot');assert.equal(ticket.cost.grantId,ordinary.grantId);assert.equal(ticket.cost.cast.components.materials[0].minCp,25000);
assert.throws(()=>session.quotes(member.id,{...cast,grantId:'invented'}));
const started=session.now;session.start(ticket);assert.throws(()=>session.start(stale));assert.equal(actor.slotTurn,true);
assert.equal(member.io.enumerate({claim:{spell:'Plane Shift',route:'slot',grantId:ordinary.grantId}},member.io.snapshot()).length,0,'native per-turn slot limit');
const concurrent=full.view().attempts.find(a=>a.route==='grand');if(concurrent){const [q]=session.quotes(member.id,concurrent);assert.throws(()=>session.start(q),/occupied/);}
session.schedule({at:started+6,adapterId:'turn-boundary',sourceRef:'test:elapsed-turn'});session.advanceTo(started+5);assert.equal(session.position(member.id).at,'origin-circle');assert.equal(actor.slotTurn,true);
session.advanceTo(started+6);assert.equal(actor.slotTurn,false);assert.equal(session.position(member.id).at,'haven-circle');
const r=play(full),casts=crossings(r),paid=casts.filter(a=>a.cost.slotRank!==null);
assert.ok(casts.length>=5,'later legal return AND outward crossing');assert.ok(casts.slice(3).some(a=>a.declaration.passengers.length>0));
assert.equal(casts.at(-1).declaration.destination,'haven-circle');assert.equal(paid.length,before.slice(6).reduce((a,b)=>a+b,0));
for(let i=0;i<before.length;i++)assert.equal(actor.slots[i],before[i]-paid.filter(a=>a.cost.slotRank===i+1).length);
assert.ok(actor.slots.slice(6).every(n=>n===0));assert.equal(actor.di,false);assert.ok(r.final.diLongRests>=2 && r.final.diLongRests<=8);
const grand=casts.filter(a=>a.cost.route==='grand');assert.equal(grand.length,1);
assert.deepEqual(grand[0].cost.cast.recoveryRule.dice,{number:2,faces:4});assert.ok(grand[0].cost.cast.castingSourceRefs.some(ref=>ref.name==='Wish'));
assert.equal(r.printRef.name,'Plane Shift');assert.equal(r.purpose,'regression-scope');assert.deepEqual(r.final.recipes['origin-circle'],[]);
const assemblies=r.actions.filter(a=>a.method==='assemble').map(a=>a.effects[0].ids),out=casts.filter(a=>a.declaration.destination==='haven-circle');
assert.deepEqual(out.map(a=>a.declaration.passengers),assemblies);assert.deepEqual(assemblies.flat(),r.actual.delivered);assert.equal(new Set(assemblies.flat()).size,assemblies.flat().length);
for(const a of casts){assert.equal(a.elapsed,6);assert.equal(a.paid,true);assert.deepEqual(a.effects[0].ids,[member.id,...a.declaration.passengers]);assert.ok(a.effects[0].loads.some(l=>l.id==='haven-fork' && l.units===0));}
assert.equal(r.elapsed,6*r.actions.filter(a=>a.method!=='preparation-rest').length);

for(const forks of ['outward-only','unheld-return','cheap-return']){
  const h=openEvacuation({forks}),s=h.view().observation.own.state;
  assert.ok(s.recipes['haven-circle'].some(r=>r.route==='slot'));assert.ok(!s.recipes['origin-circle'].some(r=>r.route==='slot'));
  const result=play(h),legs=crossings(result);assert.deepEqual(legs.map(x=>x.cost.route),['slot','grand','slot']);
  assert.deepEqual(legs[1].cost.cast.components,{verbal:true,somatic:false,materials:[]});assert.equal(result.actual.delivered.length,16);
  assert.ok(h.member.actor.slots.slice(6).some(n=>n>0));assert.equal(result.final.recipes['origin-circle'].length,0);
}
const noFork=play(openEvacuation({forks:'none'}));assert.deepEqual(crossings(noFork).map(x=>x.cost.route),['grand']);assert.equal(noFork.actual.delivered.length,8);
const limited=openEvacuation({horizon:10});
assert.equal(decide(limited.view()).declaration,null,'forecast must include assembly/cast/intake time');
const original=limited.member.actor.slots.slice();
limited.complete(limited.view().attempts.find(x=>x.adapterId==='assemble'));
limited.complete(limited.view().attempts.find(x=>x.adapterId==='spell:Plane Shift'&&x.route==='slot'));
assert.equal(limited.result().elapsed,10);assert.equal(limited.result().actual.delivered.length,0);
assert.equal(limited.member.actor.slots.reduce((a,b)=>a+b),original.reduce((a,b)=>a+b)-1);

// Identical private-variant prefixes including proposals and policy forecasts.
const variants=['open','refusing','five-places'].map(receiver=>openEvacuation({receiver}));
for(;;){const views=variants.map(h=>h.view());assert.deepEqual(views[0],views[1]);assert.deepEqual(views[1],views[2]);
  const ds=views.map(decide);assert.deepEqual(ds[0],ds[1]);assert.deepEqual(ds[1],ds[2]);
  variants.forEach((h,i)=>h.complete(ds[i].declaration));if(ds[0].declaration.adapterId==='intake')break;
}
for(const [h,n] of [[variants[1],0],[variants[2],5]]){
  const result=play(h);assert.equal(result.actual.delivered.length,n);assert.equal(result.receipts[0].refused.length,8-n);assert.equal(crossings(result).length,1);
  for(const id of result.receipts[0].refused)assert.equal(h.session.position(id).at,'haven-circle');
  for(const id of result.actual.delivered)assert.equal(h.session.position(id).at,'receiving-hall');
}
// The second intake, not a forecast or the initial stock, reveals the loss.
const normal=openEvacuation(),diverted=openEvacuation({receiver:'late-diversion'});
while(diverted.result().receipts.length<2){
  assert.deepEqual(diverted.view(),normal.view());
  const choice=decide(normal.view());
  assert.deepEqual(choice,decide(diverted.view()));
  for(const h of [diverted,normal])h.complete(choice.declaration);
}
const received=play(diverted);
assert.deepEqual(received.receipts.map(b=>b.accepted.length),[8,3]);
assert.equal(summarizeRun(received).crossings,3);
assert.equal(summarizeRun(received).measurement.value,11/1000);
assert.equal(summarizeRun({...received,assessment:{scorable:false}}).measurement.value,null);
assert.equal(play(openEvacuation({horizon:18})).actual.value,0);
assert.equal(play(openEvacuation({horizon:19})).actual.value,8/1000);

const repeat=openEvacuation({receiver:'five-places',reentryDrill:true});
while(!repeat.view().attempts.some(a=>a.adapterId==='recheck'))repeat.complete(decide(repeat.view()).declaration);
const drill=repeat.view().attempts.find(a=>a.adapterId==='recheck'),[again]=drill.passengers;
repeat.complete(drill);assert.equal(repeat.session.position(again).at,'haven-circle');
assert.equal(repeat.result().actual.delivered.length,4); // current location, not historical arrivals
const twice=play(repeat);assert.equal(twice.receipts.flatMap(r=>r.accepted).filter(n=>n===again).length,2);
assert.equal(twice.actual.delivered.length,5);assert.deepEqual(twice.actions.filter(a=>a.method==='intake').at(-1).delivered,[]);

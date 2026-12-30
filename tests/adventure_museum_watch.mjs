import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const load=name=>import(pathToFileURL(`${process.argv[2]}/${name}.mjs`));
const {openMuseum}=await load('museum'), {shelter,take}=await load('museum_script');
const open=(condition='gala',seed=2)=>openMuseum({condition,seed});
const view=(p,id)=>p.view(id).observation.visible;
const menu=(p,id,method)=>p.view(id).attempts.filter(a=>a.adapterId===method);
const events=(r,id,type='world')=>r.events.filter(e=>e.adapterId===id&&e.type===type);
const act=(p,id,method,match)=>assert.ok(take(p,id,method,match),`${id} cannot ${method} at ${p.now()}`);
const walk=(p,id,to)=>act(p,id,'walk',d=>d.to===to);
const moves=(r,id)=>r.events.flatMap(e=>(e.effects??[]).filter(x=>x.kind==='transfer'&&x.ids.includes(id)).map(x=>[e,x]));
function verify(r,handoff,escape){
  assert.equal(r.encounter,null);assert.equal(r.at,14400);assert.deepEqual(r.assessment.executionFaults,[]);
  assert.deepEqual(r.goals.parts.map(p=>[p.id,p.weight,p.value]),[['handoff',[75,1],handoff],['escape',[25,1],escape]]);
  assert.equal(r.goals.value,(handoff ? .75 : 0)+(escape ? .25 : 0));assert.equal(r.goals.ranking_eligible,false);
}

// A normal rotation: only the fourth PC is in V9 at arrival. No alarm or
// detection declaration by the controller is required to produce a challenge.
const pursuit=open(), q=pursuit.player, [a,b,c,d]=q.ids;
assert.deepEqual(q.view(a),open('late-contact').player.view(a));
shelter(q);q.wait(7218);walk(q,d,'ore');
assert.equal(view(q,d).challenged,true);assert.equal(view(q,b).challenged,false);
assert.deepEqual(view(q,d).guards,['ore-guard']);assert.deepEqual(view(q,b).guards,[]);
walk(q,d,'bay');walk(q,d,'street');walk(q,d,'alley');q.wait(7254);
let r=pursuit.result();assert.deepEqual(r.assessment.executionFaults,[]);
assert.deepEqual(events(r,'watch-intercept').map(e=>[e.information[0].target,e.information[0].mode,e.information[0].trail]),[[d,'follow','bay']]);
assert.ok(moves(r,'ore-guard').some(([e,x])=>e.at===7242&&x.from==='ore'&&x.to==='bay'));
assert.ok(!moves(r,'ore-guard').some(([,x])=>x.to==='street'));
assert.ok(!r.checks.some(x=>x.method==='evade'));
assert.equal(r.alarm,false);

// V9 noise draws an actual local guard without activating V13 or diverting Dannell.
const glass=open(), g=glass.player;shelter(g);walk(g,a,'ore');act(g,a,'observe');act(g,a,'break-case');
r=glass.result();assert.equal(r.locked,false);assert.equal(r.alarm,false);
assert.deepEqual(events(r,'watch-disturbance').map(e=>e.information[0].origin),['glass']);
assert.equal(r.recipient.at,'alley');assert.equal(view(g,a).challenged,false);
walk(g,a,'bay');g.wait(7254);r=glass.result();
assert.ok(events(r,'guard-step').some(e=>e.information[0]?.phase==='investigating'&&e.information[0].to==='ore'));
assert.equal(events(r,'contact-leave').length,0);

// Touching the locked wing door rings the ward even though crossing fails.
// The vent does not ring it again. Later, a guard opens the locked door and
// bypasses the ward, on a separate movement leg following the witnessed exit.
const ward=open(), w=ward.player;shelter(w);walk(w,a,'gallery');act(w,a,'snatch');act(w,a,'wing-door');
r=ward.result();assert.equal(r.locked,true);assert.equal(r.alarm,true);
assert.equal(r.participants[0].position.at,'gallery');assert.equal(view(w,b).wardBell,false);
assert.ok(events(r,'wing-door','failure').some(e=>e.elapsed===6&&!e.modelError));
const bell=events(r,'watch-disturbance').find(e=>e.information[0].origin==='ward');
const dispatch=bell.information[0];assert.equal(bell.at,7212);assert.ok(dispatch.roll>=1&&dispatch.roll<=3);
assert.equal(dispatch.dispatched.length,dispatch.nearby.length+dispatch.roll);
assert.equal(bell.effects.length,0); // no guard jumps across the map on the ring
act(w,a,'climb-vent');assert.equal(view(w,a).at,'predators');w.wait(7242);r=ward.result();
assert.ok(events(r,'guard-step').some(e=>e.at===7242&&e.information[0]?.pass&&e.information[0]?.lockPermission));
assert.equal(events(r,'watch-disturbance').filter(e=>e.information[0].origin==='ward').length,1);
assert.deepEqual(moves(r,'recipient').map(([,x])=>[x.from,x.to]),[['alley','quill-entry'],['quill-entry','quill-room']]);
assert.equal(r.object.holder,a);
assert.equal(r.participants.filter(x=>x.detained).length,0);

// This time a guard is already physically in V12; it is in addition to the roll.
const local=open(), l=local.player;shelter(l);l.wait(7218);walk(l,a,'gallery');l.wait(7230);
act(l,a,'wing-door');r=local.result();
const heard=events(r,'watch-disturbance')[0].information[0];
assert.deepEqual(heard.nearby,['predators-guard']);
assert.equal(heard.dispatched.length,heard.roll+1);
assert.equal(view(l,a).wardBell,true);assert.equal(view(l,b).wardBell,false);

// All four native PCs move separately; the companion must actually take
// custody before becoming the one who may hand the egg to Dannell.
function extraction(condition='gala',leaveFourth=false){
  const t=open(condition),p=t.player;shelter(p);
  for(const id of (leaveFourth?[b,c]:[b,c,d]))walk(p,id,'street');
  p.wait(7218);walk(p,a,'gallery');
  while(menu(p,a,'unlatch').length)act(p,a,'unlatch');
  act(p,a,'lift');walk(p,a,'bay');walk(p,a,'street');
  act(p,a,'observe');act(p,a,'pass-egg',x=>x.to===b);
  assert.equal(t.result().object.holder,b);
  return t;
}
const successful=extraction(), s=successful.player;
for(const id of s.ids)walk(s,id,'alley');
assert.deepEqual(menu(s,b,'receipt'),[]);act(s,a,'observe');assert.deepEqual(menu(s,b,'receipt'),[]);
act(s,b,'observe');assert.deepEqual(menu(s,a,'receipt'),[]);act(s,b,'receipt');s.wait(14400);
r=successful.result();verify(r,true,true);
assert.deepEqual(r.participants.map(p=>p.position.at),Array(4).fill('alley'));
assert.deepEqual(events(r,'receipt','completion').map(e=>[e.actorId,e.effects[0].at,e.elapsed,e.payment]),[[b,'alley',12,null]]);
assert.equal(r.watch.crystal.holder,'recipient');assert.equal(r.shell,'boxed');
assert.equal(r.events.filter(e=>e.type==='rest-recovery'&&e.recovery.method==='Actor.rest').length,4);
for(const id of s.ids)assert.ok(moves(r,id).some(([e,x])=>e.actorId===id&&x.to==='alley'));

// A fourth companion's custody and physical escort to the watch do not erase
// the real carrier's completed handoff. Arrival at the watch is not intake.
const arrest=extraction('gala',true), p=arrest.player;
for(const id of [a,b,c])walk(p,id,'alley');act(p,b,'observe');act(p,b,'receipt');
p.wait(7452);walk(p,d,'gallery');assert.equal(view(p,d).challenged,true);
act(p,d,'surrender');assert.equal(arrest.result().participants[3].detained,false);
p.wait(14400);r=arrest.result();verify(r,true,false);
assert.deepEqual(r.participants.map(x=>[x.position.at,x.detained]),[['alley',false],['alley',false],['alley',false],['watch',true]]);
const escort=moves(r,d).filter(([e])=>e.adapterId==='guard-step');
assert.deepEqual(escort.map(([,x])=>[x.from,x.to]),[['gallery','bay'],['bay','street'],['street','watch-door'],['watch-door','watch']]);
assert.ok(escort.every(([e],i)=>i===0||e.at===escort[i-1][0].at+6));
assert.equal(events(r,'watch-intake')[0].at,escort.at(-1)[0].at+6);

function meet(){
  const t=extraction('late-contact'),p=t.player;
  for(const id of p.ids)walk(p,id,'alley');act(p,b,'observe');assert.deepEqual(menu(p,b,'receipt'),[]);
  walk(p,b,'quill-entry');assert.deepEqual(menu(p,b,'receipt'),[]);
  walk(p,b,'quill-room');act(p,b,'observe');assert.equal(menu(p,b,'receipt').length,1);
  return t;
}
// Same escort and carrier at the actual backup desk: one second separates
// receipt from missing the live receiving window. Departure wins ties.
const early=meet(), ep=early.player;ep.wait(7367);act(ep,b,'receipt');ep.wait(14400);
r=early.result();verify(r,true,true);assert.equal(events(r,'receipt','completion')[0].effects[0].at,'quill-room');
const late=meet(), lp=late.player;lp.wait(7368);act(lp,b,'receipt');
r=late.result();assert.equal(r.object.holder,b);assert.equal(r.recipient.at,'quill-room');
assert.equal(r.watch.reception,'in-transit');assert.equal(r.observedHandoff,false);
assert.ok(events(r,'receipt','failure').some(e=>e.at===7380&&e.elapsed===12&&!e.modelError));
act(lp,b,'set-down-egg');walk(lp,b,'quill-entry');walk(lp,b,'alley');lp.wait(14400);
r=late.result();verify(r,false,true);assert.equal(r.shell,'hatched');assert.equal(r.object.at,'quill-room');
assert.equal(r.object.holder,null);assert.equal(r.recipient.at,'contact-away');
assert.ok(r.participants.every(x=>x.outsideAtEvaluation));

// Staying beside the unboxed egg hits a source-backed gap at 22:30.
const pulse=meet();pulse.player.wait(14400);r=pulse.result();
assert.equal(r.at,9000);assert.equal(r.encounter.status,'unsupported-egg-pulse');
assert.deepEqual(r.encounter.actors,[b]);assert.equal(r.goals.value,null);
assert.deepEqual(r.assessment.executionFaults,[]);

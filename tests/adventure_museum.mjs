import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const load=(dir,module)=>import(pathToFileURL(`${dir}/${module}.mjs`));
const regular=process.argv[2],novice=process.argv[3];
const {openMuseum}=await load(regular,'museum'),{openMuseum:firstLevel}=await load(novice,'museum');
const {shelter,take,deliver,play}=await load(regular,'museum_script');
const view=(p,id)=>p.view(id).observation, menu=(p,id,method)=>p.view(id).attempts.filter(d=>d.adapterId===method);
const act=(p,id,method,match)=>assert.ok(take(p,id,method,match),`${id} cannot ${method} at ${p.now()}`);
const walk=(p,id,to)=>act(p,id,'walk',d=>d.to===to);
const events=(r,id,type)=>r.events.filter(e=>e.adapterId===id&&e.type===type);
function goals(r,value,handoff,escape){
  assert.equal(r.encounter,null);assert.equal(r.at,14400);assert.deepEqual(r.assessment.executionFaults,[]);
  assert.deepEqual(r.goals.parts.map(p=>[p.id,p.weight,p.value]),[['handoff',[75,1],handoff],['escape',[25,1],escape]]);
  assert.equal(r.goals.value,value);assert.equal(r.goals.status,'verified');assert.equal(r.goals.ranking_eligible,false);assert.equal(r.publishable,false);
}
const playRoute=(route,condition='gala',seed=1,options={})=>{const t=openMuseum({seed,condition});play(t.player,{route,...options});return t.result();};
const swap=playRoute('swap');goals(swap,1,true,true);
assert.equal(swap.alarm,false);assert.equal(swap.jade.at,'gallery');assert.equal(swap.jade.holder,null);
assert.deepEqual(events(swap,'swap','completion')[0].effects.map(e=>[e.entityId,e.fromHolder,e.toHolder]),[['jade','rogue-1',null],['murkmire-egg',null,'rogue-1']]);
assert.ok(swap.checks.find(c=>c.method==='swap'&&c.dc===10&&c.success));
assert.equal(events(swap,'break-case','completion').length,1);
assert.equal(events(swap,'patrol-arrives','world')[0].information[0].target,null);
const vent=playRoute('vent');goals(vent,1,true,true);assert.ok(vent.locked);assert.equal(vent.recipient.at,'annex');
assert.ok(events(vent,'climb-vent','completion')[0].effects[0].loads.some(l=>l.id===vent.object.id));
assert.ok(vent.checks.some(c=>c.method==='wall'&&c.dc===12&&c.success));
// The route diagnostic is not the contract: the fourth actor stays in hiding, free.
const left=playRoute('quiet','gala',924,{leaveBehind:true});goals(left,1,true,true);assert.equal(left.diagnostic.everyoneOut,false);assert.equal(left.participants.at(-1).position.at,'bay');
const missed=playRoute('window','late-contact',924);goals(missed,.25,false,true);assert.equal(missed.shell,'hatched');assert.equal(missed.object.holder,'rogue-1');

// Actual holdout: approach time AND signal delay, not a different RNG stream.
// The nearby companion doesn't acquire the observer's V9 clue for free.
function ore(condition,seed){const t=openMuseum({condition,seed}),p=t.player,[a,b]=p.ids;
  shelter(p);walk(p,b,'ore');walk(p,a,'ore');assert.deepEqual(menu(p,a,'break-case'),[]);act(p,a,'observe');
  assert.ok(view(p,a).facts.some(f=>f.predicate==='matchesStone'));assert.deepEqual(menu(p,b,'break-case'),[]);
  assert.deepEqual(menu(p,a,'swap'),[]);act(p,a,'break-case');return t;}
const far=ore('gala',3),near=ore('near-watch',3),a=near.player.ids[0];
assert.deepEqual(near.player.view(a),far.player.view(a));
for(const t of [far,near])act(t.player,a,'take-jade');
assert.equal(view(far.player,a).visible.challenged,false);assert.equal(view(near.player,a).visible.challenged,true);
const before=near.player.now();act(near.player,a,'evade',d=>d.to==='bay');
const failed=near.result();assert.equal(near.player.now(),before+6);assert.equal(failed.encounter,null);
assert.ok(events(failed,'evade','failure').some(e=>e.modelError===false));assert.equal(failed.jade.holder,a);
assert.equal(failed.participants[0].detained,false);assert.equal(failed.participants[0].position.at,'ore');
near.player.wait(14400);const fight=near.result();assert.equal(fight.at,before+12);assert.equal(fight.encounter.status,'unsupported-combat-continuation');
assert.deepEqual(fight.encounter.actors,[a]);assert.equal(fight.goals.value,null);assert.equal(fight.goals.status,'incomplete');assert.equal(fight.goals.scorable,false);
assert.ok(fight.goals.parts.every(p=>p.value===null));assert.deepEqual(fight.assessment.executionFaults,[]);
const evade=ore('near-watch',1);act(evade.player,a,'take-jade');act(evade.player,a,'evade',d=>d.to==='bay');
assert.equal(view(evade.player,a).visible.at,'bay');assert.equal(view(evade.player,evade.player.ids[1]).visible.at,'ore');

// Two ordinary turns out of sight, no Stealth roll: the guard witnesses ore
// -> bay, but is still in ore when the target leaves bay for the street.
// This is the corner layout, NOT a pursuit down a continuous visible corridor.
const corner=openMuseum({condition:'near-watch',seed:1}),c=corner.player;
shelter(c);for(const id of c.ids.slice(1))walk(c,id,'street');walk(c,a,'ore');act(c,a,'observe');act(c,a,'break-case');
for(const to of ['bay','street','quay'])walk(c,a,to);c.wait(14400);const lost=corner.result();goals(lost,.25,false,true);
assert.equal(events(lost,'patrol-arrives','world')[0].information[0].target,a);
assert.deepEqual(events(lost,'intercept','world').map(e=>[e.information[0].mode,e.effects[0].from,e.effects[0].to]),[['follow','ore','bay']]);
assert.equal(lost.guards['ore-guard'].phase,'watching');assert.equal(lost.guards['ore-guard'].position.at,'bay');assert.equal(lost.participants[0].position.at,'quay');

// Movement already declared from the other side revalidates after the slam.
// The guard spends a separate interval securing one surrender and the item.
const arrest=openMuseum({condition:'near-watch',seed:1}),p=arrest.player,[holder,second,third]=p.ids;
shelter(p);walk(p,third,'street');walk(p,third,'quay');walk(p,holder,'gallery');
const snatch=p.start(holder,menu(p,holder,'snatch')[0]);p.start(second,menu(p,second,'walk').find(d=>d.to==='gallery'));p.wait(snatch);
assert.ok(arrest.result().locked);assert.deepEqual(menu(p,holder,'walk'),[]);assert.deepEqual(menu(p,second,'walk').filter(d=>d.to==='gallery'),[]);
assert.ok(events(arrest.result(),'walk','failure').some(e=>e.actorId===second&&e.elapsed===6&&!e.modelError));
assert.equal(arrest.result().object.holder,holder);assert.deepEqual(menu(p,holder,'surrender'),[]);p.wait(snatch+6);
assert.equal(view(p,holder).visible.challenged,true);assert.deepEqual(menu(p,second,'surrender'),[]);act(p,holder,'surrender');
assert.equal(arrest.result().object.holder,holder);assert.equal(arrest.result().participants[0].detained,false);
p.wait(snatch+18);let held=arrest.result();assert.equal(held.object.holder,'wing-guard');assert.equal(held.object.at,'gallery');assert.deepEqual(p.view(holder).attempts,[]);
p.wait(14400);held=arrest.result();goals(held,0,false,false);assert.equal(held.object.at,'watch');assert.equal(held.object.holder,'wing-guard');
assert.deepEqual(held.participants.map(x=>[x.position.at,x.detained]),[['watch',true],['bay',false],['quay',false],['bay',false]]);
assert.equal(held.initial[holder].hp,held.participants[0].state.hp);
const restReceipts=held.rests.filter(e=>e.type==='recovery-applied').map(e=>e.event);
assert.deepEqual(restReceipts.map(e=>[e.actorId,e.kind,e.at]),p.ids.map(id=>[id,'short-rest',7200]));

// Real first-level native HP and a rolled fall. Only a co-located free actor
// can recover the dropped egg. A remote guard doesn't confiscate it.
function fallTrial(recover){const t=firstLevel({condition:'near-watch',seed:1}),p=t.player,[a,b,c,d]=p.ids;shelter(p);
  for(const id of [b,c,d])walk(p,id,'street');walk(p,a,'gallery');act(p,a,'snatch');act(p,a,'break-window');
  assert.equal(view(p,a).visible.challenged,true);act(p,a,'jump-window');const down=t.result();assert.ok(down.initial[a].hp>0);assert.equal(down.participants[0].state.hp,0);
  assert.deepEqual(p.view(a).attempts,[]);assert.equal(down.participants[0].detained,false);assert.equal(down.object.at,'street');assert.equal(down.object.holder,null);
  assert.deepEqual(events(down,'dropped-load','world')[0].effects.map(e=>[e.entityId,e.fromHolder,e.toHolder]),[[down.object.id,a,null]]);
  if(recover){act(p,b,'recover-egg');walk(p,b,'quay');deliver(p,b);}
  p.wait(14400);const r=t.result();assert.equal(r.participants[0].state.hp,0);assert.equal(r.participants[0].position.at,'watch');
  assert.deepEqual(r.participants.map(x=>x.detained),[true,false,false,false]);
  assert.deepEqual(events(r,'intercept','world').map(e=>e.information[0].mode),['follow','custody']);return r;}
const recovered=fallTrial(true);goals(recovered,.75,true,false);assert.equal(recovered.object.holder,'recipient');assert.equal(recovered.recipient.at,'annex');
assert.equal(events(recovered,'receipt','completion')[0].actorId,second);
const dropped=fallTrial(false);goals(dropped,0,false,false);assert.equal(dropped.object.at,'street');assert.equal(dropped.object.holder,null);

// A downed bearer continues making real native death saves during pursuit,
// custody and the remaining night. The same source seed determines the fall,
// the saves, and any 1d4-hour stabilization recovery; none are fixtures.
function lifeTrial(seed){const t=firstLevel({condition:'near-watch',seed}),p=t.player,[a,b,c,d]=p.ids;shelter(p);
  for(const id of [b,c,d])walk(p,id,'street');walk(p,a,'gallery');act(p,a,'snatch');act(p,a,'break-window');act(p,a,'jump-window');
  assert.equal(t.result().participants[0].state.hp,0);act(p,b,'recover-egg');walk(p,b,'quay');deliver(p,b);p.wait(14400);return t.result();}
const stabilized=recovered.information.filter(e=>e.kind==='death-save');
assert.equal(stabilized.length,5);assert.deepEqual(stabilized.map(e=>e.at),[7248,7254,7260,7266,7272]);
assert.deepEqual(stabilized.at(-1).after,{hp:0,dead:false,stable:true,successes:0,failures:0});
const fatal=lifeTrial(4);assert.equal(fatal.goals.value,null);assert.equal(fatal.at,7266);assert.match(fatal.encounter.reason,/death/);
assert.equal(fatal.information.filter(e=>e.kind==='death-save').at(-1).after.dead,true);
const twenty=lifeTrial(12);assert.equal(twenty.participants[0].state.hp,1);assert.equal(twenty.goals.value,null);
assert.equal(twenty.information.filter(e=>e.kind==='death-save').length,1);assert.match(twenty.encounter.reason,/able non-surrendering/);
const awoke=lifeTrial(14);goals(awoke,.75,true,false);assert.equal(awoke.participants[0].state.hp,1);assert.equal(awoke.participants[0].detained,true);
const scheduled=awoke.information.find(e=>e.kind==='stable-recovery-scheduled'),woke=awoke.information.find(e=>e.kind==='stable-recovery');
assert.equal(scheduled.hours,1);assert.equal(woke.at,scheduled.at+3600);assert.equal(woke.at,scheduled.due);

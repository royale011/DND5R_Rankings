import assert from 'node:assert/strict';
import test from 'node:test';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';

const load=file=>import(pathToFileURL(resolve(process.argv[2],'adventure',file+'.mjs')));
const {openBreach,openRestoration}=await load('breach');
const {Actor}=await load('native');
const {chooseBreach,runProtectedTrip}=await load('breach_policy');
const {cardContract}=await load('breach_contract');
const {PCs,doctor,mother,foe,hammock,spare,shard,dusk,toBasket,toMonastery,danger,home,basket,tepui,bays}=await load('breach_geometry');
const A='Bard', F='Fighter', R='Rogue', W='Wizard';
const act=(h,id,adapterId,args={})=>h.seat(id).act({adapterId,...args});
const choose=(h,id)=>{const seat=h.seat(id),d=chooseBreach(seat.view());return d?seat.act(d):null;};
const actions=(h,op)=>h.authority.session.audit().filter(e=>e.type==='completion'&&e.adapterId===op);
const clock=(h,round)=>h.advance(dusk+6*round);
const cross=(h,id,itemId=hammock)=>act(h,id,'cross',{itemId});
const step=(h,id,to)=>act(h,id,'step',{to});
const fold=(h,id=doctor,itemId=hammock)=>act(h,id,'fold',{itemId});
const unfold=(h,to=danger)=>act(h,doctor,'unfold',{itemId:hammock,to});
const state=(h,id)=>h.authority.actors.get(id).actor;
const mouth=h=>h.report().passages[0];
const arrived=6+toBasket, monastery=arrived+6+toMonastery;
function assemble(h,{handoff=true}={}){
  for(const id of PCs)choose(h,id);h.advance(6);
  for(const id of PCs)assert.equal(choose(h,id).due,arrived);
  h.advance(arrived);choose(h,A);choose(h,mother);h.advance(arrived+6);
  for(const id of PCs)assert.equal(choose(h,id).due,monastery);
  h.advance(monastery);if(handoff)choose(h,A);return h;
}
function dance(h,r,guard=true){clock(h,r);if(guard)choose(h,F);return choose(h,doctor);}
function opening(h){for(let i=0;i<3;i++)dance(h,i);clock(h,3);return h;}
function passageGroup(h){for(const id of PCs){assert.equal(choose(h,id).status,'completion');assert.equal(choose(h,id).status,'completion');}}
function finish(h,values){h.advance(h.deadline);const r=h.report();assert.equal(r.rankEligible,false);assert.equal(r.regionalCure,false);
  assert.equal(r.objectives.status,'verified',JSON.stringify(r.objectives));assert.deepEqual(r.objectives.parts.map(p=>p.value),values);
  assert.deepEqual(r.objectives.executionFaults,[]);return r;}

test('playable protected trip: party identity, physical provenance, contested turns, D1 and later Magic action',()=>{
  const h=openBreach(),token=h.inventory.evidenceIdentity(hammock);
  assert.equal(cardContract('3D').criteriaRevision.id,'3D-open-in-window-v2');
  assert.equal(cardContract('3D').criteriaRevision.executionBound,false);
  assert.deepEqual(h.authority.session.verificationHeader().groups['danger-team'],PCs);
  assert.deepEqual(h.authority.session.verificationHeader().groups.party,PCs);
  runProtectedTrip({seat:h.seat,advance:h.advance,deadline:h.deadline});
  for(const m of h.party.actors){assert(m.actor instanceof Actor);assert.equal(m.actor.p.level,14);
    assert.equal(m.actor,state(h,m.id));assert(h.authority.session.ownsActorIO(m.id,m.io));assert.equal(h.seat(m.id).view().visible.zone,home);}
  const attacks=actions(h,'swipe');assert.deepEqual(attacks.map(e=>[e.actorId,e.information[0].target,e.channel]),Array(3).fill([foe,F,'main']));
  assert(state(h,F).hp<state(h,F).p.hp);assert.equal(state(h,doctor).hp,99);
  assert.deepEqual(actions(h,'dance').map(e=>[e.elapsed,e.at-dusk,e.channel]),[[6,6,'main'],[6,12,'main'],[6,18,'main']]);
  for(const id of PCs){const events=actions(h,'cross').filter(e=>e.actorId===id);assert.deepEqual(events.flatMap(e=>e.changes.map(c=>c.at)),[danger,home]);}
  assert.deepEqual(h.inventory.history().filter(e=>e.itemId===hammock).map(e=>[e.kind,e.actorId,e.holder]),
    [['give',mother,A],['give',A,doctor],['drop',doctor,null],['take',doctor,doctor]]);
  assert.equal(h.inventory.evidenceIdentity(hammock),token);assert.equal(h.inventory.inspect(hammock).uid,'Hammock of Worlds|JttRC');
  assert.equal(actions(h,'fold')[0].at,dusk+30);assert.equal(actions(h,'dance')[2].information[0].diameterFt,6);
  const r=finish(h,[true,true,true,true]);assert.deepEqual(r.objectives.parts.map(p=>p.weight),[[55,2],[55,2],[45,2],[45,2]]);
});

test('knowledge comes from a hearing, not the route, a roll, party membership or opening D1',()=>{
  const h=openBreach({deaf:[...PCs]});assemble(h);opening(h);passageGroup(h);clock(h,4);passageGroup(h);clock(h,5);choose(h,doctor);
  for(const id of PCs)assert.deepEqual(h.seat(id).view().facts,[]);finish(h,[true,true,false,true]);
  const j=openBreach({deaf:[F,A,R]});for(const id of PCs)choose(j,id);assert(j.seat(W).view().facts.some(f=>f.subject==='Yarana'));
  assert.deepEqual(j.seat(F).view().facts,[]);finish(j,[false,false,true,false]);
});

test('guard omitted in round two: real hit interrupts BEFORE deployment. Retake three consecutive turns',()=>{
  const h=assemble(openBreach({seed:2}));dance(h,0);dance(h,1,false);clock(h,2);
  assert(state(h,doctor).hp<99);assert.equal(h.inventory.inspect(hammock).holder,doctor);assert.equal(mouth(h).next,0);
  assert(h.authority.session.audit().some(e=>e.type==='interruption'&&e.actorId===doctor));assert.equal(mouth(h).portal,null);
  for(let i=2;i<5;i++)dance(h,i);clock(h,5);assert.equal(mouth(h).portal.opened,dusk+30);finish(h,[true,false,true,false]);
});
test('a missed swipe is neither damage nor a party protection action',()=>{
  const h=assemble(openBreach());dance(h,0);dance(h,1,false);dance(h,2);clock(h,3);
  assert.equal(actions(h,'swipe')[1].information[0].damage,0);assert(mouth(h).portal);
  assert.equal(actions(h,'screen').length,2);
  finish(h,[true,false,true,false]);
});
test('no surrogate holder/skill/sash, no opening on unsuitable ground, no action with occupied hands',()=>{
  const h=openBreach();h.advance(6);for(const id of PCs)act(h,id,'journey',{to:basket});h.advance(arrived);
  assert.throws(()=>act(h,mother,'give',{itemId:hammock,to:W}),/agreed/);act(h,W,'ask-gift');act(h,mother,'give',{itemId:hammock,to:W});
  h.advance(arrived+6);act(h,W,'journey',{to:home});h.advance(monastery);clock(h,0);
  assert(h.inventory.inspect('green-sash').holder===W&&h.inventory.inspect(hammock).holder===W);
  assert.throws(()=>act(h,W,'dance',{to:danger}),/qualified/);assert.throws(()=>act(h,W,'unfold',{itemId:hammock,to:tepui}));
  assert.throws(()=>act(h,doctor,'unfold',{to:danger,itemId:'green-sash'}));finish(h,[false,false,false,false]);
  const j=assemble(openBreach({solid:false}));clock(j,0);assert.throws(()=>act(j,doctor,'dance',{to:danger}));assert.equal(mouth(j).openings,0);
  const k=assemble(openBreach({doctorHandsFull:true}),{handoff:false});assert.throws(()=>choose(k,A),/physical item/);assert.equal(k.inventory.inspect(hammock).holder,A);
});

test('occupied receiving locations, insufficient aperture, missing member',()=>{
  const h=opening(assemble(openBreach({wideMember:R})));cross(h,W);assert.equal(cross(h,F).status,'failure');
  assert.equal(h.seat(F).view().visible.zone,home);assert.throws(()=>cross(h,R),/aperture/);
  step(h,W,bays[W]);cross(h,F);step(h,F,bays[F]);cross(h,A);step(h,A,bays[A]);clock(h,4);
  cross(h,W);assert.equal(cross(h,F).status,'failure');assert.equal(h.seat(F).view().visible.zone,danger);clock(h,5);fold(h);
  finish(h,[true,false,true,false]);
});
test('KO during work drops the cloth; KO after opening leaves a real two-way passage',()=>{
  const h=assemble(openBreach({doctorHp:1}));dance(h,0,false);h.advance(dusk+3);
  assert.equal(state(h,doctor).hp,0);assert.equal(h.inventory.inspect(hammock).holder,null);assert.equal(mouth(h).openings,0);
  const j=opening(assemble(openBreach({doctorHp:1,persistentThreat:true})));passageGroup(j);j.advance(dusk+21);
  assert.equal(state(j,doctor).hp,0);assert.notEqual(mouth(j).portal,null);assert.throws(()=>fold(j),/incapacitated/);
  clock(j,4);passageGroup(j);finish(j,[true,true,true,false]);
});
test('same-round fold is premature, even after every PC returned',()=>{
  const h=opening(assemble(openBreach()));passageGroup(h);clock(h,4);passageGroup(h);fold(h);
  clock(h,5);assert.throws(()=>fold(h),/reachable open/);finish(h,[true,true,true,false]);
});

// A second physical XDMG Well is supplied only in this counterfactual. Its
// return endpoint is a DM decision. It does not cool, fold or reopen the Hammock.
function alternativeHome(h){
  opening(assemble(h));passageGroup(h);fold(h);clock(h,4);assert.throws(()=>cross(h,R),/aperture/);
  act(h,R,'unfold',{itemId:spare,to:home});
  for(const id of [R,W,A,F]){
    if(id===A||id===F)step(h,id,[0,0]);assert.equal(cross(h,id,spare).status,'completion');
    step(h,id,({Rogue:[2,1],Wizard:[0,1],Bard:[1,2],Fighter:[2,0]})[id]);
  }
  return h;
}
test('alternate returns do not retroactively legalize an earlier fold; no extra hour',()=>{
  const h=alternativeHome(openBreach({alternateWell:true}));clock(h,5);assert.equal(unfold(h).status,'failure');
  assert(mouth(h).next>h.deadline);finish(h,[true,true,true,false]);
});
test('actual d8-hour same-object reuse, no repeated trip for safe companions; genuine re-entry',()=>{
  const h=alternativeHome(openBreach({alternateWell:true,extendedWindow:true}));
  const c=mouth(h),hours=actions(h,'dance')[2].information[0].hours;assert(Number.isInteger(hours)&&hours>=1&&hours<=8);
  assert.equal(c.next,dusk+18+3600*hours);h.advance(c.next-6);assert.equal(unfold(h).status,'failure');
  h.advance(c.next);assert.equal(unfold(h).status,'completion');assert.equal(mouth(h).openings,2);
  cross(h,W);step(h,W,bays[W]);h.advance(c.next+6);cross(h,W);step(h,W,bays[W]);h.advance(c.next+12);fold(h);
  assert.deepEqual(actions(h,'cross').filter(e=>e.changes[0].at===danger).map(e=>e.actorId),[...PCs,W]);finish(h,[true,true,true,true]);
});
test('Feywild destination is not D1, and folding its mouth is not a D1 seal',()=>{
  const h=assemble(openBreach());clock(h,0);unfold(h,tepui);cross(h,W);assert.equal(h.seat(W).view().visible.zone,tepui);
  clock(h,1);cross(h,W);step(h,W,bays[W]);fold(h);finish(h,[false,false,true,false]);
});
test('own-turn, reach, movement, body and observation boundaries',()=>{
  const h=opening(assemble(openBreach()));assert.throws(()=>act(h,W,'fold',{itemId:hammock}));
  step(h,doctor,[-2,0]);assert.throws(()=>fold(h),/reachable open/);step(h,doctor,[-1,0]);
  assert.throws(()=>act(h,W,'cross',{itemId:hammock,member:R}),/field/);
  state(h,R).special.incapacitated=true;assert.throws(()=>cross(h,R),/incapacitated/);
  for(let i=0;i<6;i++)step(h,W,i%2?bays[W]:[0,2]);assert.throws(()=>step(h,W,[0,2]),/movement/);
  const v=h.seat(W).view();assert(!JSON.stringify(v).includes('completed-under-protection'));assert(!Object.hasOwn(v.visible,'next'));
  fold(h);assert.throws(()=>unfold(h),/action window/);assert.throws(()=>h.seat('replacement'));finish(h,[true,false,true,false]);
});
test('P2: physical fragment, C6 contact, damage and separate regional outcome',()=>{
  const h=openRestoration();assert.equal(h.report().objectives,null);assert.equal(h.report().regionalCure,false);
  assert.throws(()=>act(h,F,'restore-fragment'));const before=state(h,R).hp;step(h,R,[2,-1]);assert.throws(()=>act(h,R,'restore-fragment'));
  step(h,R,bays[R]);act(h,R,'restore-fragment');assert(state(h,R).hp<before);assert.equal(h.inventory.inspect(shard).zone,'C6');
  assert.equal(h.report().regionalCure,true);h.advance(6);assert.throws(()=>act(h,R,'restore-fragment'));assert.equal(actions(h,'restore-fragment').length,1);
  const normal=openBreach();assert.equal(normal.inventory.inspect(shard),null);assert.throws(()=>act(normal,R,'restore-fragment'));
});

test('the last permitted round can finish the opening at the boundary',()=>{
  const h=assemble(openBreach());
  for(let i=3;i<6;i++)dance(h,i);
  clock(h,6);
  assert.equal(mouth(h).portal.opened,dusk+36);
  finish(h,[true,false,true,false]);
});

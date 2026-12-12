import test from 'node:test';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';

const address=process.argv[2];
assert(address,'node tests/adventure_mountain_return.mjs ADDRESS');
const url=name=>pathToFileURL(`${address}/adventure/${name}`);
const {openMountain,playMountain,ids}=await import(url('mountain.mjs'));
const {chooseMountainReturn}=await import(url('mountain_return_policy.mjs'));
const events=(t,action)=>t.referee.registry.history.filter(e=>e.action===action);
const clean=t=>assert.deepEqual(t.result().coverage.executionFaults,[]);
const start=t=>{assert(t.player.prepare());assert(t.player.enter());};
function runTo(t,deadline,stop=()=>false){
  while(t.player.inCombat()&&t.player.now()<deadline&&!stop())t.player.wait(t.player.now()+1);
  clean(t);
  return t.result();
}
const entrance=t=>runTo(t,60,()=>t.result().state.phase==='retreat');
const actor=(t,id)=>t.party.actors.find(a=>a.id===id).actor;
const payments=t=>t.session.audit().flatMap(e=>e.payments??[]);
const local=(t,id)=>t.player.view(id).observation.visible.local;

// This probe declares a stable casualty at the observed rendezvous and no
// remaining Cleric slots. It is not a damage/spell result. Keep the real actors,
// gear quantities, opponents, movement and subsequent life events.
function loadCase(returnFixture) {
  const t=openMountain({seed:6,returnFixture});start(t);
  assert.equal(entrance(t).objectives.entrance.met,true);
  assert.equal(t.session.position('rogue').at,'fort');
  const a=actor(t,'rogue');assert(a.hp>0);
  t.referee.hands.get('rogue').clear(); // probe: carried weapons are stowed
  Object.assign(a,{hp:0,stable:true,prone:true});
  actor(t,'cleric').slots.fill(0);
  return t;
}

test('original full-health party recovers a real casualty with native touch and ranged spell spending',()=>{
  const t=openMountain({seed:4});
  const members=t.party.actors.map(({actor,io})=>({actor,io}));
  const r=playMountain(t,{until:110});clean(t);
  assert(r.coverage.routeVerified);assert.equal(r.score,null);assert.equal(r.coverage.rankEligible,false);
  assert.equal(r.objectives.withdrawal.last,58);
  assert(r.actors.every(a=>a.at==='outside'&&!a.dead));
  const heals=events(t,'hp-restored');
  assert.deepEqual(heals.map(h=>h.spell),['Healing Word','Cure Wounds']);
  for(const h of heals){
    assert(h.before.hp===0&&h.after.hp>0&&h.after.prone);
    assert(events(t,'injury').some(e=>e.actorId===h.actorId&&e.at<h.at&&e.before.hp>0&&e.after.hp===0));
    assert(events(t,'stand').some(e=>e.id===h.actorId&&e.at>=h.at&&e.spent===15));
    assert(events(t,'withdrew').some(e=>e.id===h.actorId&&e.at>h.at&&e.via==='self'));
  }
  const spent=payments(t).filter(p=>heals.some(h=>h.spell===p.spell));
  assert.equal(spent.length,heals.length);
  assert(spent.every(p=>p.actorId==='cleric'&&p.kind==='Actor.pay'&&p.family==='slot'));
  assert.equal(t.party.actors[1].actor.slots[0],2);
  assert(Math.abs(t.day.hours-r.at/3600)<1e-9);
  for(const [i,m] of t.party.actors.entries()){
    assert.equal(m.actor,members[i].actor);assert.equal(m.io,members[i].io);assert.equal(m.actor,t.day.party[i]);
  }
});

test('two-hand light carry moves actual patient, inventory and carrier on the same owner turn',()=>{
  const t=loadCase('light'),a=actor(t,'rogue');
  const r=runTo(t,100),[load]=events(t,'lift');
  assert(r.coverage.routeVerified);assert.equal(r.objectives.withdrawal.last,43);
  assert.equal(load.actorId,'warlock');assert.equal(load.id,'rogue');assert.equal(load.main,1);
  assert.equal(load.mode,'carry');assert.equal(load.totalLb,116);assert(load.totalLb<=load.carryLimit);
  const first=events(t,'movement').find(e=>e.passengers.includes('rogue')&&e.feet>0);
  assert.equal(first.at,load.at);assert(first.budget<=30);
  assert(!events(t,'Dash').some(e=>e.actorId===load.actorId&&e.at===load.at));
  const run=t.session.audit().filter(e=>e.effects?.some(x=>x.kind==='transfer'&&x.ids.includes('rogue')&&x.ids.includes('warlock')));
  assert(run.some(e=>e.effects.some(x=>x.from==='fort'&&x.to==='ramp'&&x.loads.some(l=>l.id==='Rapier'))));
  assert(run.some(e=>e.changes.some(x=>x.id==='rogue'&&x.at==='outside')));
  assert(run.every(e=>e.boundary.kind==='turn'&&e.boundary.index===ids.indexOf('warlock')));
  assert.equal(t.session.position('Rapier').holder,'rogue');assert.equal(t.session.position('Rapier').at,'outside');
  assert.equal(r.state.departed.rogue,r.state.departed.warlock);
  assert(!events(t,'movement').some(e=>e.id==='rogue'&&e.from>e.to));
  assert.equal(a.hp,0);assert(a.stable);assert(!a.dead);
  assert(!payments(t).some(p=>['Healing Word','Cure Wounds'].includes(p.spell)));
  const [timer]=events(t,'stable-recovery-scheduled').filter(e=>e.id==='rogue');
  assert.equal(timer.due,timer.at+timer.hours*3600);assert(timer.hours>=1&&timer.hours<=4);
  t.player.wait(timer.due-1);assert.equal(a.hp,0);
  t.player.wait(timer.due);assert.equal(a,actor(t,'rogue'));assert.equal(a.hp,1);assert(a.prone);
  assert.deepEqual(events(t,'death-save').filter(e=>e.id==='rogue'),[]);
  assert(t.result().coverage.routeVerified);clean(t);
});

test('heavier drag uses 5-foot Speed, and an overweight last member has no transport receipt',()=>{
  const drag=loadCase('expedition'),heavy=loadCase('heavy');
  const rd=runTo(drag,80),rh=runTo(heavy,80);
  const [load]=events(drag,'lift');
  assert.equal(load.mode,'drag');assert(load.carryLimit<load.totalLb&&load.totalLb<=load.dragLimit);
  assert.equal(load.speed,5);
  const moves=events(drag,'movement').filter(e=>e.passengers.includes('rogue'));
  assert(moves.length>=2);assert.equal(moves[0].budget,5);
  assert(moves.every(e=>e.budget<=10&&e.cost<=e.budget+1e-7));
  assert.equal(rd.objectives.withdrawal.met,false);
  assert.equal(rh.objectives.entrance.met,true);assert.equal(rh.objectives.withdrawal.met,false);
  assert.equal(Object.keys(rh.state.departed).length,3);assert.equal(takes(heavy,'rogue'),'fort');
  assert(!events(heavy,'lift').length);assert(!events(heavy,'hp-restored').length);
  assert(!rh.coverage.material.length);assert.equal(rh.score,null);
});
const takes=(t,id)=>t.session.position(id).at;

test('a former exit cannot count when its member has actually returned inside',()=>{
  const t=openMountain({seed:6});start(t);entrance(t);
  t.player.order('warlock',{goal:'hold'});
  const r=runTo(t,80,()=>Object.keys(t.result().state.departed).length===3);
  assert.equal(r.objectives.withdrawal.met,false);assert(takes(t,'warlock')!=='outside');
  const first=r.state.departed.wizard;assert(Number.isInteger(first));
  t.player.order('wizard',{goal:'enter'});runTo(t,90,()=>takes(t,'wizard')==='ramp');
  t.player.order('wizard',{goal:'hold'});t.player.order('warlock',{goal:'withdraw'});
  const again=runTo(t,100,()=>takes(t,'warlock')==='outside');
  assert.equal(Object.keys(again.state.departed).length,3);assert(!Object.hasOwn(again.state.departed,'wizard'));
  assert.equal(again.objectives.withdrawal.met,false);assert.equal(again.objectives.withdrawal.last,null);
  assert.equal(again.finishedAt,null);
  t.player.order('wizard',{goal:'withdraw'});
  const done=runTo(t,110);
  assert(done.coverage.routeVerified);assert(done.state.departed.wizard>first);
  assert.equal(events(t,'withdrew').filter(e=>e.id==='wizard').length,2);
});

test('a slow rearguard uses individual movement windows and can finish without a time penalty',()=>{
  const normal=openMountain({seed:6}),slow=openMountain({seed:6});
  for(const t of [normal,slow]){start(t);entrance(t);}
  // Controlled retreat-only movement condition, no invented source effect.
  actor(slow,'warlock').p.speed=15;
  const baseline=runTo(normal,95);
  const prefix=runTo(slow,baseline.objectives.withdrawal.last);
  assert.equal(prefix.objectives.withdrawal.met,false);assert(takes(slow,'warlock')!=='outside');
  const r=runTo(slow,95);
  assert(r.coverage.routeVerified);assert(r.objectives.withdrawal.last>baseline.objectives.withdrawal.last);
  const moves=events(slow,'movement').filter(e=>e.id==='warlock'&&e.from>e.to);
  assert(moves.length>=6);assert(moves.every(e=>e.cost<=15+1e-7));
});

test('a real closer seals the stone door; surviving original PCs can unbar and finish',()=>{
  const blocked=openMountain({seed:3});start(blocked);
  const stop=runTo(blocked,60);
  assert(stop.state.door.barred);assert(!stop.objectives.entrance.met);
  const outsideChecks=events(blocked,'force-door');
  assert(outsideChecks.length);assert(outsideChecks.every(e=>e.dc===20&&e.modifier===-1&&!e.passed));
  assert.equal(events(blocked,'unbar').length,0);
  const t=openMountain({seed:23,pace:'fast'});start(t);
  const before=runTo(t,45),[close]=events(t,'close-and-bar');
  assert(before.state.door.barred);assert.notEqual(before.objectives.withdrawal.met,true);
  const after=runTo(t,110),[unbar]=events(t,'unbar');
  assert.equal(close.at,30);assert.equal(unbar.at,46);assert(unbar.passed&&unbar.main===1);
  assert.equal(unbar.freeInteraction,'open door');assert(!after.state.door.barred);
  assert(after.coverage.routeVerified);assert.equal(after.objectives.withdrawal.last,74);
  const [aid]=events(t,'first-aid');assert(aid.main===1&&aid.at>unbar.at&&aid.before.hp===0&&aid.after.hp===0);
  assert.equal(aid.after.stable,aid.face+aid.modifier>=aid.dc);assert.equal(aid.dc,10);
});

test('early reinforcement changes time and injury, not the victory condition',()=>{
  for(const seed of [18,5]){
    const card=openMountain({seed,pace:'fast'}),early=openMountain({seed,variant:'early',pace:'fast'});
    const r=playMountain(card,{until:110}),q=playMountain(early,{until:110});
    clean(card);clean(early);assert(r.coverage.routeVerified);assert.deepEqual(q.coverage.material,[]);
    const arrival=t=>events(t,'reinforcement-arrived').find(e=>e.id==='Yarrack');
    assert(arrival(early).at<arrival(card).at);assert(arrival(early).at>=q.state.entryClock+12);
    for(const hit of events(early,'Javelin').filter(e=>e.actorId==='Yarrack'||e.actorId.startsWith('reserve14'))){
      assert(events(early,'reinforcement-arrived').some(e=>e.id===hit.actorId&&e.at<hit.at));
      assert.equal(hit.modifier,hit.actorId==='Yarrack'?6:5);assert(hit.range<=120);
      assert(events(early,'npc-projectile-spent').some(e=>e.actorId===hit.actorId&&e.at===hit.at));
    }
    assert(events(early,'reinforcement attack').length>0);assert.equal(events(card,'reinforcement attack').length,0);
    if(seed===18){assert(q.coverage.routeVerified);assert.equal(q.objectives.withdrawal.last,r.objectives.withdrawal.last);}
    else {
      assert.equal(q.objectives.entrance.met,true);assert.equal(q.objectives.withdrawal.met,false);
      assert.deepEqual(Object.keys(q.state.departed).sort(),['cleric','rogue','wizard']);
      assert.equal(takes(early,'warlock'),'fort');assert.equal(actor(early,'warlock').hp,0);
      assert(events(early,'death-save').some(e=>e.id==='warlock'));
    }
  }
});

test('unseen injury or reinforcement health does not change the policy input',()=>{
  const t=openMountain({seed:1});
  for(const id of ids)t.player.order(id,{goal:'hold',main:'wait'});
  t.player.order('rogue',{goal:'enter',pace:'fast'});start(t);runTo(t,12);
  assert.equal(takes(t,'rogue'),'fort');
  const before=local(t,'wizard');
  assert.deepEqual(before.allies.find(a=>a.id==='rogue'),{id:'rogue',visible:false,arrivalKnown:false});
  Object.assign(actor(t,'rogue'),{hp:0,stable:true,prone:true});
  t.referee.registry.rows.find(r=>r.id==='Yarrack').e.hp=1;
  const after=local(t,'wizard');assert.deepEqual(after,before);
  assert.deepEqual(chooseMountainReturn(after),chooseMountainReturn(before));
});

test('unapproved source and unknown geometry cannot produce a Mission result',()=>{
  const t=openMountain({source:'unseen'});
  assert.throws(()=>t.player.enter(),/unapproved/);assert.equal(t.result().objectives.withdrawal.met,null);
  assert.throws(()=>openMountain({returnFixture:'unknown'}),/unknown Mountain Door/);
  const q=openMountain({seed:1,variant:'early',pace:'fast',gridDoor:false}),r=playMountain(q,{until:110});clean(q);
  assert(r.coverage.material.some(e=>e.reason.includes('Partial doorway cover')));
  assert.equal(r.objectives.withdrawal.met,null);assert.equal(r.score,null);
});

test('door grid adjudicates partial visibility in either direction without stacking bonuses',async()=>{
  const {doorwayVisibility:visibility}=await import(url('mountain_turns.mjs'));
  const seen=new Set();
  for(const a of [-7.5,-2.5,0,2.5,7.5])for(const b of [-7.5,-2.5,0,2.5,7.5]){
    const from=[80,a,0],to=[105,b,0];
    const shot=visibility(from,to,6,6,5,5,true,true);
    assert.equal(visibility(from,to,6,6,5,5,false,true).visibility,'none');
    if(shot.grid){
      assert.equal(shot.visibility,'partial');
      const n=Math.min(...shot.grid.blockedByOrigin);
      assert.equal(shot.grid.bonus,n>2?5:n>0?2:0);seen.add(shot.grid.bonus);
    }
  }
  assert(seen.has(2));
  const narrow=visibility([85,-7.5,0],[120,-2.5,0],6,6,5,5,true,true);
  assert.deepEqual(narrow.grid.blockedByOrigin,[4,3,4,4]);
  assert.equal(narrow.grid.bonus,5);
  const t=openMountain({seed:1,variant:'early',pace:'fast'}),r=playMountain(t,{until:110});clean(t);
  assert(!r.coverage.material.some(e=>e.reason.includes('Partial doorway cover')));
  const checks=t.referee.registry.history.filter(e=>e.grid||e.cover?.grid);
  assert(checks.length);
  for(const e of checks){
    const grid=e.grid??e.cover.grid;
    const bonus=e.grid?e.cover:e.cover.bonus;
    assert(bonus>=grid.bonus&&bonus<=5);
  }
});

test('an out-of-stock guard holds position, pays Dodge, and receives no free replenishment',()=>{
  for(const variant of ['early','card']){
    const t=openMountain({variant,seed:92325,pace:'fast'});
    const r=playMountain(t,{until:110});clean(t);
    const guard=events(t,'Dodge').find(e=>e.reason==='projectile-stock-empty');
    assert(guard);assert.equal(guard.remaining,0);
    const spent=events(t,'npc-projectile-spent').filter(e=>e.actorId===guard.actorId);
    assert.equal(spent.at(-1).remaining,0);
    assert(spent.at(-1).at<guard.at);
    assert(t.session.audit().some(e=>e.actorId===guard.actorId&&e.detail?.action==='Dodge'&&
      e.detail.reason==='projectile-stock-empty'&&e.payment?.paid&&e.payment.cost.main===1));
    assert(!r.coverage.material.some(e=>e.reason.includes('projectile stock exhausted')));
  }
});

test('103718: a visible closer pays for a physical shove, but does not close through the body',()=>{
  for(const hold of [false,true]){
    const t=openMountain({seed:103718,variant:'early',pace:'fast'});start(t);
    runTo(t,60,()=>events(t,'doorway shove').length>0);
    const [shove]=events(t,'doorway shove');assert(shove);
    const {target,actorId,at}=shove;
    const blocked=events(t,'door-blocked').find(e=>e.at===at&&e.actorId===actorId);
    assert(blocked.open&&!blocked.barred);
    assert.deepEqual(blocked.blockers,[{id:target,point:shove.from}]);
    assert.deepEqual(blocked.opening,[90,-4,4]);
    assert.deepEqual(shove.from,[90,0,0]);assert.deepEqual(shove.point,[85,0,0]);
    assert.deepEqual(shove.path,Array.from({length:10},(_,i)=>[89.5-i/2,0,0]));
    assert.equal(shove.feet,5);assert.equal(shove.reach,5);
    assert(shove.automaticFailure);assert.equal(shove.mode,'forced-movement');
    const casualty=actor(t,target);assert(casualty.hp===0&&!casualty.dead&&casualty.prone);
    assert.equal(takes(t,target),'ramp');assert.equal(t.session.position(target).holder,null);
    assert(t.result().state.door.open);assert.equal(events(t,'close-and-bar').length,0);
    assert(!events(t,'withdrew').some(e=>e.id===target));
    assert(!events(t,'injury').some(e=>e.at===at&&e.actorId===target&&e.source===actorId));
    const audit=t.session.audit(),paid=audit.find(e=>e.detail?.action==='doorway shove');
    assert.equal(paid.actorId,actorId);assert.equal(paid.boundary.kind,'turn');
    assert.equal(paid.payment.path,shove.sourceRef);assert(paid.payment.paid);
    assert.deepEqual(paid.payment.cost,{main:1});
    assert(audit.some(e=>e.at===at&&e.boundary.index===paid.boundary.index&&e.effects?.some(x=>
      x.kind==='transfer'&&x.from==='fort'&&x.to==='ramp'&&x.ids.includes(target))));
    assert(!audit.some(e=>e.at===at&&e.boundary.index===paid.boundary.index&&e.detail?.action==='Opportunity Attack'));
    assert(local(t,'wizard').foes.some(e=>e.id===actorId));
    if(hold){
      // Change a PC declaration only; the surviving closer still needs its next action.
      t.player.order('wizard',{goal:'hold',main:'wait'});runTo(t,at+6);
      const [close]=events(t,'close-and-bar');assert(close.at>at);
      assert.equal(close.actorId,actorId);assert.equal(close.freeInteraction,'close door');
      assert(t.result().state.door.barred);
      assert(t.session.audit().some(e=>e.at===close.at&&e.actorId===actorId&&
        e.detail?.action==='close-and-bar'&&e.payment?.paid&&e.payment.cost.main===1));
    }else{
      const r=runTo(t,110);assert.deepEqual(r.coverage.material,[]);assert.equal(r.at,110);
      assert(events(t,'Magic Missile').some(e=>e.target===actorId&&e.at>at));
      assert(events(t,'npc-damage').some(e=>e.id===actorId&&e.after===0&&e.at>at));
      assert.equal(events(t,'close-and-bar').length,0);
      assert.equal(r.objectives.withdrawal.met,false);assert.equal(r.finishedAt,null);
    }
  }
});

test('103712: all three timings have real owner-turn saves and keep observing instead of adjudicating defeat',()=>{
  const arrival={};
  for(const variant of ['early','card','book']){
    const t=openMountain({seed:103712,variant,pace:'fast'});
    const r=playMountain(t,{until:110});clean(t);
    assert.deepEqual(r.coverage.material,[]);
    assert.equal(r.at,110);assert.equal(r.observation.nativeThrough,110);
    assert.equal(r.observation.scope,'through-observation');
    assert.equal(r.runState,'observing-no-active-party');assert(t.player.inCombat());
    assert.equal(r.state.stopReason,null);assert.equal(r.finishedAt,null);assert.equal(r.score,null);
    assert.equal(r.objectives.withdrawal.met,false);
    assert(r.state.npcs.filter(n=>n.hp>0).length>0);
    const wake=events(t,'death-save').find(e=>e.id==='rogue'&&e.after.hp===1);assert(wake);
    assert(wake.before.hp===0&&!wake.before.stable&&!wake.before.dead);
    assert(events(t,'pc-decision').some(e=>e.at===wake.at&&e.id===wake.id&&e.view.own.hp===1&&e.view.own.prone));
    assert(events(t,'stand').some(e=>e.at===wake.at&&e.id===wake.id&&e.spent===15));
    assert(t.session.audit().some(e=>e.at===wake.at&&e.detail?.action==='death-save'&&
      e.detail.id===wake.id&&e.boundary.kind==='turn'&&e.boundary.index===ids.indexOf(wake.id)));
    assert(r.state.inactiveParty.members.every(m=>m.state==='dead'&&m.wakeDue===null));
    assert.deepEqual(r.state.inactiveParty.alliedArrival.scheduled,[]);
    assert(!payments(t).some(p=>p.spell==='Revivify'));
    arrival[variant]=events(t,'reinforcement-arrived').find(e=>e.id==='Yarrack').at;
  }
  assert(arrival.early<arrival.card&&arrival.card<arrival.book);
});

test('a wholly stable party has a bounded observation and later really wakes on the same clock',()=>{
  const t=openMountain({seed:1});
  // Controlled initial life-state probe in the sheltered exterior, not spell or damage evidence.
  for(const id of ids){
    t.player.order(id,{goal:'hold',main:'wait'});
    Object.assign(actor(t,id),{hp:0,stable:true,prone:true});
  }
  const r=playMountain(t,{prepare:false,until:110});clean(t);
  assert.deepEqual(r.coverage.material,[]);assert.equal(r.observation.nativeThrough,110);
  assert.equal(r.runState,'observing-no-active-party');assert.equal(r.finishedAt,null);
  const {members,alliedArrival}=r.state.inactiveParty;
  assert.equal(members.length,4);assert.deepEqual(alliedArrival.scheduled,[]);
  assert(events(t,'death-save').length===0&&events(t,'stable-recovery').length===0);
  for(const m of members){
    assert.equal(m.state,'stable');
    const timer=events(t,'stable-recovery-scheduled').find(e=>e.id===m.id);
    assert.equal(m.wakeDue,timer.at+timer.hours*3600);assert(m.wakeDue>110);
    assert(timer.hours>=1&&timer.hours<=4);
    const view=local(t,m.id);assert.equal(view.own.able,false);
    assert(!Object.hasOwn(view,'inactiveParty')&&!Object.hasOwn(view,'recoveryDue'));
  }
  const firstDue=Math.min(...members.map(m=>m.wakeDue));
  t.player.wait(firstDue-1);assert(t.day.party.every(a=>a.hp===0&&a.stable));
  t.player.wait(firstDue);clean(t);
  const woke=events(t,'stable-recovery');assert(woke.length);
  for(const e of woke){
    assert(e.at===e.due&&e.due===firstDue&&e.before.stable&&e.after.hp===1&&e.after.prone);
    assert.equal(actor(t,e.id).hp,1);
  }
  const later=t.result();assert.equal(later.state.inactiveParty,null);
  assert(later.coverage.material.some(e=>e.reason.includes('80-round observation horizon')));
  assert.equal(later.objectives.withdrawal.met,null);assert.equal(later.score,null);
});

import assert from 'node:assert/strict';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {test} from 'node:test';

const {openFungi,playFungi,times}=await import(pathToFileURL(join(process.argv[2],'adventure/fungi.mjs')));
const H=3600, midnight=times['supply-window'], rise=times['first-dawn'];
const A=t=>t.session.audit();
const events=(t,action)=>A(t).filter(e=>e.detail?.action===action);
const world=(t,id)=>A(t).filter(e=>e.type==='world'&&e.adapterId===id);
const hits=t=>A(t).flatMap(({detail:d})=>[...(d?.attacks??[]),...(d?.targets??[])]);
const state=(t,id)=>t.player.view(id).observation.own.state;
const option=(t,id,adapterId,want=()=>true)=>t.player.view(id).attempts.find(a=>a.adapterId===adapterId&&want(a));
const at=(t,id)=>t.player.view(id).observation.visible.at;
function act(t,id,adapter,want){
  const p=t.player,d=option(t,id,adapter,want);
  assert(d,`${id} lacks ${adapter}`);
  p.wait(p.now()+p.start(id,d));
}
function walk(t,to,who=t.player.ids){
  const p=t.player;
  const durations=who.map(id=>{
    const d=option(t,id,'walk',a=>a.to===to);
    assert(d,`${id} lacks walk to ${to}`);
    return p.start(id,d);
  });
  p.wait(p.now()+Math.max(...durations));
  assert(who.every(id=>at(t,id)===to));
}
function battle(t){
  const p=t.player;
  assert(p.enterB6());
  while(t.session.nativeActive)p.wait(p.now()+1);
  assert.deepEqual(t.result().coverage.executionFaults,[]);
}
function leaveB6(t){
  assert(t.player.ids.every(id=>state(t,id).hp>0));
  const vent=t.player.ids.filter(id=>at(t,id)==='vent');
  if(vent.length)walk(t,'b6',vent);
  walk(t,'threshold');
}
function sameActors(t,roster,io){
  t.party.actors.forEach((m,i)=>{
    assert.equal(m.actor,roster[i]);
    assert.equal(t.day.party[i],roster[i]);
    assert.equal(m.io,io[i]);
    assert.equal(m.io.snapshot().state.hp,roster[i].hp);
    assert.deepEqual(m.io.snapshot().state.slots,[...roster[i].slots]);
  });
  assert(Math.abs(t.day.hours*H-t.player.now())<1e-7);
}
function battleTrace(t,initial,roster){
  assert.deepEqual(A(t).find(e=>e.detail?.initial).detail.initial,initial);
  const [clear,...extras]=events(t,'Shatter Fire Crystal');
  assert(clear); assert.equal(extras.length,0);
  assert.equal(clear.actorId,'rogue');
  assert.equal(clear.detail.reach,5);
  assert.deepEqual(clear.payment.cost,{main:1});
  assert.equal(clear.payment.path,clear.detail.sourceRef);
  assert.equal(clear.payment.timing,'native-own-turn');
  assert.deepEqual(clear.effects,[
    {kind:'observed',subject:'vent',field:'obstruction',value:'cleared'},
    {kind:'observed',subject:'vent',field:'crystal',value:'shattered'},
    {kind:'observed',subject:'cave',field:'air',value:'clear'},
    {kind:'observed',subject:'b6',field:'light',value:'bright-sunlight'},
  ]);
  assert.deepEqual(clear.detail.hatched.map(x=>x.id),roster.slice(initial.length));
  for(const id of roster.slice(initial.length)){
    assert.equal(clear.before[id].state.active,false);
    assert.equal(clear.before[id].state.initiative,null);
    assert.equal(clear.before[id].state.position,null);
    assert.equal(clear.after[id].state.active,true);
  }
  const steps=A(t).filter(e=>e.type==='native-step'&&e.boundary.kind==='turn');
  const ownSteps=new Map(steps.map(e=>[e.id,e]));
  assert.equal(new Set(steps.map(e=>`${e.boundary.round}:${e.boundary.index}`)).size,steps.length);
  const own=A(t).filter(e=>e.type==='completion'&&e.nativeStep);
  const seen=new Set();
  for(const e of own){
    const step=ownSteps.get(e.nativeStep);
    const index=t.player.ids.includes(e.actorId)?t.player.ids.indexOf(e.actorId):16+roster.indexOf(e.actorId);
    assert(step&&step.at===e.at&&step.boundary.index===index);
    assert(!seen.has(e.nativeStep),'duplicate own main');
    seen.add(e.nativeStep);
  }
  const hatch=ownSteps.get(clear.nativeStep),{current,eligible}=clear.detail.initiative;
  for(const {id,initiative} of clear.detail.hatched){
    const index=16+roster.indexOf(id), turns=steps.filter(e=>e.boundary.index===index);
    assert(turns.length>0&&turns[0].id!==hatch.id);
    assert(turns[0].at>=hatch.at);
    assert(turns[0].boundary.round>=hatch.boundary.round);
    assert.equal(eligible.includes(index),initiative<=current);
    if(eligible.includes(index)){
      assert.equal(turns[0].boundary.round,hatch.boundary.round);
      assert(turns[0].boundary.ordinal>hatch.boundary.ordinal);
    }else assert.equal(turns[0].boundary.round,hatch.boundary.round+1);
    assert(turns.every(e=>e.before[id].state.initiative===initiative));
  }
  return {ownSteps,clear};
}

test('level 2 seed 20: B6, ambulatory exit, real rest, next-morning gift, Tarak',()=>{
  const t=openFungi({level:2,seed:20}),{player:p}=t;
  const roster=[...t.day.party],io=t.party.actors.map(m=>m.io);
  const r=playFungi(t);
  assert(r.coverage.routeVerified);
  assert.equal(r.coverage.rankEligible,false);
  assert.equal(r.coverage.complete,false);
  assert.deepEqual(r.coverage.executionFaults,[]);
  assert.deepEqual(r.coverage.material,[]);
  assert.equal(r.giftStatus,'received');
  assert.equal(r.awakeAt,rise); assert.equal(r.giftAt,rise); assert(r.tarakAt>rise);
  assert.deepEqual(r.sameDay,{window:midnight,received:false,missed:true,missedAt:midnight});
  assert.equal(r.morel.holder,'Tarak');
  const [gift]=world(t,'sinensa-wakes');
  const custody=gift.effects.find(e=>e.kind==='custody');
  assert.equal(custody.fromHolder,'Sinensa'); assert.equal(custody.at,'b5');
  assert.deepEqual(gift.information[0].present,p.ids);
  const handoff=A(t).find(e=>e.adapterId==='deliver-morel'&&e.type==='completion');
  assert.deepEqual(handoff.effects,[{kind:'custody',entityId:'supplies',fromHolder:custody.toHolder,toHolder:'Tarak',at:'dragons-rest'}]);
  assert.equal(world(t,'supply-window-closes')[0].effects[0].value,'missed');
  assert.deepEqual(world(t,'tide-shift').slice(0,5).map(e=>[e.at,e.effects[0].value]),
    [[0,'low'],[6*H,'high'],[12*H,'low'],[18*H,'high'],[24*H,'low']]);
  const rests=t.party.rests.history(),finished=rests.filter(e=>e.type==='period-finished');
  assert.equal(finished.length,4);
  for(const e of finished){
    const start=rests.find(x=>x.type==='start'&&x.actorId===e.actorId);
    assert.equal(e.at-start.at,8*H); assert.equal(e.slept,8*H);
    assert(start.at<6*H&&e.at>6*H&&e.at<midnight);
    assert(A(t).some(x=>x.type==='completion'&&x.actorId===e.actorId&&x.at<=start.at&&x.effects?.some(y=>y.to==='camp')));
  }
  const release=A(t).find(e=>e.type==='native-release'),lastBattle=A(t).findLast(e=>e.type==='native-step');
  assert(p.ids.every(id=>lastBattle.after[id].state.hp>0&&!lastBattle.after[id].state.incapacitated));
  assert(finished.every(e=>release.at<e.at));
  assert(p.ids.some(id=>lastBattle.after[id].state.hp<state(t,id).hp));
  assert(lastBattle.after.wizard.state.slots[0]<state(t,'wizard').slots[0]);
  sameActors(t,roster,io);
  const {ownSteps}=battleTrace(t,['drake-1','drake-2','drake-3'],['drake-1','drake-2','drake-3','fire-snake','drake-4','drake-5']);

  const recharges=events(t,'Recharge');assert.ok(recharges.length);
  for(const e of recharges)assert.equal(e.detail.charged,e.detail.face===6,'printed unnumbered recharge means 6 only');
  const bursts=events(t,'Death Burst');
  assert.equal(bursts.length,5);
  assert(bursts.some(e=>e.detail.targets.some(x=>x.save.ability===2&&x.amount>0&&x.hpAfter<x.hpBefore)));
  const [heated]=events(t,'Heated Body');
  assert(heated.detail.amount>0&&heated.detail.parts[0].type==='fire');
  assert(heated.detail.hpAfter<heated.detail.hpBefore);
  assert(events(t,'Rapier').some(e=>e.detail.target==='fire-snake'&&e.detail.damage?.parts[0].rule==='resistant'));
  assert(events(t,'Multiattack').some(e=>e.detail.attacks.some(x=>x.parts.map(y=>y.type).join()==='piercing,fire')));
  const immune=hits(t).find(x=>x.parts.some(y=>y.rule==='immune'&&y.rolled>0));
  assert(immune&&immune.amount===0&&immune.hpBefore===immune.hpAfter);
  assert(hits(t).some(x=>x.authority?.originRefs.length===2&&x.hpAfter<x.hpBefore));

  for(const [name,id,family] of [['Magic Missile','wizard','slot'],['Healing Word','cleric','slot'],
    ['Ray of Frost','wizard','cantrip'],['Sacred Flame','cleric','cantrip'],['Eldritch Blast','warlock','cantrip']]){
    const rows=events(t,name);
    assert(rows.length>0,name);
    for(const e of rows){
      const step=ownSteps.get(e.nativeStep),pay=step.payments.find(q=>q.spell===name);
      assert(pay&&step.boundary.index===p.ids.indexOf(id));
      assert.equal(pay.actorId,id); assert.equal(pay.family,family); assert.equal(pay.kind,'Actor.pay');
      assert.match(pay.sourceRef,/#Actor\.pay$/);
      assert.equal(step.before[id].state.slots[0]-step.after[id].state.slots[0],
        step.payments.filter(x=>x.actorId===id&&x.family==='slot').length);
    }
  }
  const [wiz,,wr]=t.party.actors;
  const grant=wr.sourceInventory.find(g=>g.resource==='Eldritch Blast'&&g.families.includes('cantrip'));
  assert(grant);
  const req={claim:{spell:'Eldritch Blast',route:'cantrip',rank:0,grantId:grant.grantId}};
  assert.equal(wiz.io.enumerate({...req,actorId:wiz.id},wiz.io.snapshot()).length,0);
  assert.equal(wr.io.enumerate({...req,actorId:wr.id},wr.io.snapshot()).length,1);
  assert.equal(r.loans.budgetCp,50800);
  assert.equal(r.loans.spellbook.holder,'wizard');
  for(const item of r.loans.items){ assert(item.sourceRef.startsWith('5etools-src/data/')); assert.equal(t.session.position(item.entityId).holder,item.loanedTo); }
  assert.equal(20-state(t,'rogue').inventory.arrows,events(t,'Shortbow').length);
});

test('level 1 seed 1: deep approach, blocked early, one hatch, valid receipt',()=>{
  const t=openFungi({seed:1,geometry:'deep',policy:'rush'}),r=playFungi(t);
  assert(r.coverage.routeVerified); assert.equal(r.morel.holder,'Tarak');
  const {clear}=battleTrace(t,['drake-1','drake-2'],['drake-1','drake-2','fire-snake']);
  assert(events(t,'crystal-refused').some(e=>e.at<clear.at&&e.detail.blocked&&e.detail.reach>5));
  assert(events(t,'approach').every(e=>e.detail.feet<=e.detail.speed));
});

test('level 1 seeds 4 and 12: real harm can prevent extraction or all vent work',()=>{
  const t=openFungi({seed:4}),r=playFungi(t);
  assert(r.openedAt!==null&&r.battle.verifiedFinish);
  assert(r.coverage.material.some(x=>/Non-ambulatory/.test(x.reason)));
  assert.equal(r.tarakAt,null);
  assert.equal(r.coverage.routeVerified,false);
  assert.deepEqual(r.coverage.executionFaults,[]);
  assert(t.day.party.some(a=>a.hp===0));
  const hard=openFungi({seed:12,geometry:'deep',policy:'rush'}),f=playFungi(hard);
  assert.equal(f.openedAt,null); assert.equal(f.giftAt,null); assert.equal(f.morel.holder,'Sinensa');
  assert(events(hard,'crystal-refused').some(e=>e.detail.reach>5));
  assert(events(hard,'operator-down-at-turn-start').length>0);
  assert(events(hard,'native-death-save').some(e=>e.detail.actorId==='rogue'));
  assert.equal(events(hard,'Shatter Fire Crystal').length,0);
  assert.deepEqual(f.coverage.executionFaults,[]);
});

test('trained native state: stable-at-zero THP, Con save, continued death saves, adjacent critical',()=>{
  const t=openFungi({seed:1,level:2}); walk(t,'b6');
  // Authority-side preexisting injury fixture, not a simulated cast or counted
  // route. All subsequent rolls, payment, attacks and death saves are native.
  const cleric=t.day.party[1];
  Object.assign(cleric,{hp:0,temp:30,stable:true,failures:2,successes:3});
  battle(t);
  const h=hits(t).find(x=>x.id==='cleric'&&x.before?.stable&&x.amount>0);
  assert(h&&h.save.ability===2&&h.save.face>=1&&!h.save.passed);
  assert.equal(h.before.hp,0); assert.equal(h.after.hp,0);
  assert.equal(h.after.temp,h.before.temp-h.amount);
  assert.equal(h.after.stable,false); assert.equal(h.after.successes,0); assert.equal(h.after.failures,1); assert.equal(h.after.dead,false);
  assert(events(t,'native-death-save').some(e=>e.detail.actorId==='cleric'&&e.detail.before.failures>=1));

  const positive=openFungi({seed:1,level:2}); walk(positive,'b6');
  Object.assign(positive.day.party[3],{hp:1,temp:30}); battle(positive);
  const b=hits(positive).find(x=>x.id==='rogue'&&x.amount>0&&x.before.hp===1);
  assert(b&&b.after.hp===1&&b.after.temp===b.before.temp-b.amount&&!b.after.dead);

  // Recharge-6 changes the native random stream; seed 6 exercises the
  // adjacent follow-up hit on a newly downed Rogue. This is not a rate sample.
  const crit=openFungi({seed:6,level:2}); walk(crit,'b6'); battle(crit);
  const e=events(crit,'Multiattack').find(x=>x.detail.attacks.some(y=>y.crit&&y.before.hp===0));
  assert(e&&e.detail.reach<=5);
  const c=e.detail.attacks.find(y=>y.crit&&y.before.hp===0);
  assert(c.hit&&c.amount>0);
  assert.equal(c.after.failures,c.before.failures+2);
});

test('same initial views, local geometry and inaccessible source; repeated reports stay private',()=>{
  const near=openFungi(),deep=openFungi({geometry:'deep'}),hidden=openFungi({source:'unseen'});
  for(const t of [deep,hidden])for(const id of near.player.ids)assert.deepEqual(t.player.view(id),near.player.view(id));
  assert.throws(()=>near.player.start('rogue',{adapterId:'walk',to:'vent'}),/not an observed/);
  assert.throws(()=>near.player.view('fire-snake'),/only party/);
  const p=near.player;
  p.wait(6);
  const ask=(who,name)=>act(near,who,'ask-myconid',a=>a.name===name&&a.mention==='Tarak');
  const facts=id=>p.view(id).observation.facts;
  ask('cleric','Molen'); ask('cleric','Molen');
  assert(facts('cleric').some(f=>f.subject==='Sinensa'&&f.value==='ill'));
  assert(!facts('cleric').some(f=>f.subject==='odor'&&f.predicate==='origin'));
  assert.equal(option(near,'cleric','share-report'),undefined);
  ask('warlock','Hipsiz');
  assert(facts('warlock').some(f=>f.subject==='crystal cave'&&f.predicate==='vent'));
  assert.deepEqual(facts('wizard'),[]);
  act(near,'warlock','share-report',a=>a.to==='wizard');
  act(near,'warlock','share-report',a=>a.to==='wizard');
  const received=facts('wizard');
  assert.equal(received.length,2);
  assert(received.every(f=>f.observedBy.join()==='wizard'&&f.provenance.from==='warlock'&&f.value==='crystal cave'));
  assert.notEqual(received[0].sourceEvent,received[1].sourceEvent);
  assert.deepEqual(facts('rogue'),[]);
  assert.equal(world(near,'rapport-spores').length,1);
  p.wait(H+7); assert.equal(option(near,'cleric','ask-myconid'),undefined);
  for(const t of [near,deep,hidden])walk(t,'b6');
  for(const [t,d] of [[near,35],[deep,65]]){
    assert(t.player.enterB6()); t.player.wait(t.player.now());
    const view=t.player.view('rogue');
    assert.equal(view.observation.visible.b6.ventDistance,d);
    assert.equal(view.observation.visible.b6.foes.length,2);
    assert.deepEqual(view.attempts,[]);
  }
  assert.equal(hidden.player.enterB6(),false);
  assert.equal(hidden.player.view('rogue').observation.visible.b6,undefined);
  assert.equal(hidden.result().openedAt,null);
  assert.match(hidden.result().coverage.executionFaults[0].reason,/unseen or uncertified/);
  assert.equal(hidden.result().coverage.routeVerified,false);
});

test('actual cave poison, false and early rest, fresh-air end and continuing tides',()=>{
  const t=openFungi({seed:1,level:2}),p=t.player,id='wizard';
  const as=[...t.day.party],io=t.party.actors.map(m=>m.io);
  assert.throws(()=>p.restFinish(id),/no rest/);
  assert.throws(()=>t.party.rests.apply({}),/foreign/);
  assert.equal(t.session.position('Component Pouch').holder,id);
  const maxSlots=state(t,id).slots[0];
  act(t,id,'self-mage-armor');
  assert.equal(state(t,id).slots[0],maxSlots-1);
  as[0].hit(3,t.day.rd[0]);
  const before=state(t,id).hp,start=p.now();
  p.restStart(id,'long');
  assert.deepEqual(p.view(id).attempts,[]);
  p.wait(start+8*H-1);
  assert.equal(p.restFinish(id).status,'unfinished');
  assert.equal(state(t,id).hp,before); assert.equal(state(t,id).slots[0],maxSlots-1);
  assert.deepEqual(world(t,'cave-rest-exposure'),[]);
  p.wait(start+8*H);
  const cave=p.restFinish(id);
  assert.equal(cave.status,'applied'); assert.equal(state(t,id).slots[0],maxSlots); assert.equal(state(t,id).hp,as[0].p.hp);
  const effect=world(t,'cave-rest-exposure')[0];
  assert.equal(effect.at,cave.event.at);
  assert.equal(effect.information[0].dc,13); assert.equal(effect.information[0].passed,false);
  assert.equal(effect.information[0].restId,cave.event.id);
  assert.deepEqual(t.result().poisoned,[id]);
  assert(p.view(id).observation.visible.poisoned);
  assert.equal(option(t,id,'walk',x=>x.to==='camp'),undefined,'high tide at eight hours');
  assert.throws(()=>p.restStart(id,'long'),/16 hours/);
  p.wait(midnight); walk(t,'camp',[id]);
  p.wait(cave.event.at+16*H); const freshStart=p.now(); p.restStart(id,'long');
  p.wait(freshStart+8*H); assert.equal(p.restFinish(id).status,'applied');
  assert.equal(world(t,'cave-rest-exposure').at(-1).information[0].freshAir,true);
  assert.deepEqual(t.result().poisoned,[]); assert.equal(t.result().openedAt,null);
  assert.equal(t.result().sameDay.missedAt,midnight);
  assert.deepEqual(world(t,'tide-shift').map(e=>e.at),[0,6*H,12*H,18*H,24*H,30*H]);
  assert.deepEqual(t.result().coverage.executionFaults,[]);
  sameActors(t,as,io);
});

test('absent arrival after waking and asleep-present receipt are distinct bounds',()=>{
  const t=openFungi({seed:20,level:2}),p=t.player;
  const r=playFungi(t,{camp:false,attend:false});
  assert.equal(r.awakeAt,rise); assert.equal(r.giftStatus,'absent-at-waking');
  assert.deepEqual(world(t,'sinensa-wakes')[0].information[0].present,[]);
  walk(t,'b5',['wizard']);
  assert.equal(t.result().giftStatus,'late-receipt-unbound');
  assert(t.result().coverage.material.some(x=>/Late receipt/.test(x.reason)));
  p.wait(rise+24*H);
  assert.equal(t.result().morel.holder,'Sinensa'); assert.equal(t.result().giftAt,null);
  assert.equal(t.result().sameDay.missedAt,midnight);

  const sleep=openFungi({seed:20,level:2}),q=sleep.player,id='wizard';
  walk(sleep,'b6'); battle(sleep); leaveB6(sleep); walk(sleep,'b5',[id]);
  q.wait(rise-2*H); q.restStart(id,'long'); q.wait(rise);
  const row=world(sleep,'sinensa-wakes')[0];
  assert.deepEqual(row.information[0].present,[id]); assert.equal(row.information[0].receiver,null);
  assert.equal(sleep.result().giftStatus,'present-receipt-unbound');
  assert(sleep.result().coverage.material.some(x=>/Present at waking/.test(x.reason)));
  assert.equal(sleep.result().morel.holder,'Sinensa');
  assert.equal(sleep.party.rests.state(id).active.activity,'sleep');
  assert.equal(q.restFinish(id).status,'unfinished');
  q.wait(rise+6*H); assert.equal(q.restFinish(id).status,'applied');
  assert.deepEqual(sleep.result().coverage.executionFaults,[]);
  assert.equal(sleep.result().giftAt,null); assert.equal(sleep.result().sameDay.missedAt,midnight);
});

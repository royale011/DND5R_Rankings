import assert from 'node:assert/strict';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {test} from 'node:test';

const {chooseFungiAction,workAssignment,moveOffer,movementCost}=await import(pathToFileURL(join(process.argv[2],'adventure/fungi_policy.mjs')));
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
function handle(t,id,kind,item,channel='object',to){
  const d=option(t,id,'handle-item',a=>a.kind===kind&&a.item===item&&a.channel===channel&&(!to||a.to===to));
  assert(d,`${id} lacks ${kind} ${item}`);const n=t.player.start(id,d);t.player.wait(t.player.now()+n);return n;
}
function rogueKit(t){
  handle(t,'rogue','draw','Shortbow');handle(t,'rogue','give','Shortbow','main','wizard');handle(t,'rogue','draw','crowbar');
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
  assert(t.player.ids.includes(clear.actorId));
  assert(Math.abs(clear.detail.reach-5)<1e-6);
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

// Seed 20 is retained below as a real corrected casualty. This successful
// mechanism example does not preserve that old outcome or estimate a rate.
test('level 2 seed 10: B6, ambulatory exit, real rest, next-morning gift, Tarak',()=>{
  const t=openFungi({level:2,seed:10}),{player:p}=t;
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
    assert(e.at-start.at>=8*H); assert(e.slept>=8*H);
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
  assert(bursts.some(e=>e.detail.targets.some(x=>x.save.ability===2))); // positive poison damage is separately exercised by the stable-THP fixture
  // The actual weapon/Heated Body route below verifies the snake's mundane resistance.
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
  for(const item of r.loans.items){ assert(item.sourceRef.startsWith('5etools-src/data/')); assert(t.player.ids.includes(t.session.position(item.entityId).holder)||t.session.position(item.entityId).holder===null); }
  assert.equal(20-state(t,'rogue').inventory.arrows,events(t,'Shortbow').length);
});

test('level 1 seed 9: deep approach, blocked early, one hatch, valid receipt',()=>{
  const t=openFungi({seed:9,geometry:'deep',policy:'rush'}),r=playFungi(t);
  assert(r.coverage.routeVerified); assert.equal(r.morel.holder,'Tarak');
  const {clear}=battleTrace(t,['drake-1','drake-2'],['drake-1','drake-2','fire-snake']);
  assert(r.coverage.candidateGaps.some(x=>/reach|space/.test(x)));
  assert(events(t,'approach').every(e=>e.detail.feet<=e.detail.speed));
});

test('completed vent return updates the live point, so the next exit does not charge the same distance twice',()=>{
  for(const opts of [{level:2,seed:10},{seed:9,geometry:'deep',policy:'rush'}]){
    const t=openFungi(opts),p=t.player,feet=opts.geometry==='deep'?60:30;
    walk(t,'b6');battle(t);
    const worker=events(t,'Shatter Fire Crystal')[0].actorId;assert.equal(at(t,worker),'vent');
    assert.deepEqual(p.view(worker).observation.visible.b6.point,[feet,0]);
    const started=p.now();walk(t,'b6',[worker]);
    assert.equal(p.now()-started,6*feet/30);
    assert.deepEqual(p.view(worker).observation.visible.b6.point,[0,0]);
    const exit=p.now();walk(t,'threshold',[worker]);
    assert.equal(p.now()-exit,2,'only the 10-ft entrance link remains');
    const moves=A(t).filter(e=>e.type==='completion'&&e.actorId===worker&&e.adapterId==='walk'&&e.at>started);
    assert.deepEqual(moves.map(e=>e.information[0].feet),[feet,10]);
    assert.deepEqual(t.result().coverage.executionFaults,[]);
  }
});

test('the actual shorter exit reaches camp before the low-tide lane closes',()=>{
  const t=openFungi({level:2,seed:10}),p=t.player;
  walk(t,'b6');battle(t);
  p.wait(21570);walk(t,'b6',[events(t,'Shatter Fire Crystal')[0].actorId]);walk(t,'threshold');
  assert.equal(p.now(),21580,'party arrival includes each actual remaining distance');
  walk(t,'camp');assert.equal(p.now(),21598);
  assert(p.ids.every(id=>at(t,id)==='camp'));
  p.wait(6*H);assert.equal(p.view('rogue').observation.visible.tide,'high');
  assert.deepEqual(t.result().coverage.executionFaults,[]);
});

test('the changed policy keeps actual casualties and unresolved work instead of preserving old successes',()=>{
  const t=openFungi({level:2,seed:6}),r=playFungi(t);
  assert(r.openedAt!==null&&r.battle.verifiedFinish);assert(t.day.party.some(a=>a.dead));
  assert(r.coverage.material.some(x=>/Non-ambulatory/.test(x.reason)));assert.equal(r.tarakAt,null);assert.equal(r.coverage.routeVerified,false);
  assert.deepEqual(r.coverage.executionFaults,[]);
  const q=openFungi({seed:6,geometry:'deep',policy:'rush'}),u=playFungi(q);
  assert.equal(u.openedAt,null);assert.equal(u.giftAt,null);assert.equal(u.coverage.routeVerified,false);
  assert(u.coverage.candidateGaps.length);assert(u.coverage.material.length);assert.deepEqual(u.coverage.executionFaults,[]);
});

test('trained native state: stable-at-zero THP, Con save, continued death saves, adjacent critical',()=>{
  const t=openFungi({seed:10,level:2}); walk(t,'b6');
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
  Object.assign(positive.day.party[1],{hp:1,temp:30}); battle(positive);
  const b=hits(positive).find(x=>x.id==='cleric'&&x.amount>0&&x.before.hp===1);
  assert(b&&b.after.hp===1&&b.after.temp===b.before.temp-b.amount&&!b.after.dead);

  // Recharge-6 changes the native random stream; seed 6 exercises the
  // adjacent follow-up hit on a newly downed Rogue. This is not a rate sample.
  const crit=openFungi({seed:10,level:2}); walk(crit,'b6'); battle(crit);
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
  const t=openFungi({seed:10,level:2}),p=t.player;
  const r=playFungi(t,{camp:false,attend:false});
  assert.equal(r.awakeAt,rise); assert.equal(r.giftStatus,'absent-at-waking');
  assert.deepEqual(world(t,'sinensa-wakes')[0].information[0].present,[]);
  walk(t,'b5',['wizard']);
  assert.equal(t.result().giftStatus,'late-receipt-unbound');
  assert(t.result().coverage.material.some(x=>/Late receipt/.test(x.reason)));
  p.wait(rise+24*H);
  assert.equal(t.result().morel.holder,'Sinensa'); assert.equal(t.result().giftAt,null);
  assert.equal(t.result().sameDay.missedAt,midnight);

  const sleep=openFungi({seed:10,level:2}),q=sleep.player,id='wizard';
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

test('source seed 2: actual healing preserves Prone until the next own turn, including incoming melee advantage',()=>{
  const t=openFungi({level:2,seed:2,geometry:'near',policy:'rush'});playFungi(t,{camp:false,attend:false});
  const heal=events(t,'Healing Word').find(e=>e.detail.target==='wizard'&&e.detail.before.hp===0&&e.detail.healed>0);
  assert(heal);assert.equal(heal.detail.after.prone,true);
  const audit=A(t),i=audit.indexOf(heal),next=audit.findIndex((e,j)=>j>i&&e.type==='native-step'&&e.boundary.kind==='turn'&&e.boundary.index===0);
  assert(next>i);
  const attack=audit.slice(i+1,next).find(e=>e.detail?.attacks?.some(a=>a.id==='wizard'&&a.before.hp>0));
  assert(attack&&attack.detail.reach<=5);
  for(const hit of attack.detail.attacks.filter(a=>a.id==='wizard'&&a.before.hp>0)){
    assert.equal(hit.before.prone,true);assert.equal(hit.edge,1);assert.equal(hit.rolls.length,2);
    assert.equal(hit.face,Math.max(...hit.rolls));
    assert.equal(hit.crit,hit.hit&&hit.face===20,'Prone alone does not grant automatic critical hits');
  }
  assert.deepEqual(t.result().coverage.executionFaults,[]);
});

test('source seed 20: natural 20 preserves Prone and the new legal route has its actual outcome',()=>{
  const t=openFungi({level:2,seed:20}),r=playFungi(t);
  const saved=events(t,'native-death-save').find(e=>e.detail.before.hp===0&&e.detail.after.hp===1);
  assert(saved);assert.equal(saved.detail.after.prone,true);
  const stood=events(t,'Stand Up').find(e=>e.nativeStep===saved.nativeStep&&e.detail.actorId===saved.detail.actorId);
  assert(stood);assert(A(t).indexOf(saved)<A(t).indexOf(stood));
  assert.equal(stood.detail.movementSpent,15);assert.equal(stood.detail.remainingMovement,15);
  assert.equal(r.coverage.routeVerified,true);assert(r.tarakAt!==null);
  assert.deepEqual(r.coverage.executionFaults,[]);
});

test('a source Prone fixture consumes native movement before the next actual crystal approach',()=>{
  const t=openFungi({seed:9,geometry:'deep',policy:'rush'}),p=t.player;
  walk(t,'b6');assert(p.enterB6());let applied=false,worker=null;
  while(t.session.nativeActive){
    p.wait(p.now()+1);
    const local=p.view('rogue').observation.visible.b6;
    if(!applied&&local&&local.crystal==='intact'&&!local.foes.length){
      // Authority-side preexisting condition at a live boundary; no player
      // spell, damage, resource or score is invented by this mechanism fixture.
      worker=workAssignment(local.observation).actorId;t.party.actors.find(m=>m.id===worker).actor.prone=true;applied=true;
    }
  }
  assert(applied);
  const stood=events(t,'Stand Up').find(e=>e.detail.actorId===worker);assert(stood);
  const move=events(t,'approach').find(e=>e.nativeStep===stood.nativeStep);assert(move);
  assert.equal(stood.detail.movementSpent,15);assert.equal(move.detail.movementAvailable,15);assert(move.detail.feet<=15);
  assert.deepEqual(t.result().coverage.executionFaults,[]);
});

test('post-battle standing, walking and crawling charge actual time without refreshing own turns or other conditions',()=>{
  for(const crawl of [false,true]){
    const t=openFungi({seed:9,geometry:'deep',policy:'rush'}),p=t.player;
    walk(t,'b6');battle(t);const worker=events(t,'Shatter Fire Crystal')[0].actorId,rogue=t.party.actors.find(m=>m.id===worker).actor;assert.equal(at(t,worker),'vent');
    // Posture-only authority fixture; the movement and ledgers remain real.
    rogue.prone=true;
    const turn=t.session.lastOwnTurn(worker),owners=rogue.special.ownerTurns,slots=[...rogue.slots],hp=rogue.hp;
    const declaration=option(t,worker,'walk',d=>d.to==='b6'&&(crawl?d.posture==='crawl':!d.posture));assert(declaration);
    const before=p.now(),n=p.start(worker,declaration);
    assert.equal(n,crawl?24:15);assert.equal(rogue.prone,true,'quotation and start do not stand for free');
    p.wait(before+n);assert.equal(rogue.prone,crawl);
    assert.deepEqual(p.view(worker).observation.visible.b6.point,[0,0]);
    const moved=A(t).findLast(e=>e.adapterId==='walk'&&e.actorId===worker&&e.type==='completion');
    assert.equal(moved.information[0].feet,60);assert.equal(moved.information[0].movementSpent,crawl?120:75);
    if(crawl){
      const d=option(t,worker,'stand');assert(d);
      rogue.incapacitated=true;assert.throws(()=>p.start(worker,d));
      assert.equal(rogue.incapacitated,true);assert.equal(rogue.prone,true);
      rogue.incapacitated=false;
      const begin=p.now(),time=p.start(worker,d);assert.equal(time,3);p.wait(begin+time);
      assert.equal(rogue.prone,false);
    }
    assert.equal(rogue.special.ownerTurns,owners);assert.deepEqual(t.session.lastOwnTurn(worker),turn);
    assert.deepEqual([...rogue.slots],slots);assert.equal(rogue.hp,hp);
    assert.equal(t.result().coverage.executionFaults.length,0);
  }
});

test('a real Wizard can stand on the movement channel while paying and completing same-window Mage Armor',()=>{
  for(const order of [['stand','self-mage-armor'],['self-mage-armor','stand']]){
    const t=openFungi({level:2,seed:10}),p=t.player,s=t.session,m=t.party.actors[0],a=m.actor;
    // A conscious Prone source Actor, with an authority-scheduled six-second
    // exploration window. Neither the movement nor a query opens a new turn.
    a.prone=true;
    s.scheduleOwnTurn({actorId:'wizard',at:0,sourceRef:'test:1B-reviewed-exploration-window'});p.wait(0);
    const turn=s.currentTurn('wizard'),owners=a.special.ownerTurns,slots=[...a.slots];
    const choice=id=>option(t,'wizard',id),cast=choice('self-mage-armor'),stand=choice('stand');
    assert(cast&&stand&&turn);assert.equal(state(t,'wizard').incapacitated,false);
    assert.equal(t.session.position('Component Pouch').holder,'wizard');
    assert.equal(state(t,'wizard').inventory.componentPouch,true);
    const [spellQuote]=s.quotes('wizard',cast),[standQuote]=s.quotes('wizard',stand);
    assert.equal(spellQuote.channel,'main');assert.equal(spellQuote.duration,6);assert.equal(spellQuote.cost.slotRank,1);
    assert.equal(spellQuote.cost.cast.components.verbal,true);assert.equal(spellQuote.cost.cast.components.somatic,true);
    assert(spellQuote.cost.cast.components.materials.every(c=>c.focusOrPouchAllowed&&!c.consumed&&!c.minCp));
    assert.equal(standQuote.channel,'movement');assert.equal(standQuote.duration,3);
    assert.deepEqual([...a.slots],slots);assert.equal(a.prone,true,'quotes do not stand or spend');
    for(const id of order)assert.equal(p.start('wizard',choice(id)),id==='stand'?3:6);
    assert.equal(p.now(),0,'both actions begin in the same real window');
    assert.equal(a.slots[0],slots[0]-1);assert.equal(a.slotTurn,true);
    p.wait(2);assert.equal(a.prone,true);assert.equal(state(t,'wizard').defense.effect,'not-cast');
    p.wait(3);assert.equal(a.prone,false);assert.equal(state(t,'wizard').defense.effect,'not-cast');
    assert.equal(s.currentTurn('wizard'),turn);assert.equal(a.slotTurn,true);
    p.wait(6);assert.equal(state(t,'wizard').defense.effect,'active');assert.equal(a.p.ac,13+a.p.stat[1]);
    const rows=A(t).filter(e=>e.type==='completion'&&e.actorId==='wizard');
    assert.deepEqual(rows.map(e=>[e.adapterId,e.startedAt,e.at,e.channel]),[['stand',0,3,'movement'],['self-mage-armor',0,6,'main']]);
    assert.equal(rows[0].information[0].movementSpent,15);assert.equal(rows[0].payment,null);
    assert.equal(rows[1].payment.paid,true);
    const paid=A(t).filter(e=>e.type==='payment'&&e.actorId==='wizard'&&e.accepted);
    assert.equal(paid.length,1);assert.equal(paid[0].adapterId,'self-mage-armor');
    assert.equal(a.slots[0],slots[0]-1);assert.equal(a.slotTurn,true);
    assert.equal(a.special.ownerTurns,owners);assert.equal(s.lastOwnTurn('wizard'),turn);assert.equal(s.currentTurn('wizard'),null);
    assert.deepEqual(t.result().coverage.executionFaults,[]);
  }
});

test('a source-inert original Rogue can be replaced by another real actor with the actual tool',()=>{
  for(const [seed,worker] of [[1,'cleric'],[2,'wizard']]){
    const t=openFungi({level:2,seed}),p=t.player,actors=[...t.day.party],io=t.party.actors.map(m=>m.io);
    walk(t,'b6');t.day.party[3].incapacitated=true; // prior independent control fixture; no player spell claimed
    battle(t);
    const clear=events(t,'Shatter Fire Crystal')[0];assert(clear);assert.equal(clear.actorId,worker);assert.equal(clear.detail.tool,'crowbar');
    const take=events(t,'take-item').find(e=>e.detail.actorId===worker&&e.detail.item==='crowbar');assert(take);
    assert.equal(take.detail.fromHolder,'rogue');assert.equal(take.detail.cost.objectInteraction,1);assert(take.detail.reach<=5+1e-8);
    assert(take.effects.some(e=>e.kind==='custody'&&e.entityId==='crowbar'&&e.toHolder===worker));
    assert(take.after[worker].state.inventory.held.includes('crowbar'));assert(clear.after[worker].state.inventory.held.includes('crowbar'));assert(A(t).indexOf(take)<A(t).indexOf(clear));assert.equal(clear.payment.cost.main,1);
    assert.equal(t.party.actors.find(m=>m.id===worker).actor.p.stat[0],-1);assert(!Object.hasOwn(clear.detail,'dc'));
    assert(t.day.party[3].incapacitated);assert.deepEqual(t.result().coverage.executionFaults,[]);sameActors(t,actors,io);
  }
});

test('actual handover has reach, a giver turn, one free interaction and separate Utilize cost',()=>{
  const t=openFungi({level:2}),p=t.player;
  assert.equal(option(t,'cleric','handle-item',d=>d.kind==='take'&&d.item==='Rapier'),undefined,'held object requires its giver');
  assert.throws(()=>p.start('rogue',{adapterId:'handle-item',kind:'give',item:'Rapier',to:'warlock',channel:'object'}),/not an observed/,'diagonal assembly positions are beyond 5 feet');
  handle(t,'rogue','draw','crowbar');const turn=t.session.currentTurn('rogue'),owners=t.day.party[3].special.ownerTurns;
  for(let i=0;i<3;i++)p.view('rogue');assert.equal(t.session.currentTurn('rogue'),turn);assert.equal(t.day.party[3].special.ownerTurns,owners);
  assert.throws(()=>p.start('rogue',{adapterId:'handle-item',kind:'give',item:'crowbar',to:'cleric',channel:'object'}),/not an observed/);
  const d=option(t,'rogue','handle-item',d=>d.kind==='give'&&d.item==='crowbar'&&d.to==='cleric'&&d.channel==='main');assert(d);
  assert.equal(p.start('rogue',d),6);
  assert.throws(()=>p.start('rogue',d),/occupied|action window|no Seagrow action quote/);
  p.wait(p.now()+6);assert.equal(t.session.position('crowbar').holder,'cleric');assert.equal(state(t,'cleric').inventory.freeHands,0);
  const given=A(t).find(e=>e.type==='completion'&&e.adapterId==='handle-item'&&e.declaration.kind==='give');
  assert.equal(given.actorId,'rogue');assert.equal(given.channel,'main');assert.equal(given.elapsed,6);
  assert.equal(t.day.party[1].special.ownerTurns??0,0,'receiving does not mint a recipient turn');
  const remote=openFungi(),q=remote.player;handle(remote,'rogue','draw','crowbar');
  const offer=option(remote,'rogue','handle-item',d=>d.kind==='give'&&d.item==='crowbar'&&d.to==='wizard'&&d.channel==='main');assert(offer);
  q.start('rogue',offer);const walk=option(remote,'wizard','walk',d=>d.to==='camp');assert(walk);q.start('wizard',walk);q.wait(6);
  assert.equal(remote.session.position('crowbar').holder,'rogue','no reach proof while the receiver is travelling');
  assert(A(remote).some(e=>e.type==='failure'&&e.adapterId==='handle-item'&&!e.modelError));
  assert.deepEqual(remote.result().coverage.executionFaults,[]);
});

function quotes(t,id,name,family){
  const m=t.party.actors.find(m=>m.id===id);
  return m.sourceInventory.filter(g=>g.resource===name&&g.families?.includes(family)).flatMap(g=>m.io.enumerate({actorId:id,claim:{spell:name,route:family,grantId:g.grantId}},m.io.snapshot()));
}

test('shield plus tool leaves no somatic/material hand, while real V-only Healing Word still pays and heals',()=>{
  const t=openFungi({level:2,seed:1}),p=t.player;handle(t,'cleric','take','crowbar');
  assert.equal(state(t,'cleric').inventory.freeHands,0);assert(state(t,'cleric').inventory.usingShield);
  assert.equal(quotes(t,'cleric','Sacred Flame','cantrip').length,0);assert.equal(quotes(t,'cleric','Guidance','cantrip').length,0);
  assert(quotes(t,'cleric','Healing Word','slot').length);assert(quotes(t,'cleric','Command','slot').length,'V-only payment remains legal; Command effects have separate real source cases');
  walk(t,'b6');Object.assign(t.day.party[3],{hp:0,stable:true,incapacitated:true});battle(t);
  const heal=events(t,'Healing Word').find(e=>e.detail.target==='rogue');assert(heal);
  assert.equal(heal.before.cleric.state.inventory.freeHands,0);assert(heal.detail.healed>0);assert(t.day.party[3].incapacitated,'healing does not erase another control');
  const step=A(t).find(e=>e.id===heal.nativeStep);assert(step.payments.some(q=>q.actorId==='cleric'&&q.spell==='Healing Word'&&q.family==='slot'));
  const clear=events(t,'Shatter Fire Crystal')[0];assert(clear&&clear.actorId==='cleric');
  const observation=events(t,'pc-decision').find(e=>e.detail.actorId==='cleric').detail.observation;
  assert.equal(observation.spells.find(s=>s.name==='Command').status,'partial');
  assert.deepEqual(observation.spells.find(s=>s.name==='Command').boundOptions,['Halt','Drop']);
  assert(t.result().coverage.unimplemented.some(x=>/invocation\/focus/.test(x)));assert.deepEqual(t.result().coverage.executionFaults,[]);
  const full=openFungi();handle(full,'rogue','give','Rapier','object','wizard');handle(full,'wizard','take','crowbar');
  assert.equal(state(full,'wizard').inventory.freeHands,0);assert.equal(state(full,'wizard').inventory.componentPouch,true);
  assert.equal(quotes(full,'wizard','Magic Missile','slot').length,0);assert.equal(quotes(full,'wizard','Mage Armor','slot').length,0);
});

test('private NPC HP does not alter equal public decisions; real public changes can alter work',()=>{
  const a=openFungi({level:2,seed:10}),b=openFungi({level:2,seed:10});b.referee.registry.setHiddenNpcHp('drake-1',1);
  for(const id of a.player.ids)assert.deepEqual(a.player.view(id),b.player.view(id));
  for(const t of [a,b]){walk(t,'b6');assert(t.player.enterB6());while(!events(t,'pc-decision').length)t.player.wait(t.player.now()+1);}
  const x=events(a,'pc-decision')[0].detail,y=events(b,'pc-decision')[0].detail;
  assert.deepEqual(x.observation,y.observation);assert.deepEqual(x.decision,y.decision);
  assert(x.observation.foes.every(f=>Object.keys(f).sort().join()==='id,name,point'));
  assert.deepEqual(chooseFungiAction(x.observation),x.decision);assert(Object.isFrozen(x.observation));
  while(a.player.inCombat())a.player.wait(a.player.now()+1);
  const clear=events(a,'pc-decision').find(e=>e.detail.decision.kind==='whack');assert(clear);
  assert.equal(clear.detail.observation.vent.condition,'intact');assert(!clear.detail.observation.foes.some(f=>f.id==='fire-snake'));
  assert(events(a,'pc-decision').some(e=>e.detail.observation.vent.condition==='shattered'&&e.detail.observation.foes.some(f=>f.id==='fire-snake')));
  assert.equal(b.result().coverage.testingOnly,true);
});

test('the complete public controller cannot read referee results during its choices',()=>{
  const t=openFungi({level:2,seed:10});let reports=0;
  const p={player:t.player,result(){reports++;return t.result();}};
  for(const name of ['day','party','session','referee'])Object.defineProperty(p,name,{get(){throw Error('private read '+name);}});
  assert(playFungi(p).coverage.routeVerified);assert.equal(reports,1);
});

test('a qualifying held weapon can clear the source crystal; contact damage and actual drops persist',()=>{
  const bow=openFungi({seed:4,geometry:'deep',policy:'rush'});const r=playFungi(bow);
  const clear=events(bow,'Shatter Fire Crystal')[0];assert(clear);assert.equal(clear.detail.tool,'Shortbow');
  assert(clear.before[clear.actorId].state.inventory.held.includes('Shortbow'));assert(clear.detail.improvisedWhackRule);
  assert.equal(r.coverage.routeVerified,false);assert.deepEqual(r.coverage.executionFaults,[]);
  const t=openFungi({level:2,seed:12});rogueKit(t);walk(t,'b6');battle(t);
  const heated=events(t,'Heated Body');assert(heated.length);assert(heated.every(e=>e.detail.amount>0&&e.detail.parts[0].type==='fire'));
  assert(events(t,'Rapier').some(e=>e.detail.target==='fire-snake'&&e.detail.damage?.parts[0].rule==='resistant'));
  const drop=events(t,'drop-held-items').find(e=>e.detail.actorId==='rogue');assert(drop);
  assert(drop.effects.every(e=>e.kind==='custody'&&e.fromHolder==='rogue'&&e.toHolder===null));
  assert(drop.after.rogue.state.inventory.held.length===0);assert.deepEqual(t.result().coverage.executionFaults,[]);
});

test('Shortbow ammo is personal public availability, never a late execution exception',()=>{
  for(const kind of ['empty','transferred']){
    const t=openFungi({level:2,seed:10});
    if(kind==='empty')t.referee.registry.setInitialArrows(0);else handle(t,'wizard','take','Arrows (20)');
    assert.equal(state(t,'rogue').inventory.arrows,0);walk(t,'b6');battle(t);
    assert.equal(events(t,'Shortbow').length,0);assert.deepEqual(t.result().coverage.executionFaults,[]);
    const observations=events(t,'pc-decision').filter(e=>e.detail.actorId==='rogue').map(e=>e.detail.observation);
    assert(observations.length);assert(observations.every(o=>o.weapons.find(w=>w.name==='Shortbow').ready===false));
    if(kind==='transferred'){assert.notEqual(t.session.position('Arrows (20)').holder,'rogue');if(t.session.position('Arrows (20)').holder===null)assert(events(t,'drop-held-items').some(e=>e.detail.actorId==='wizard'&&e.detail.items.includes('Arrows (20)')));}
  }
});

test('entering visible reach is distinct from leaving reach without a bound opportunity attack',()=>{
  const base={actorId:'worker',point:[0,0],movement:30,allies:[{id:'worker',point:[0,0]}],foes:[{id:'guard',point:[10,0]}]};
  assert.equal(moveOffer(base,[5,0]).status,'ready');
  const out=moveOffer({...base,point:[5,0]},[0,0]);assert.equal(out.status,'unbound');assert.match(out.reason,/leaving hostile reach/);
});

test('actual paid relay of the kit lets the Warlock use its held Rapier for the same source work',()=>{
  const t=openFungi({level:2,seed:1}),actors=[...t.day.party],io=t.party.actors.map(m=>m.io);
  handle(t,'rogue','give','Rapier','main','wizard');handle(t,'wizard','give','Rapier','main','warlock');
  for(const item of ['crowbar','Shortbow']){
    handle(t,'wizard','take',item,'main');handle(t,'wizard','give',item,'main','warlock');handle(t,'warlock','stow',item,'main');
  }
  assert.equal(t.player.now(),48);assert.equal(t.session.position('Rapier').holder,'warlock');
  assert(state(t,'warlock').inventory.held.includes('Rapier'));
  walk(t,'b6');battle(t);
  const clear=events(t,'Shatter Fire Crystal')[0];assert(clear);assert.equal(clear.actorId,'warlock');assert.equal(clear.detail.tool,'Rapier');
  assert.equal(clear.payment.cost.main,1);assert.equal(clear.detail.weaponOrTool,'5etools-src/data/items-base.json#/baseitem/157');
  assert(!Object.hasOwn(clear.detail,'dc'));assert.deepEqual(t.result().coverage.executionFaults,[]);sameActors(t,actors,io);
});


test('own held Wizard spellbook is an actual focus after pouch handover; S-only and costly materials keep their conditions',()=>{
  const t=openFungi({level:1,seed:2}),p=t.player,m=t.party.actors[0],a=m.actor;
  const initial=a.slots[0],base=10+a.p.stat[1];assert.equal(a.p.ac,base);
  handle(t,'wizard','draw','Component Pouch','main');handle(t,'wizard','give','Component Pouch','main','warlock');
  assert.equal(state(t,'wizard').inventory.componentPouch,false);assert.equal(quotes(t,'wizard','Mage Armor','slot').length,0);
  handle(t,'rogue','give','Rapier','main','wizard');handle(t,'wizard','draw','spellbook','main');
  const snap=m.io.snapshot();assert.equal(snap.state.inventory.freeHands,0);assert(snap.state.inventory.held.includes('spellbook'));
  assert.equal(quotes(t,'wizard','Ray of Frost','cantrip').length,0,'a focus is not a free S-only hand');
  assert.equal(quotes(t,'wizard','Magic Missile','slot').length,0);
  assert(quotes(t,'wizard','Minor Illusion','cantrip').length,'S and noncostly M can use the same held-focus hand');
  assert.equal(quotes(t,'wizard','Find Familiar','slot').length,0,'a spellbook focus does not supply consumed incense');
  const grant=m.sourceInventory.find(g=>g.resource==='Mage Armor'&&g.families.includes('slot'));
  const req={actorId:m.id,claim:{spell:'Mage Armor',route:'slot',grantId:grant.grantId}},q=m.io.enumerate(req,snap)[0];assert(q);
  handle(t,'wizard','give','spellbook','main','warlock');
  assert.equal(m.io.commit(req,{...q,expectedVersion:snap.version,actionId:'old-book-custody',phase:'start'}),false);
  assert.equal(quotes(t,'wizard','Mage Armor','slot').length,0);assert.equal(a.slots[0],initial);
  assert.equal(quotes(t,'warlock','Hex','slot').length,0,'someone else’s Wizard book is not a Warlock focus, even with both hands full');
  handle(t,'warlock','give','spellbook','main','wizard');
  assert.equal(state(t,'wizard').inventory.freeHands,0);act(t,'wizard','self-mage-armor');
  assert.equal(a.slots[0],initial-1);assert.equal(a.p.ac,13+a.p.stat[1]);
  assert.equal(t.party.actors[0].actor,a);assert.equal(t.day.party[0],a);
  handle(t,'wizard','give','spellbook','main','warlock');
  assert.equal(quotes(t,'wizard','Mage Armor','slot').length,0);
  assert.equal(a.p.ac,13+a.p.stat[1],'losing a focus does not end the already cast non-concentration armor');
  assert.deepEqual(t.result().coverage.executionFaults,[]);
});


test('XPHB allied spaces have no added movement tax; real entry still cannot end in another occupied space',()=>{
  const view={actorId:'worker',point:[0,0],movement:30,allies:[{id:'worker',point:[0,0]},{id:'ally',point:[10,0]}],foes:[]};
  assert.equal(movementCost(view,[30,0]),30);
  const move=moveOffer(view,[30,0]);assert.equal(move.status,'ready');assert.equal(move.cost,30);assert.deepEqual(move.to,[30,0]);
  assert.equal(moveOffer(view,[10,0]).status,'unbound','ending inside another creature remains prohibited');
  const t=openFungi({level:2,seed:10});playFungi(t);
  const moves=events(t,'approach');assert(moves.length);
  for(const e of moves){assert.equal(e.detail.movementCost,e.detail.feet);assert.match(e.detail.spaceRuleRef,/book-xphb\.json#\/bookData\/0\/data\/1\/entries\/16\/entries\/3\/entries\/9$/);}
  assert.deepEqual(t.result().coverage.executionFaults,[]);
});

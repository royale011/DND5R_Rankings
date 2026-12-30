import assert from 'node:assert/strict';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {test} from 'node:test';
const {openAmbush,playAmbush,times}=await import(pathToFileURL(join(process.argv[2],'adventure/ambush.mjs')));
const A=t=>t.session.audit(),ev=(t,action)=>A(t).filter(e=>e.detail?.action===action);
const state=(t,id)=>t.player.view(id).observation.own.state;
const at=(t,id)=>t.session.position(id).at;
const opt=(t,id,a,f=()=>true)=>t.player.view(id).attempts.find(d=>d.adapterId===a&&f(d));
function act(t,id,a,f){const d=opt(t,id,a,f);assert(d,`${id}: ${a}`);const n=t.player.start(id,d);t.player.wait(t.player.now()+n);}
const go=(t,to)=>act(t,'rogue','travel-party',d=>d.to===to);
function fight(t,room){assert(t.player.enter(room));while(t.session.nativeActive)t.player.wait(t.player.now()+1);}
function road(t){go(t,'junction');act(t,'rogue','inspect-road');fight(t,'road');}
function finish(t){t.player.wait(times.horizon);return t.result();}
function receipt(t,id){return A(t).find(e=>e.type==='completion'&&e.effects?.some(f=>f.kind==='transfer'&&f.ids.includes(id)&&f.to==='village'));}
function continuous(t,actors,io){
  t.party.actors.forEach((m,i)=>{assert.equal(m.actor,actors[i]);assert.equal(t.day.party[i],actors[i]);assert.equal(m.io,io[i]);
    assert.equal(state(t,m.id).hp,actors[i].hp);assert.deepEqual(state(t,m.id).slots,[...actors[i].slots]);});
  assert(Math.abs(t.day.hours*3600-t.player.now())<1e-6);
}

test('Lv2 seed 13: actual two cargo crossings, fleeing NPC, H6 and living village delivery',()=>{
  const t=openAmbush({level:2,seed:13}),actors=[...t.day.party],io=t.party.actors.map(m=>m.io);
  let reports=0;
  const controller={player:t.player,result:()=>{reports++;return t.result();}};
  for(const name of ['referee','session','day','party'])Object.defineProperty(controller,name,{get(){throw Error('controller read private authority: '+name);}});
  const r=playAmbush(controller);assert.equal(reports,1);
  assert(r.coverage.routeVerified);assert.equal(r.coverage.rankEligible,false);assert.equal(r.coverage.complete,false);
  assert.equal(r.score.scope,'task-outcome-only');assert.equal(r.score.value,1);assert.deepEqual(r.score.parts.map(p=>p.weight),[[75,1],[25,1]]);
  assert.deepEqual(r.coverage.executionFaults,[]);assert.deepEqual(r.coverage.material,[]);
  assert.equal(r.guide.at,'village');assert.equal(r.guide.dead,false);assert(r.guide.rescuedAt<receipt(t,'guide').at);
  assert.deepEqual(r.carts.map(c=>c.state),['arrived','arrived']);assert(r.carts[0].arrived<r.carts[1].arrived);
  const arrivals=A(t).filter(e=>e.type==='world'&&e.adapterId==='cart-arrive');assert.equal(arrivals.length,2);
  for(const [i,e] of arrivals.entries()){
    const c=r.carts[i],f=e.effects.find(f=>f.kind==='transfer');
    assert.deepEqual(f.ids,[c.id,c.driver,c.horse]);assert.equal(f.from,'approach');assert.equal(f.to,'past-junction');
    assert.equal(e.at-c.depart,c.seconds);assert.equal(f.capacity,2700);assert.equal(f.loads.reduce((n,l)=>n+l.units,0),780);
    assert(e.effects.some(f=>f.subject===c.id&&f.value==='intact'));
  }
  const initial=ev(t,'encounter-start');assert.equal(initial.length,2);assert.equal(initial[0].detail.initial.length,4);
  assert(initial[0].detail.surprise);assert.equal(initial[1].detail.initial.length,8);
  const [fled]=ev(t,'escaped-road');assert(fled&&fled.detail.hp>0);
  const arrived=A(t).find(e=>e.adapterId==='runner-arrives'&&e.type==='world');assert(arrived);
  assert.equal(arrived.at-fled.at,6000);assert.equal(arrived.information[0].hp,fled.detail.hp);
  assert(initial[1].detail.initial.includes(fled.detail.id));assert(arrivals[0].at<arrived.at,'road safe after actual retreat before runner reaches den');
  const roadEnd=A(t).find(e=>e.type==='native-step'&&e.actionId===initial[0].actionId&&e.done);assert.equal(roadEnd.result.killed,3);assert.equal(roadEnd.result.won,true);
  assert.deepEqual(initial[1].detail.guide,{dead:false,failures:0,hp:1,stable:false,successes:0});
  const [push]=ev(t,'Push Sildar');assert(push);assert.equal(push.detail.height,10);assert(push.detail.amount>=1&&push.detail.amount<=6);
  assert.equal(push.detail.after.dead,false);assert.equal(push.detail.after.hp,0);
  assert(ev(t,'Healing Word').some(e=>e.detail.target==='guide'&&e.detail.healed>0));
  assert(ev(t,'Scimitar').length&&ev(t,'Multiattack').length&&ev(t,'Javelin').length);
  const rest=t.party.rests.history();assert.equal(rest.filter(e=>e.type==='period-finished').length,4);
  for(const id of t.player.ids){const start=rest.find(e=>e.type==='start'&&e.actorId===id),end=rest.find(e=>e.type==='period-finished'&&e.actorId===id);assert.equal(end.at-start.at,3600);}
  const enter=A(t).find(e=>e.type==='completion'&&e.declaration?.adapterId==='travel-party'&&e.declaration.to==='h6');
  const native=A(t).find(e=>e.type==='native-step'&&e.actionId===initial[1].actionId);
  for(const id of t.player.ids){assert.deepEqual(enter.after[id].state.slots,native.before[id].state.slots);assert.equal(enter.after[id].state.hp,native.before[id].state.hp);}
  const steps=new Map(A(t).filter(e=>e.type==='native-step').map(e=>[e.id,e]));
  for(const name of ['Magic Missile','Healing Word','Sacred Flame','Ray of Frost','Eldritch Blast']){
    const rows=ev(t,name);assert(rows.length,name);
    for(const e of rows){const q=steps.get(e.nativeStep);assert(q?.payments.some(p=>p.spell===name&&p.kind==='Actor.pay'));}
  }
  for(const e of ev(t,'Disengage and Dash'))assert.deepEqual(e.payment.cost,{bonus:1,main:1});
  assert.equal(20-state(t,'rogue').inventory.arrows,ev(t,'Shortbow').length);
  assert(r.loans.budgetCp>r.loans.vehiclesCp);assert.equal(r.loans.hirelingsCp,80);assert(r.loans.hirelingSourceRef.includes('book-xphb'));
  assert(receipt(t,'guide').information[0].bearerLoads.every(x=>x.strength===10&&x.lb<=x.capacity));
  assert(A(t).some(e=>e.type==='own-turn-start'));assert(A(t).some(e=>e.type==='own-turn-end'));
  continuous(t,actors,io);
});

test('a slow cart has its own crossing; a late second cart cannot inherit the first',()=>{
  const t=openAmbush({level:2,seed:13,secondSeconds:300}),p=t.player;road(t);
  act(t,'rogue','send-cart',d=>d.cart==='cart1');act(t,'rogue','send-cart',d=>d.cart==='cart2');
  const first=t.result().carts[0].due,second=t.result().carts[1].due;
  assert(second>first);p.wait(first);assert.equal(at(t,'cart1'),'past-junction');assert.equal(at(t,'cart2'),'approach');
  p.wait(second-1);assert.equal(at(t,'cart2'),'approach');p.wait(second);assert.equal(at(t,'cart2'),'past-junction');
  const late=openAmbush({level:2,seed:13,secondDelay:times.horizon}),r=playAmbush(late);
  assert.equal(r.carts[0].state,'arrived');assert.equal(r.carts[1].arrived,null);assert.equal(at(late,'cart2'),'approach');
  assert.equal(r.score.parts[0].value,.5);assert.equal(r.score.parts[1].value,true);assert.equal(r.score.value,.625);
});

test('rescuing the living hostage without return awards no village result',()=>{
  const t=openAmbush({level:2,seed:13}),r=playAmbush(t,{returnGuide:false});
  assert(r.guide.rescuedAt!==null);assert.equal(r.guide.bound,false);assert.equal(r.guide.dead,false);
  assert.equal(r.guide.at,'h6');assert.equal(receipt(t,'guide'),undefined);assert.equal(r.score.value,.75);
  assert.equal(r.score.parts[1].value,false);assert.equal(r.coverage.routeVerified,false);
});

test('stable zero-HP passenger may arrive alive; real load and same-clock recovery',()=>{
  const t=openAmbush({level:2,seed:13}),p=t.player;playAmbush(t,{returnGuide:false,finish:false});
  act(t,'rogue','load-litter');
  while(t.day.party.some(a=>a.hp===0&&!a.dead))p.wait(t.referee.registry.lifeDue());
  go(t,'threshold');go(t,'junction');
  const d=opt(t,'rogue','travel-party',x=>x.to==='village'),n=p.start('rogue',d),arrive=p.now()+n;
  p.wait(arrive-1);
  // Authority-side preexisting-injury fixture at the end of a protected ride.
  // It tests delivery/recovery semantics, not a claimed player attack or cast.
  const g=t.referee.registry.guide;Object.assign(g,{hp:0,dead:false,stable:true,failures:0,successes:0});
  p.wait(arrive);const e=receipt(t,'guide');assert(e);assert.equal(e.after.guide.state.hp,0);assert.equal(e.after.guide.state.dead,false);
  assert.equal(e.after.guide.state.incapacitated,true);assert.equal(g.transport,'litter');
  const due=t.referee.registry.lifeDue();assert(due-arrive>=3599&&due-arrive<=4*3600);
  p.wait(due-1);assert.equal(g.hp,0);p.wait(due);assert.equal(g.hp,1);
  const life=A(t).find(e=>e.type==='world'&&e.adapterId==='life'&&e.before.guide.state.hp===0&&e.after.guide.state.hp===1);
  assert(life);assert.equal(life.at,due);assert.equal(finish(t).score.parts[1].value,true);
});

test('missing bearers or excessive loads block scoring, never infer PC Strength from modifiers',()=>{
  for(const options of [{bearers:false},{guideWeight:400}]){
    const t=openAmbush({level:2,seed:13,...options}),r=playAmbush(t);
    assert.equal(r.guide.at,'h6');assert.equal(r.guide.transport,null);assert.equal(r.score.value,null);
    assert.equal(r.score.parts[1].value,null);assert(r.coverage.material.some(g=>/bearer|capacity|Strength/.test(g.reason)));
    assert.equal(receipt(t,'guide'),undefined);assert.deepEqual(r.coverage.executionFaults,[]);
  }
});

test('Lv1 seed 1 keeps native death saves and 1d4-hour stable recovery after actual defeat',()=>{
  const t=openAmbush({level:1,seed:1});playAmbush(t,{finish:false});
  assert(t.day.party.some(a=>a.dead));assert(t.day.party.some(a=>a.hp===0&&a.stable&&!a.dead));
  assert(ev(t,'native-death-save').some(e=>e.detail.after.dead));
  const scheduled=ev(t,'stable-recovery-scheduled');assert(scheduled.length);
  for(const e of scheduled){assert.equal(e.detail.due-e.at,e.detail.hours*3600);assert(e.detail.hours>=1&&e.detail.hours<=4);}
  const dead=t.day.party.filter(a=>a.dead),stable=t.party.actors.filter(m=>m.actor.hp===0&&m.actor.stable&&!m.actor.dead);
  finish(t);assert(dead.every(a=>a.dead&&a.hp===0));assert(stable.every(m=>m.actor.hp===1&&!m.actor.dead));assert.equal(at(t,'guide'),'h6');
  assert(stable.every(m=>A(t).some(e=>e.adapterId==='life'&&e.type==='world'&&e.before[m.id].state.hp===0&&e.after[m.id].state.hp===1)));
});

test('zero HP outside a fight gets scheduled death saves; no frozen all-day casualty',()=>{
  const t=openAmbush({level:2,seed:13}),p=t.player,a=t.day.party[0];
  Object.assign(a,{hp:0,dead:false,stable:false,failures:2,successes:0});
  p.wait(60);assert(a.dead||a.stable||a.hp>0);
  const life=A(t).filter(e=>e.adapterId==='life'&&e.type==='world');
  assert(life.some(e=>e.before.wizard.state.hp===0&&JSON.stringify(e.before.wizard.state)!==JSON.stringify(e.after.wizard.state)));
  assert(Math.abs(t.day.hours*3600-p.now())<1e-6);
});

test('source-IO payment refusal and interruption keep genuine balances and action windows',()=>{
  const t=openAmbush({level:2,seed:13}),p=t.player,w=t.day.party[0];
  const before=w.slots[0],d=opt(t,'wizard','self-mage-armor');assert(d);
  const n=p.start('wizard',d);assert.equal(w.slots[0],before-1);
  assert(t.session.interrupt('wizard','fixture interrupts the already paid casting','test:1A-interruption'));
  p.wait(p.now()+n);assert.equal(w.slots[0],before-1);assert.equal(state(t,'wizard').defense.effect,'not-cast');
  assert(A(t).some(e=>e.type==='interruption'&&e.actorId==='wizard'));
  const dry=openAmbush({level:2,seed:13}),s=dry.session;
  s.scheduleOwnTurn({actorId:'wizard',at:0,sourceRef:'test:1A-payment-window'});dry.player.wait(0);
  const declaration=opt(dry,'wizard','self-mage-armor'),[q]=s.quotes('wizard',declaration);assert(q);
  dry.day.party[0].slots[0]=0;assert.throws(()=>s.start(q),/stale quote version/);
  assert.equal(opt(dry,'wizard','self-mage-armor'),undefined);assert.equal(state(dry,'wizard').defense.effect,'not-cast');
  assert.equal(dry.day.party[0].slots[0],0);
});

test('private changes do not leak into initial menus; unknown sources and negotiation withhold scores',()=>{
  const t=openAmbush({level:2,seed:13}),variants=[openAmbush({level:2,seed:13,source:'unseen'}),
    openAmbush({level:2,seed:13,secondDelay:times.horizon}),openAmbush({level:2,seed:13,guideWeight:400})];
  for(const q of variants)for(const id of t.player.ids)assert.deepEqual(q.player.view(id),t.player.view(id));
  assert.throws(()=>t.player.view('guide'),/party observations/);
  assert.throws(()=>t.player.start('rogue',{adapterId:'travel-party',to:'h6'}),/not an observed/);
  const hidden=variants[0],r=playAmbush(hidden);assert.equal(r.score.value,null);assert.equal(r.coverage.routeVerified,false);
  assert(r.coverage.executionFaults.some(x=>/unseen or uncertified/.test(x.reason)));
  const talk=openAmbush({level:2,seed:13,policy:'parley'}),pr=playAmbush(talk);
  assert.equal(pr.score.parts[1].value,null);assert.equal(pr.score.value,null);
  assert(pr.coverage.material.some(g=>/negotiation/.test(g.reason)));assert.equal(receipt(talk,'guide'),undefined);
});

test('Medicine DC 10 and kit use are reachable, paid actions, not forbidden alternatives',()=>{
  for(const method of ['Medicine','kit']){
    const t=openAmbush({level:2,seed:13}),p=t.player;playAmbush(t,{returnGuide:false,finish:false});
    if(opt(t,'rogue','approach-guide'))act(t,'rogue','approach-guide');
    const g=t.referee.registry.guide;Object.assign(g,{hp:0,dead:false,stable:false,failures:0,successes:0});
    const before=state(t,'rogue').inventory.kitUses,start=p.now();
    act(t,'rogue','stabilize-guide',d=>d.method===method);
    const e=A(t).findLast(e=>e.adapterId==='stabilize-guide'&&e.type==='completion');assert(e);
    assert.equal(e.at-e.startedAt,6);assert(e.startedAt>=start);assert(e.information[0].reach===5);
    if(method==='kit'){assert.equal(state(t,'rogue').inventory.kitUses,before-1);assert.equal(g.stable,true);}
    else {const info=e.information[0];assert.equal(info.dc,10);assert.equal(info.passed,info.face+info.modifier>=10);
      assert.equal(state(t,'rogue').inventory.kitUses,before);assert.equal(g.stable,info.passed);}
    assert.deepEqual(t.result().coverage.executionFaults,[]);
  }
});

test('Sildar can actually die after the push; a dead hostage never becomes a village delivery',()=>{
  const t=openAmbush({level:1,seed:14}),r=playAmbush(t);
  assert(ev(t,'Push Sildar').length);assert(ev(t,'guide-death-save').some(e=>e.detail.after.dead));
  assert.equal(r.guide.hp,0);assert.equal(r.guide.dead,true);assert.equal(r.guide.rescuedAt,null);
  assert.equal(receipt(t,'guide'),undefined);assert.notEqual(r.score.parts[1].value,true);
});

test('road defeat leaves unconscious characters, and unimplemented robbery/recovery is a gap',()=>{
  // The newly legal combat KO healing changes seed2. Seed24 is a natural
  // current-source defeat; no damage, DC or resource is changed to create it.
  const t=openAmbush({level:1,seed:24});playAmbush(t,{finish:false});
  assert(t.result().battle.road.lost);assert(t.day.party.every(a=>a.hp===1&&!a.dead&&a.incapacitated));
  const r=finish(t);assert(t.day.party.every(a=>a.hp===1&&!a.dead&&!a.incapacitated));
  assert.equal(r.score.value,null);assert(r.coverage.material.some(g=>/Post-defeat robbery/.test(g.reason)));
});

// This second complete route was added because source-correct first aid changes
// the branch: it is a mechanism regression, not evidence of a completion rate.
test('Lv2 seed 7 uses the real kit, carries Sildar at 0 HP, and recovers during return',()=>{
  const t=openAmbush({level:2,seed:7}),r=playAmbush(t);
  assert.equal(r.score.value,1);assert.equal(r.guide.dead,false);
  const kit=ev(t,"Healer's Kit");assert.equal(kit.length,1);
  const loaded=A(t).find(e=>e.adapterId==='load-litter'&&e.type==='completion');assert(loaded);
  assert.equal(loaded.after.guide.state.hp,0);assert.equal(loaded.after.guide.state.stable,true);
  assert.equal(loaded.after.guide.state.transport,'litter');
  assert.equal(state(t,'rogue').inventory.kitUses,9);
  assert(A(t).some(e=>e.adapterId==='life'&&e.type==='world'&&e.before.guide.state.hp===0&&e.after.guide.state.hp===1));
  assert.deepEqual(r.coverage.executionFaults,[]);
});

function knockedRogue(){
  const t=openAmbush({level:1,seed:12});road(t);
  const a=t.day.party[3];assert.equal(a.hp,1);assert(state(t,'rogue').incapacitated);
  assert(t.referee.registry.knockout('rogue'));assert(t.referee.registry.prone.has('rogue'));
  assert.equal(t.session.position('Rapier').holder,null);assert.equal(at(t,'Rapier'),'junction');return t;
}
function knockedWarlock(){
  const t=openAmbush({level:1,seed:7});road(t);
  assert.equal(t.day.party[2].hp,1);assert(state(t,'warlock').incapacitated);
  assert(t.referee.registry.knockout('warlock'));assert(t.referee.registry.prone.has('warlock'));
  assert(opt(t,'cleric','heal',d=>d.target==='warlock'));return t;
}

test('paid HP healing ends only road KO; temporary/zero healing, Prone and equipment stay distinct',()=>{
  const t=knockedWarlock(),p=t.player,a=t.day.party[2],slots=t.day.party[1].slots[0],npc=t.referee.registry;
  a.temp=30;p.wait(p.now()+1);assert(state(t,'warlock').incapacitated);assert(npc.knockout('warlock'));
  // Referee-side zero-restoration probe: no spell or payment is claimed.
  assert.equal(npc.heal('warlock',0,p.now()),0);assert(npc.knockout('warlock'));
  act(t,'cleric','heal',d=>d.target==='warlock');
  assert(a.hp>1);assert.equal(a.temp,30);assert.equal(t.day.party[1].slots[0],slots-1);
  assert.equal(state(t,'warlock').incapacitated,false);assert.equal(npc.knockout('warlock'),false);
  assert(npc.prone.has('warlock'));
  assert.deepEqual(t.result().coverage.executionFaults,[]);
  for(const field of ['direct','special']){
    const q=knockedWarlock(),b=q.day.party[2],r=q.referee.registry;
    if(field==='direct')b.incapacitated=true;else b.special.incapacitated=true;
    act(q,'cleric','heal',d=>d.target==='warlock');assert.equal(r.knockout('warlock'),false);assert(state(q,'warlock').incapacitated);
    q.player.wait(4000);assert(state(q,'warlock').incapacitated,'stale KO expiry cannot remove independent control');
    if(field==='direct')b.incapacitated=false;else b.special.incapacitated=false;
    assert.equal(state(q,'warlock').incapacitated,false);assert(r.prone.has('warlock'));
  }
  // The Rogue now gets this heal during the natural level-2 seed4 fight.
  // Inspect the actual payment step, before its later own turn can retrieve.
  const q=openAmbush({level:2,seed:4});road(q);
  const heal=ev(q,'Healing Word').find(e=>e.detail.target==='rogue'&&e.detail.before.hp===1);assert(heal);
  const step=A(q).find(e=>e.id===heal.nativeStep);assert(step.payments.some(p=>p.kind==='Actor.pay'&&p.spell==='Healing Word'));
  assert.equal(step.before.rogue.state.incapacitated,true);assert.equal(step.after.rogue.state.incapacitated,false);
  assert(!step.after.rogue.state.inventory.held.includes('Rapier'),'HP healing did not return a dropped weapon');
});

test('KO first aid pays an action and DC10; natural expiry also preserves independent conditions',()=>{
  const t=knockedRogue(),npc=t.referee.registry,hp=t.day.party[3].hp,slots=t.day.party[1].slots[0];
  for(let i=0;i<10&&npc.knockout('rogue');i++)act(t,'cleric','first-aid',d=>d.target==='rogue');
  const attempts=A(t).filter(e=>e.type==='completion'&&e.adapterId==='first-aid');assert(attempts.length>0);
  for(const e of attempts){const r=e.information[0];assert.equal(e.at-e.startedAt,6);assert.equal(r.dc,10);assert.equal(r.passed,r.face+r.modifier>=10);}
  assert(attempts.at(-1).information[0].passed);assert.equal(t.day.party[3].hp,hp);assert.equal(t.day.party[1].slots[0],slots);
  assert.equal(state(t,'rogue').incapacitated,false);assert(npc.prone.has('rogue'));assert.equal(t.session.position('Rapier').holder,null);
  const q=knockedRogue(),a=q.day.party[3];a.incapacitated=true;a.special.incapacitated=true;q.player.wait(4000);
  assert.equal(q.referee.registry.knockout('rogue'),false);assert(state(q,'rogue').incapacitated);
  a.incapacitated=false;assert(state(q,'rogue').incapacitated);a.special.incapacitated=false;assert.equal(state(q,'rogue').incapacitated,false);
  assert(q.referee.registry.prone.has('rogue'));assert.equal(q.session.position('Rapier').holder,null);
});

test('a dropped road weapon cannot be retrieved at matching coordinates in H6',()=>{
  for(const retrieve of [false,true]){
    const t=knockedRogue(),p=t.player;p.wait(p.now()+3600);
    if(retrieve){
      const d=opt(t,'rogue','retrieve-weapon',x=>x.weapon==='Rapier');assert(d);
      assert.equal(p.start('rogue',d),0);p.wait(p.now());assert.equal(t.session.position('Rapier').holder,'rogue');
      assert.throws(()=>p.start('rogue',d),/not an observed/);
    }
    act(t,'rogue','send-cart',d=>d.cart==='cart1');act(t,'rogue','send-cart',d=>d.cart==='cart2');act(t,'rogue','inspect-trail');
    p.restStart();p.wait(p.now()+3600);p.restFinish();go(t,'threshold');act(t,'cleric','light');go(t,'h6');const entered=p.now();fight(t,'h6');
    assert.deepEqual(t.result().coverage.executionFaults,[]);
    if(!retrieve){
      assert.equal(at(t,'Rapier'),'junction');assert.equal(t.session.position('Rapier').holder,null);
      assert.equal(ev(t,'retrieve-dropped-weapon').filter(e=>e.at>=entered&&e.detail.weapon==='Rapier').length,0);
      assert.equal(ev(t,'Rapier').filter(e=>e.at>=entered).length,0,'no attack with an unheld road weapon');
    }else assert.equal(at(t,'Rapier'),'h6');
  }
});

test('litter approach and exit charge the same interior path and update actual positions',()=>{
  const t=openAmbush({level:2,seed:13});assert.equal(t.referee.registry.bearerApproachFeet(),80,'upper ledge: 40 corridor + 20 floor + 20 stairs');
  const r=playAmbush(t);assert.equal(r.score.value,1);
  const load=A(t).find(e=>e.type==='completion'&&e.adapterId==='load-litter');
  assert.equal(load.information[0].feet,70);assert.equal(load.at-load.startedAt,30);
  for(const id of ['guide','bearer1','bearer2']){assert.equal(load.after[id].state.zone,'h6');assert.deepEqual(load.after[id].state.point,[30,0,0]);}
  const out=A(t).find(e=>e.type==='completion'&&e.adapterId==='travel-party'&&e.information[0].from==='h6');
  assert.equal(out.information[0].feet,70);assert.equal(out.at-out.startedAt,14);
  assert(out.information[0].legs.filter(l=>['guide','bearer1','bearer2'].includes(l.id)).every(l=>l.feet===70));
  for(const id of ['guide','bearer1','bearer2']){assert.equal(out.after[id].state.zone,'threshold');assert.deepEqual(out.after[id].state.point,[0,0,0]);}
  const last=A(t).findLast(e=>e.type==='completion'&&e.adapterId==='travel-party');
  for(const id of ['guide','bearer1','bearer2'])assert.equal(last.after[id].state.zone,'village');
  const carts=A(t).filter(e=>e.type==='world'&&e.adapterId==='cart-arrive');
  for(const e of carts)for(const id of e.effects[0].ids.filter(x=>x.startsWith('driver')||x.startsWith('horse')))assert.equal(e.after[id].state.zone,'past-junction');
});

test('natural Lv1 seed42: a healed but still Prone target gives 5-30-ft Javelins disadvantage',()=>{
  const t=openAmbush({level:1,seed:42});playAmbush(t,{returnGuide:false,finish:false});
  const prone=new Set();let checked=0;
  for(const e of A(t)){
    const d=e.detail;if(!d)continue;
    if(d.action==='stand')prone.delete(d.id);
    for(const a of d.attacks??[]){
      if(prone.has(a.target)&&a.range>5&&a.range<=30){assert.equal(a.edge,-1);assert.equal(a.targetProne,true);checked++;}
      if(a.before.hp>0&&a.after.hp===0||a.knockedOut)prone.add(a.target);
    }
  }
  assert(checked>0);assert.deepEqual(t.result().coverage.executionFaults,[]);
});

test('delayed hostile initiative is an explicit gap, not free preparation time',()=>{
  const t=openAmbush({level:2,seed:13}),p=t.player;
  go(t,'junction');act(t,'rogue','inspect-road');p.wait(p.now()+6);fight(t,'road');
  const r=finish(t);assert.equal(r.score.value,null);
  assert(r.coverage.material.some(g=>/pending hostile initiative/.test(g.reason)));
});

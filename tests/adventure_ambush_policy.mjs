import assert from 'node:assert/strict';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {test} from 'node:test';
const root=pathToFileURL(join(process.argv[2],'adventure/'));
const {openAmbush,playAmbush}=await import(new URL('ambush.mjs',root));
const {chooseAction,chooseRecovery,healingWordTarget}=await import(new URL('ambush_policy.mjs',root));
const views=t=>t.player.ids.map(id=>({id,...t.player.view(id)}));
const A=t=>t.session.audit(),done=(t,kind)=>A(t).filter(e=>e.type==='completion'&&e.adapterId===kind);
const state=(t,id)=>t.player.view(id).observation.own.state;
function act(t,id,name,match=()=>true){const d=t.player.view(id).attempts.find(d=>d.adapterId===name&&match(d));assert(d);
  const seconds=t.player.start(id,d);t.player.wait(t.player.now()+seconds);}
function road(t){act(t,'rogue','travel-party',d=>d.to==='junction');act(t,'rogue','inspect-road');
  assert(t.player.enter('road'));while(t.player.inCombat())t.player.wait(t.player.now()+1);}
function guarded(t){
  let reports=0;const c={player:t.player,result:()=>{reports++;return t.result();}};
  for(const k of ['referee','session','day','party'])Object.defineProperty(c,k,{get(){throw Error('policy read referee authority: '+k);}});
  return {c,reports:()=>reports};
}

test('pure recovery selectors use source-observed KO, owned capability and no future facts',()=>{
  const t=openAmbush({level:1,seed:7});road(t);const v=views(t),before=JSON.stringify(v);
  assert.equal(chooseRecovery(v).declaration.adapterId,'first-aid');
  assert.equal(chooseRecovery(v).actorId,'wizard');
  assert.equal(chooseRecovery(v).declaration.target,'warlock');
  const decorated=v.map(x=>({...x,referee:{koUntil:999999,recoveryHours:4,nextD20:20}}));
  assert.deepEqual(chooseRecovery(decorated),chooseRecovery(v));assert.equal(JSON.stringify(v),before);
  const ko={id:'ally',visible:true,alive:true,canRegainHP:true,down:false,knockedOut:true,feet:5};
  const guardedPatient=new Proxy(ko,{get(o,k){assert.ok(['id','visible','alive','canRegainHP','down','knockedOut','feet'].includes(k),'private patient read: '+String(k));return o[k];}});
  assert.equal(healingWordTarget([guardedPatient]),'ally');
  for(const changes of [{visible:false},{alive:false},{canRegainHP:false},{feet:61},{knockedOut:false}])assert.equal(healingWordTarget([{...ko,...changes}]),null);
  assert.equal(healingWordTarget([{...ko,knockedOut:false,down:true}]),'ally');
  const unsupported=v.map(x=>({...x,observation:{...x.observation,visible:{...x.observation.visible,knocked:[]}}}));
  assert.equal(chooseRecovery(unsupported),null,'generic positive-HP incapacity is not a healing-removable KO');
  const none=v.map(x=>({...x,observation:{...x.observation,own:{state:{...x.observation.own.state,incapacitated:true}}}}));
  assert.equal(chooseAction(none,'send-cart'),null);assert.equal(chooseRecovery(none),null);
});

test('natural L1 seed7: an able operator sends carts, actual first aid wakes Warlock, same party reaches H6',()=>{
  const t=openAmbush({level:1,seed:7});road(t);
  assert.equal(state(t,'warlock').hp,1);assert(state(t,'warlock').incapacitated);
  const actors=t.party.actors.map(m=>m.actor),io=t.party.actors.map(m=>m.io),slots=state(t,'cleric').slots.slice();
  const g=guarded(t),r=playAmbush(g.c,{finish:false});assert.equal(g.reports(),1);
  const aids=done(t,'first-aid').filter(e=>e.declaration.target==='warlock');assert.ok(aids.length);
  assert.ok(aids.every(e=>e.actorId==='wizard'&&e.at-e.startedAt===6));
  const win=aids.find(e=>e.information[0].passed);assert(win);
  assert.equal(win.before.warlock.state.hp,1);assert.equal(win.after.warlock.state.hp,1);
  assert.equal(win.after.warlock.state.incapacitated,false);assert.deepEqual(win.after.cleric.state.slots,slots);
  assert.ok(done(t,'send-cart').every(e=>e.actorId!=='warlock'));
  assert.deepEqual(r.carts.map(c=>c.state),['arrived','arrived']);
  assert.ok(A(t).some(e=>e.detail?.action==='encounter-start'&&e.detail.room==='h6'));
  assert.equal(r.controller.stopped,'H6-not-cleared','subsequent genuine defeat is not converted to a successful rescue');
  t.party.actors.forEach((m,i)=>{assert.equal(m.actor,actors[i]);assert.equal(m.io,io[i]);});
  assert.deepEqual(r.coverage.executionFaults,[]);
});

test('natural exhausted L1 seed12: zero Cleric slots select real first aid without HP refill or weapon teleport',()=>{
  const t=openAmbush({level:1,seed:12});road(t);
  assert.equal(state(t,'cleric').slots[0],0);assert(!t.player.view('cleric').attempts.some(d=>d.adapterId==='heal'));
  assert.equal(state(t,'rogue').hp,1);assert(state(t,'rogue').incapacitated);
  assert.equal(t.session.position('Rapier').holder,null);
  const choice=chooseRecovery(views(t));assert.equal(choice.declaration.adapterId,'first-aid');assert.equal(choice.actorId,'cleric');
  const r=playAmbush(guarded(t).c,{finish:false});
  const aid=done(t,'first-aid').find(e=>e.declaration.target==='rogue'&&e.information[0].passed);assert(aid);
  assert.equal(aid.after.rogue.state.hp,1);assert.equal(aid.after.cleric.state.slots[0],0);
  assert.equal(aid.after.rogue.state.incapacitated,false);
  assert(!aid.after.rogue.state.inventory.held.includes('Rapier'));
  const pickup=done(t,'retrieve-weapon').find(e=>e.declaration.weapon==='Rapier');assert(pickup&&pickup.at>=aid.at);
  assert.deepEqual(r.carts.map(c=>c.state),['arrived','arrived']);assert.deepEqual(r.coverage.executionFaults,[]);
});

test('natural old-stop L2 seeds19/26 now pay Healing Word for 1-HP KO and really return the living guide',()=>{
  for(const seed of [19,26]){
    const t=openAmbush({level:2,seed}),actors=t.party.actors.map(m=>m.actor),io=t.party.actors.map(m=>m.io),g=guarded(t);
    const r=playAmbush(g.c);assert.equal(g.reports(),1);assert.equal(r.guide.at,'village');assert.equal(r.guide.dead,false);
    assert.deepEqual(r.carts.map(c=>c.state),['arrived','arrived']);assert.equal(r.score.value,1);
    const heal=A(t).find(e=>e.detail?.action==='Healing Word'&&e.detail.before.hp===1&&e.detail.target!=='guide');assert(heal);
    const step=A(t).find(e=>e.id===heal.nativeStep);assert(step.payments.some(p=>p.kind==='Actor.pay'&&p.spell==='Healing Word'));
    assert.ok(A(t).some(e=>e.detail?.action==='knockout-ended'&&e.detail.id===heal.detail.target&&e.detail.reason==='regained-hit-points'));
    assert.ok(A(t).some(e=>e.type==='completion'&&e.effects?.some(x=>x.kind==='transfer'&&x.ids.includes('guide')&&x.to==='village')));
    t.party.actors.forEach((m,i)=>{assert.equal(m.actor,actors[i]);assert.equal(m.io,io[i]);});
    assert.deepEqual(r.coverage.executionFaults,[]);
  }
});

test('ending real KO cannot erase independent incapacity or let a body self-travel',()=>{
  const t=openAmbush({level:1,seed:12});road(t);
  // Authority-side independent-condition fixture on a naturally knocked-out
  // source Actor. No HP, item, payment or recovery method is replaced.
  t.day.party[3].special.incapacitated=true;
  const r=playAmbush(guarded(t).c,{finish:false});
  assert.equal(t.referee.registry.knockout('rogue'),false);assert(state(t,'rogue').incapacitated);
  assert(t.referee.registry.prone.has('rogue'));assert.equal(t.session.position('Rapier').holder,null);
  assert.equal(t.session.position('rogue').at,'junction');assert.equal(r.controller.stopped,'unbound-non-KO-incapacitation');
  assert.ok(r.coverage.material.some(g=>g.reason.includes('Non-KO incapacitated PC')));
  assert.ok(!done(t,'travel-party').some(e=>e.declaration.to==='threshold'));assert.deepEqual(r.coverage.executionFaults,[]);
});

test('a paid but interrupted remedy reports its actual outcome; first aid still needs a real later action',()=>{
  const t=openAmbush({level:1,seed:7});
  for(const id of t.player.ids)assert.equal(t.player.lastAction(id),null,'no receipt before an owned action');
  road(t);const p=t.player,slots=state(t,'cleric').slots[0];
  const d=p.view('cleric').attempts.find(d=>d.adapterId==='heal'&&d.target==='warlock');assert(d);
  const duration=p.start('cleric',d);assert.equal(state(t,'cleric').slots[0],slots-1);
  assert(t.session.interrupt('cleric','authority-side interruption probe','test:1A-remedy-interrupted'));
  p.wait(p.now()+duration);assert.equal(p.lastAction('cleric').status,'interruption');
  assert.deepEqual(Object.keys(p.lastAction('cleric')).sort(),['actionId','actorId','adapterId','at','modelError','reason','status']);
  assert.throws(()=>p.lastAction('guide'),/party action receipts only/);
  assert.equal(state(t,'warlock').hp,1);assert(state(t,'warlock').incapacitated);assert.equal(state(t,'cleric').slots[0],slots-1);
  const choice=chooseRecovery(views(t));assert.equal(choice.declaration.adapterId,'first-aid');
  const r=playAmbush(guarded(t).c,{finish:false});
  assert.ok(done(t,'first-aid').some(e=>e.declaration.target==='warlock'&&e.information[0].passed));
  assert.deepEqual(r.coverage.executionFaults,[]);
});

import assert from 'node:assert/strict';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {test} from 'node:test';
const {openAmbush,playAmbush,times}=await import(pathToFileURL(join(process.argv[2],'adventure/ambush.mjs')));
const audit=t=>t.session.audit(), at=(t,id)=>t.session.position(id).at;
const done=(t,id)=>audit(t).filter(e=>e.type==='completion'&&e.adapterId===id);
const returns=t=>done(t,'travel-party').filter(e=>e.effects.some(x=>x.ids?.includes('guide')));
const failure=t=>audit(t).find(e=>e.type==='failure'&&e.adapterId==='load-litter');
const option=(t,id,name,match=()=>true)=>t.player.view(id).attempts.find(d=>d.adapterId===name&&match(d));
const clean=r=>{assert.deepEqual(r.coverage.executionFaults,[]);assert.deepEqual(r.coverage.material,[]);};
const finish=t=>{t.player.wait(times.horizon);return t.result();};
function act(t,id,name,match){
  const d=option(t,id,name,match);assert(d,`${id}: ${name}`);
  const n=t.player.start(id,d);t.player.wait(t.player.now()+n);return t.player.lastAction(id);
}
const go=(t,to)=>act(t,'rogue','travel-party',d=>d.to===to);
function guarded(t){
  const c={player:t.player,result:t.result};
  for(const k of ['session','party','day','referee'])Object.defineProperty(c,k,{get(){throw Error('private authority: '+k);}});
  return c;
}

for(const bearers of [false,'injured'])test(`source L2 party pays for treatment and escorts Sildar all the way with bearers=${bearers}`,()=>{
  const t=openAmbush({level:2,seed:13,bearers,returnMode:'adaptive'});
  const actors=[...t.day.party],io=t.party.actors.map(m=>m.io);
  const r=playAmbush(guarded(t));clean(r);
  assert.equal(r.score.value,1);assert.equal(r.coverage.rankEligible,false);assert.equal(r.controller.stopped,null);
  assert.equal(r.guide.dead,false);assert.equal(r.guide.transport,'escort');assert.equal(at(t,'guide'),'village');
  assert.deepEqual(r.carts.map(c=>c.state),['arrived','arrived']);
  t.party.actors.forEach((m,i)=>{assert.equal(m.actor,actors[i]);assert.equal(m.io,io[i]);assert.equal(at(t,m.id),'village');});
  assert(Math.abs(t.day.hours*3600-t.player.now())<1e-6);

  const heal=audit(t).find(e=>e.detail?.action==='Healing Word'&&e.detail.target==='guide');assert(heal);
  assert.equal(heal.detail.before.hp,0);assert(heal.detail.after.hp>0);
  const payment=audit(t).find(e=>e.id===heal.nativeStep);
  assert(payment.payments.some(p=>p.kind==='Actor.pay'&&p.spell==='Healing Word'));
  assert.equal(payment.after.cleric.state.slots[0],payment.before.cleric.state.slots[0]-1);
  const refuse=failure(t);assert(refuse&&!refuse.modelError);
  assert.match(refuse.reason,bearers===false?/No actual bearer/:/incapacitated/);
  assert.equal(done(t,'load-litter').length,0);
  const [escort]=done(t,'escort-guide');assert(escort);assert(heal.at<escort.startedAt&&refuse.at<=escort.startedAt);
  assert.equal(escort.before.guide.state.zone,'h6');assert(escort.before.guide.state.prone);
  assert.equal(escort.information[0].standFeet,15);assert.equal(escort.at-escort.startedAt,9);
  assert.equal(escort.after.guide.state.prone,false);assert.equal(escort.effects.length,0);

  const legs=returns(t);
  assert.deepEqual(legs.map(e=>[e.information[0].from,e.information[0].to,e.information[0].feet,e.at-e.startedAt]),[
    ['h6','threshold',70,14],['threshold','junction',26400,6000],['junction','village',63360,14400],
  ]);
  assert(escort.at<=legs[0].startedAt);
  for(const e of legs){
    const leg=e.information[0],move=e.effects.find(x=>x.kind==='transfer');
    assert.equal(move.mode,'movement');assert.deepEqual(leg.walking,['guide']);assert.deepEqual(leg.carried,[]);
    assert.equal(leg.loadLb,0);assert.deepEqual(move.loads.find(l=>l.id==='guide'),{id:'guide',units:0});
    assert.equal(e.before.guide.state.zone,leg.from);assert.equal(e.after.guide.state.zone,leg.to);
  }
  if(bearers===false){
    assert.equal(r.loans.hirelingsCp,40);assert.equal(r.loans.litterCp,0);
    assert(!('bearer1' in legs.at(-1).after));assert(!('bearer2' in legs.at(-1).after));
  }else{
    assert.equal(r.loans.hirelingsCp,80);assert.equal(r.loans.litterCp,100);
    assert.deepEqual(legs.map(e=>e.after.bearer1.state.zone),['threshold','junction','village']);
    const hurt=legs.at(-1).after.bearer2.state;
    assert.equal(hurt.zone,'junction');assert.equal(hurt.hp,1);assert(hurt.incapacitated);
    assert.equal(t.session.position('litter').holder,'bearer1');assert.equal(at(t,'litter'),'village');
    assert.deepEqual(legs.at(-1).effects[0].loads.find(l=>l.id==='litter'),{id:'litter',units:15});
  }
});

test('without a slot, stabilization costs a real kit use and the stable guide waits for actual recovery',()=>{
  const t=openAmbush({level:2,seed:7,bearers:false,returnMode:'adaptive'}),r=playAmbush(guarded(t));clean(r);
  assert.equal(r.score.parts[1].value,true);
  const kit=audit(t).find(e=>e.detail?.action==="Healer's Kit"&&e.detail.target==='guide');assert(kit);
  const step=audit(t).find(e=>e.id===kit.nativeStep);
  assert.equal(step.after.rogue.state.inventory.kitUses,step.before.rogue.state.inventory.kitUses-1);
  assert.equal(step.after.cleric.state.slots[0],0);
  const recovery=audit(t).find(e=>e.adapterId==='life'&&e.before?.guide.state.hp===0&&e.after?.guide.state.hp===1);assert(recovery);
  assert(recovery.at-kit.at>=3600&&recovery.at-kit.at<=4*3600);
  const [escort]=done(t,'escort-guide');assert(escort.startedAt>=recovery.at);assert.equal(escort.before.guide.state.hp,1);
  assert(returns(t)[0].startedAt>=escort.at);
});

test('litter capacity boundary is physical; a wounded but able porter still carries',()=>{
  for(const guideWeight of [275,276]){
    const t=openAmbush({level:2,seed:13,returnMode:'adaptive',guideWeight});
    // A preexisting wound, without the independent mobility limitation.
    t.referee.registry.support.find(a=>a.id==='bearer2').hp=1;
    const r=playAmbush(t);clean(r);assert.equal(r.score.parts[1].value,true);
    const [out]=returns(t),leg=out.information[0];
    if(guideWeight===275){
      assert.equal(failure(t),undefined);assert.equal(leg.mode,'litter');assert.equal(leg.loadLb,290);assert.equal(leg.capacityLb,290);
      assert(leg.bearerLoads.every(l=>l.lb===150&&l.capacity===150));
      const porter=out.after.bearer2.state;
      assert.equal(porter.hp,1);assert(!porter.incapacitated);assert.equal(porter.zone,'threshold');
    }else{
      assert.match(failure(t).reason,/capacity/);assert.equal(failure(t).modelError,false);
      assert.equal(leg.mode,'escort');assert.equal(leg.loadLb,0);
    }
  }
});

function atJunction(){
  const t=openAmbush({level:2,seed:13,bearers:false,returnMode:'adaptive'});
  playAmbush(t,{returnGuide:false,finish:false});
  const id=t.player.ids.find(id=>option(t,id,'escort-guide'));assert(id);
  assert.equal(act(t,id,'escort-guide').status,'completion');
  assert.equal(go(t,'threshold').status,'completion');assert.equal(go(t,'junction').status,'completion');
  return t;
}

test('a living guide at the junction has not yet been delivered',()=>{
  const t=atJunction(),p=t.player;
  const n=p.start('rogue',option(t,'rogue','travel-party',d=>d.to==='village')),arrival=p.now()+n;
  assert.equal(n,14400);p.wait(arrival-1);assert.equal(at(t,'guide'),'junction');assert.equal(returns(t).length,2);
  p.wait(arrival);assert.equal(at(t,'guide'),'village');assert.equal(returns(t).length,3);
  assert.equal(finish(t).score.parts[1].value,true);
});

test('actual death on the last leg defeats delivery; unbound replacement is not scored as failure',()=>{
  const dead=atJunction(),p=dead.player;
  const n=p.start('rogue',option(dead,'rogue','travel-party',d=>d.to==='village'));
  p.wait(p.now()+n-1);
  // Authority-side lethal incident on an otherwise protected road. This is a
  // delivery revalidation test, not a new source encounter or attack action.
  Object.assign(dead.referee.registry.guide,{hp:0,dead:true});
  const loss=finish(dead);clean(loss);
  assert(loss.guide.dead);assert.equal(returns(dead).length,2);assert.equal(p.lastAction('rogue').status,'failure');
  assert.equal(loss.score.parts[1].value,false);assert.equal(loss.score.value,.75);
  const t=openAmbush({level:2,seed:13,bearers:'injured'}),r=playAmbush(t);
  assert(!r.guide.dead);assert.equal(r.guide.at,'h6');assert.equal(r.guide.transport,null);
  assert.equal(r.score.parts[1].value,null);assert(r.coverage.material.some(g=>/bearer/.test(g.reason)));
  assert.deepEqual(r.coverage.executionFaults,[]);
});

test('a porter disabled after departure prevents arrival without guessing where the stretcher stopped',()=>{
  const t=openAmbush({level:2,seed:13,returnMode:'adaptive'}),p=t.player;
  playAmbush(t,{returnGuide:false,finish:false});
  assert.equal(act(t,'rogue','load-litter').status,'completion');
  const n=p.start('rogue',option(t,'rogue','travel-party',d=>d.to==='threshold'));
  p.wait(p.now()+1);
  // Controlled interruption of mobility, not a claimed rule for causes of injury.
  t.referee.registry.support.find(a=>a.id==='bearer2').incapacitated=true;
  p.wait(p.now()+n-1);
  const r=finish(t);assert(!r.guide.dead);assert.equal(returns(t).length,0);
  assert.equal(p.lastAction('rogue').status,'failure');assert.equal(p.lastAction('rogue').modelError,false);
  assert.equal(r.score.parts[1].value,null);assert(r.coverage.material.some(g=>/intermediate position/.test(g.reason)));
  assert.deepEqual(r.coverage.executionFaults,[]);
});

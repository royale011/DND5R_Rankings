import assert from 'node:assert/strict';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {test} from 'node:test';
const url=n=>pathToFileURL(join(process.argv[2],'adventure',n));
const {openFungi,playFungi}=await import(url('fungi.mjs'));
const {chooseCommand,commandWords,boundCommands}=await import(url('command_effects.mjs'));
const events=(t,name)=>t.session.audit().filter(e=>e.detail?.action===name);
const run=(level,seed,command)=>{const t=openFungi({level,seed,command});playFungi(t,{camp:false,attend:false});
  assert.deepEqual(t.result().coverage.executionFaults,[]);assert.equal(t.result().coverage.rankEligible,false);return t;};
const targetId=e=>e.detail.targets[0].id;
function verifyCast(t){
  const casts=events(t,'Command');assert(casts.length);
  for(const e of casts){
    assert.equal(e.actorId,'cleric');assert.equal(e.detail.rank,1);
    assert.equal(e.before.cleric.state.slots[0]-e.after.cleric.state.slots[0],1);
    // Event.before precedes the actual Actor.round reset and can still carry
    // the prior turn's slotTurn flag. Check distinct actual owner turns and
    // the current payment/after state rather than treating it as a cast quote.
    assert.equal(e.after.cleric.state.slotTurn,true);
    assert.equal(e.before.cleric.state.con,e.after.cleric.state.con);
    assert.equal(e.payment.cost.main,1);assert.equal(e.payment.timing,'native-own-turn');
    const own=t.session.audit().filter(x=>x.type==='completion'&&x.nativeStep===e.nativeStep);
    assert.equal(own.length,1,'no ordinary attack after paid Command main');
    assert.equal(events(t,'Healing Word').filter(x=>x.nativeStep===e.nativeStep).length,0,'no second slot spell on that turn');
    assert.equal(t.party.actors[1].actor,t.day.party[1]);
  }
  const turns=casts.map(e=>t.session.audit().find(x=>x.id===e.nativeStep).boundary.round);
  assert.equal(new Set(turns).size,casts.length,'at most one slot-spending Command per actual own turn');
  return casts[0];
}
function verifyNextTurn(t,e){
  const [effect,...rest]=events(t,'Command turn').filter(x=>x.detail.targetId===targetId(e)&&x.detail.castAt===e.at);assert(effect);assert.equal(rest.length,0);
  const audit=t.session.audit(),castStep=audit.find(x=>x.id===e.nativeStep),actual=audit.find(x=>x.id===effect.nativeStep);
  const earlier=audit.filter(x=>x.type==='native-step'&&x.boundary.kind==='turn'&&x.boundary.index===actual.boundary.index&&
    audit.indexOf(x)>audit.indexOf(castStep)&&audit.indexOf(x)<audit.indexOf(actual));
  assert.equal(earlier.length,0,'effect must use next actual target turn, not next round as a whole');
  assert.equal(effect.detail.castAt,e.at);assert.equal(effect.detail.incapacitated,false);
  assert.equal(effect.detail.passivesSuppressed,false);assert.equal(effect.detail.reactionsSuppressed,false);
  assert.equal(audit.filter(x=>x.type==='completion'&&x.nativeStep===actual.id&&x.actorId===targetId(e)).length,0);
  assert.equal(events(t,'movement').filter(x=>x.nativeStep===actual.id&&x.detail.actorId===targetId(e)).length,0);
  return {effect,actual,castStep};
}

test('same-round and already-acted targets obey exactly their next real turn; save/slot/main are actual',()=>{
  const early=run(1,2,'Halt'),late=run(1,4,'Halt');
  const a=verifyNextTurn(early,verifyCast(early)),b=verifyNextTurn(late,verifyCast(late));
  assert.equal(a.actual.boundary.round,a.castStep.boundary.round);
  assert.equal(b.actual.boundary.round,b.castStep.boundary.round+1);
  for(const t of [early,late]){
    const c=events(t,'Command')[0],fx=events(t,'Command turn')[0];
    assert(events(t,'Death Burst').some(x=>x.detail.actorId===targetId(c)),'Command did not erase passive death explosion');
    assert(t.session.audit().some(x=>x.type==='completion'&&x.actorId===targetId(c)&&x.at>fx.at),'later target turns resume');
  }
});

test('recharge still occurs on the affected next turn; Halt preserves the actual charged resource',()=>{
  const t=run(2,1,'Halt'),e=verifyCast(t),{effect}=verifyNextTurn(t,e);
  const recharge=events(t,'Recharge').find(x=>x.nativeStep===effect.nativeStep&&x.detail.actorId===targetId(e));
  assert(recharge);assert.equal(recharge.detail.face,6);assert.equal(recharge.detail.charged,true);
  assert(t.session.audit().indexOf(recharge)<t.session.audit().indexOf(effect));
  assert.equal(effect.after[targetId(e)].state.breathReady,true,'Halt does not spend the recharged breath');
});

test('Drop ends the empty-handed monster turn and does not require shared language',()=>{
  const t=run(1,4,'Drop'),e=verifyCast(t),{effect}=verifyNextTurn(t,e);
  assert.equal(e.detail.word,'Drop');assert.equal(effect.detail.endTurn,true);assert.equal(effect.detail.dropHeld,true);
  assert.deepEqual(effect.detail.dropped,[]);
  // Printed Fume Drakes have Draconic/Ignan; XPHB Command has no language/type veto.
  assert.equal(e.detail.targets[0].affected,true);
});

test('a successful save still pays the real spell and leaves no lost-turn record',()=>{
  const t=run(1,1,'Halt'),e=verifyCast(t);
  assert.equal(e.detail.targets[0].save.passed,true);assert.equal(events(t,'Command turn').filter(x=>x.detail.castAt===e.at).length,0);
});

test('real long-rest preparation can remove Command; class-list membership does not keep it usable',()=>{
  const t=openFungi({level:1,seed:2,command:'Halt'}),p=t.player,m=t.party.actors[1];
  p.restStart('cleric','long');p.wait(p.now()+8*3600);const r=p.restFinish('cleric');assert.equal(r.status,'applied');
  m.prepare(r.event,['Bless','Cure Wounds','Healing Word','Detect Magic']);
  assert(!m.actor.prepared.has('Command'));assert(m.access().grants.some(g=>g.resource==='Command'));
  const durations=p.ids.map(id=>p.start(id,p.view(id).attempts.find(a=>a.adapterId==='walk'&&a.to==='b6')));
  p.wait(p.now()+Math.max(...durations));p.enterB6();while(t.session.nativeActive)p.wait(p.now()+1);
  assert.equal(events(t,'Command').length,0);assert.deepEqual(t.result().coverage.executionFaults,[]);
});

test('resource/positive-HP incapacitation boundary uses the same Actor; no payment or effect is invented',()=>{
  // State-boundary probes, not claimed natural histories or scored day runs.
  for(const condition of ['no-slot','incapacitated']){
    const t=openFungi({level:1,seed:2,command:'Halt'}),a=t.day.party[1];
    if(condition==='no-slot')a.slots.fill(0);else a.incapacitated=true;
    playFungi(t,{camp:false,attend:false});
    assert.equal(events(t,'Command').length,0);assert.deepEqual(t.result().coverage.executionFaults,[]);
  }
});

test('policy uses only declared visibility/distance and current own permission; unbound words stay explicit',()=>{
  const targets=[{id:'b',visible:true,creature:true,distance:20},{id:'a',visible:true,creature:true,distance:10}];
  const input={word:'Halt',available:true,targets};
  assert.deepEqual(chooseCommand(input),{word:'Halt',targetIds:['a'],rank:1});
  assert.deepEqual(chooseCommand({...input,targets:targets.map(t=>({...t,privateHP:1,privateWisdom:20}))}),chooseCommand(input));
  assert.equal(chooseCommand({...input,available:false}),null);assert.deepEqual(chooseCommand(input),chooseCommand(input),'no hidden one-use policy cap');
  assert.equal(chooseCommand({...input,targets:[{...targets[0],distance:61}]}),null);
  assert.equal(chooseCommand({...input,targets:[{...targets[0],visible:false}]}),null);
  assert.deepEqual(commandWords,['Approach','Drop','Flee','Grovel','Halt']);assert.deepEqual(boundCommands,['Drop','Halt']);
  assert.throws(()=>openFungi({command:'Smash'}),/unbound/);
});

test('actual shield plus handed-over crowbar fills both hands but does not block a Verbal-only Command',()=>{
  const t=openFungi({level:1,seed:2,command:'Halt'}),p=t.player,m=t.party.actors[1];
  const handle=(kind,item,to)=>{const d=p.view('rogue').attempts.find(a=>a.adapterId==='handle-item'&&a.kind===kind&&a.item===item&&a.channel==='main'&&(!to||a.to===to));
    assert(d);p.wait(p.now()+p.start('rogue',d));};
  handle('draw','crowbar');handle('give','crowbar','cleric');
  const inv=m.io.snapshot().state.inventory;assert.equal(inv.freeHands,0);assert.equal(inv.usingShield,true);assert(inv.held.includes('crowbar'));
  const g=m.sourceInventory.find(g=>g.resource==='Sacred Flame'&&g.families.includes('cantrip'));
  const snap=m.io.snapshot();assert.equal(m.io.enumerate({actorId:m.id,claim:{spell:'Sacred Flame',route:'cantrip',grantId:g.grantId}},snap).length,0);
  assert.equal(m.io.snapshot().version,snap.version,'a refused component quote does not consume resources');
  playFungi(t,{camp:false,attend:false});const e=verifyCast(t);assert.equal(e.before.cleric.state.inventory.freeHands,0);
  assert.deepEqual(t.result().coverage.executionFaults,[]);
});


test('later legal own turns can use every remaining slot; no one-use strategy ceiling',()=>{
  for(const [level,seed,count] of [[1,2,2],[2,1,3]]){
    const t=run(level,seed,'Halt');verifyCast(t);const casts=events(t,'Command');
    assert.equal(casts.length,count);
    assert.deepEqual(casts.map(e=>e.before.cleric.state.slots[0]),Array.from({length:count},(_,i)=>count-i));
    assert.deepEqual(casts.map(e=>e.after.cleric.state.slots[0]),Array.from({length:count},(_,i)=>count-i-1));
    assert.equal(t.day.party[1].slots[0],0);
  }
});

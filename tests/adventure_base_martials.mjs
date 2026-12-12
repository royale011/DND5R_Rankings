import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';

const [dir,picks,paidDir,paidPick]=JSON.parse(readFileSync(process.argv[2],'utf8'));
const load=(name,at=dir)=>import(pathToFileURL(`${at}/adventure/${name}.mjs`));
const {openParty}=await load('party_source');
const {Actor,Dice}=await load('native');
const {RestAuthority}=await load('rest');
const {createInformationState,createInformationResolver}=await load('information');
const packet=JSON.parse(readFileSync(`${dir}/packet.json`));
const inventory={read:()=>({revision:0}),allows:()=>false};
const seed=34123;

function harness(selections){
  let now=0,active=null;
  const dice=new Dice(seed),expectedDice=new Dice(seed);
  const members=selections.map(pick=>({pick,id:pick.split(':')[0],inventory,lastLongRestFinished:0}));
  const cfg={members,clock:()=>now,dice,createInformationState,bindInformation:state=>createInformationResolver({state,adapters:{now:()=>now}}),
    currentTurn:actor=>active?.owner===actor?active:null};
  const party=openParty(cfg),{rests}=party;
  assert.ok(rests instanceof RestAuthority);
  function elapse(seconds){assert.equal(active,null);now+=seconds;}
  // Minimal test scheduler: explicitly opens one native actor turn, with the
  // actual native bonus/reaction refresh, then closes it and advances the clock.
  function onTurn(member,op){
    assert.equal(active,null);assert.equal(rests.state(member.id).active,null);
    member.actor.round();active=Object.freeze({owner:member.actor});
    try{return op();}finally{active=null;elapse(6);}
  }
  return {party,cfg,rests,dice,expectedDice,onTurn,elapse};
}

for(const [i,level] of [1,5,11,20].entries()){
  const selections=picks.filter(x=>+x.split(':')[1]===level);
  const h=harness(selections),{party,rests,dice,expectedDice,onTurn,elapse}=h;
  const [f,b,m,rogue]=party.actors;
  assert.equal(rogue.identity,'Rogue');assert.equal(rogue.martial,undefined);
  assert.equal(party.attestSources().complete,false);assert.equal(party.attestSources().rankEligible,false);
  for(const [i,a] of party.actors.entries()){
    const sel=packet.selections[selections[i]],p=a.actor.p;
    assert.ok(a.actor instanceof Actor);assert.equal(a.actor.w,f.actor.w);
    assert.deepEqual(p.stat,sel.profile.stat);assert.deepEqual([...p.gear],sel.profile.gear);
    assert.equal(a.selection,sel.sourceId);assert.equal(a.actor.hp,p.hp);assert.equal(a.actor.rageOn,false);
    assert.deepEqual(a.access().grants,[]);assert.deepEqual(a.access().prepared,[]);
    assert.deepEqual(a.actor.slots,[]);assert.equal(a.actor.prepared.size,0);
    assert.equal(a.sourceInventory[0].sourceRef.sourceId,sel.access.classRef.sourceId);
    if(a.martial){
      assert.equal(a.familyWeight,sel.familyWeight);
      assert.deepEqual(a.io.enumerate({claim:{spell:'Second Wind'}},a.io.snapshot()),[]);
      assert.deepEqual(a.martial.enumerate(),[]); // native initial bonus alone does not authorize a turn
      for(const gear of sel.profile.gear)assert.ok(a.sourceInventory.some(x=>x.resource===gear && x.profileField==='gear' && x.handler===null));
    }
  }
  const resource=(a,n)=>a.martial.resources().find(x=>x.resource===n);
  const wind=resource(f,'Second Wind'),rage=resource(b,'Rage'),focus=resource(m,"Monk's Focus"),surge=resource(f,'Action Surge');
  assert.equal(wind.current,[2,3,4,4][i]);assert.equal(wind.maximum,f.actor.wind);
  assert.equal(wind.acquiredAt,1);assert.equal(wind.actionRef.name,'Bonus Action');
  assert.deepEqual(wind.use,{kind:'self-heal',channel:'bonus',dice:[1,10],add:'class-level'});
  assert.deepEqual(wind.recovery,{short:1,long:'all'});assert.equal(wind.status,'bound');
  assert.equal(rage.current,[2,3,4,6][i]);assert.equal(rage.current,b.actor.rages);
  assert.equal(rage.status,'unresolved-effect-or-timing');assert.equal(rage.recovery.short,1);
  if(level===1){assert.equal(focus,undefined);assert.equal(surge,undefined);assert.equal(m.actor.focus,0);}
  else{
    assert.equal(focus.current,level);assert.equal(focus.current,m.actor.focus);assert.equal(focus.recovery.short,'all');
    assert.equal(focus.status,'unresolved-effect-or-timing');assert.equal(surge.current,level===20?2:1);
    assert.equal(surge.status,'unresolved-effect-or-timing');
    for(const n of ['Flurry of Blows','Patient Defense','Step of the Wind']){
      const x=m.sourceInventory.find(x=>x.resource===n);
      assert.equal(x.acquisition.parentRef.name,"Monk's Focus");assert.equal(x.acquisition.level,2);assert.equal(x.handler,null);
    }
  }
  const gaps=[...party.gaps].map(JSON.parse);
  assert.ok(gaps.some(x=>x.resource==='Rage' && x.reason==='unresolved martial effect or timing'));
  if(level>=5)assert.ok(gaps.some(x=>x.resource==='Tactical Shift' && x.reason==='no complete task feature handler'));
  onTurn(b,()=>{assert.deepEqual(f.martial.enumerate(),[]);assert.deepEqual(b.martial.enumerate(),[]);});
  onTurn(m,()=>assert.deepEqual(m.martial.enumerate(),[]));
  if(level!==11)continue;

  const actor=f.actor,profile=actor.p,ref=f.sourceInventory.find(x=>x.resource==='Second Wind').sourceRef;
  // Native conditions impose actual unavailability even on one's own turn.
  onTurn(f,()=>{
    actor.incapacitated=true;assert.deepEqual(f.martial.enumerate(),[]);delete actor.incapacitated;
    assert.throws(()=>rests.begin(f.id,'short'),/active martial turn/);
  });
  actor.hit(1,dice); // Test the printed cap and no legacy below-half-HP threshold.
  const old=onTurn(f,()=>f.martial.enumerate()[0]);
  assert.equal(f.martial.commit(old),false);
  function heal(){
    onTurn(f,()=>{
      const before=f.io.snapshot(),[q,...other]=f.martial.enumerate();
      assert.equal(other.length,0);assert.ok(q);assert.deepEqual(q.sourceRef,ref);
      assert.deepEqual(before,f.io.snapshot());
      assert.equal(f.martial.commit(old),false);
      assert.equal(b.martial.commit(q),false); // issued for the Fighter, never loaned to a Barbarian
      assert.equal(f.martial.commit({...q,sourceRef:rage.featureRef}),false);
      const roll=expectedDice.die(10),hp=actor.hp,count=actor.wind;
      const paid=f.martial.commit(q);
      assert.equal(paid.roll,roll);assert.equal(paid.healed,Math.min(profile.hp-hp,level+roll));
      assert.equal(paid.hpAfter,hp+paid.healed);assert.equal(actor.hp,paid.hpAfter);
      assert.equal(paid.channel,'bonus');assert.equal(paid.spent,1);assert.equal(paid.remaining,count-1);
      assert.equal(actor.wind,count-1);assert.equal(actor.bonus,false);
      assert.equal(actor.react,before.state.reaction);assert.equal(actor.surge,before.state.resources.surge);
      assert.equal(actor.spent,before.state.spent);assert.equal(actor.hd,before.state.hd);
      assert.deepEqual(f.martial.enumerate(),[]);assert.equal(f.martial.commit(q),false);
    });
  }
  heal();assert.equal(actor.hp,profile.hp);
  for(let j=1;j<wind.maximum;j++){actor.hit(24,dice);heal();}
  assert.equal(actor.wind,0);
  onTurn(f,()=>{assert.equal(actor.bonus,true);assert.deepEqual(f.martial.enumerate(),[]);});
  assert.throws(()=>rests.apply({}),/foreign/);
  assert.throws(()=>rests.begin(f.id,'long'),/16 hours/);
  rests.begin(f.id,'short');elapse(3599);
  assert.deepEqual(rests.finish(f.id),{status:'unfinished',recovery:null});
  actor.hit(1,dice);
  assert.equal(rests.interrupt(f.id,{kind:'damage',damage:1,sourceRef:'fixture-damage'}),null);
  assert.equal(actor.wind,0);assert.throws(()=>rests.finish(f.id),/not resting/);

  rests.begin(f.id,'short');elapse(3600);
  const stale=rests.finish(f.id).recovery;actor.hit(1,dice);
  assert.throws(()=>rests.apply(stale),/stale/);assert.equal(actor.wind,0);
  rests.begin(f.id,'short');elapse(3599);assert.equal(rests.finish(f.id).status,'unfinished');elapse(1);
  const hitDice=actor.hd,hurt=actor.hp,short=rests.finish(f.id).recovery;
  assert.equal(actor.wind,0);
  const recovered=rests.apply(short);
  assert.equal(recovered.status,'applied');assert.equal(recovered.event.kind,'short-rest');
  assert.equal(recovered.event.recoveryEvidence.resources.find(x=>x.resource==='Second Wind').after,1);
  assert.equal(actor.wind,1);assert.equal(actor.hd,hitDice);assert.equal(actor.hp,hurt);
  assert.throws(()=>rests.apply(short),/foreign or already attempted/);
  heal();assert.equal(actor.wind,0);

  // Stand in for preexisting resource expenditure: these unresolved actions
  // never report successful uses here. Recovery sees the actual native fields.
  b.actor.rages=0;m.actor.focus=0;actor.surge=0;actor.hd--;actor.exhaust=1;
  elapse(16*3600);
  rests.begin(f.id,'long');elapse(3600);
  const interrupted=rests.interrupt(f.id,{kind:'initiative',sourceRef:'fixture-initiative'});
  assert.equal(actor.wind,0);const partial=rests.apply(interrupted);
  assert.equal(partial.event.origin,'interrupted-long-rest');assert.equal(actor.wind,1);assert.equal(actor.surge,surge.maximum);
  rests.resume(f.id);for(const a of [b,m,rogue])rests.begin(a.id,'long');
  const identities=party.actors.map(a=>a.actor);elapse(8*3600);
  for(const a of party.actors){
    const {event}=rests.apply(rests.finish(a.id).recovery);
    assert.equal(event.kind,'long-rest');assert.equal(event.actorId,a.id);
    assert.equal(a.actor.hp,a.actor.p.hp);assert.equal(a.actor.prepared.size,0);
    assert.throws(()=>a.prepare(event,[]),a.martial?/no spell preparation/:/no reviewed preparation window/);
    assert.throws(()=>a.replaceCantrip(event,'',''),/not at this actor/);
  }
  assert.deepEqual(party.actors.map(a=>a.actor),identities);
  assert.ok(party.actors.every((a,i)=>a.actor===identities[i]));
  assert.equal(f.actor.p,profile);assert.equal(actor.wind,wind.maximum);assert.equal(actor.hd,hitDice);assert.equal(actor.exhaust,0);
  assert.equal(b.actor.rages,rage.maximum);assert.equal(m.actor.focus,focus.maximum);
  assert.throws(()=>rests.begin(f.id,'long'),/16 hours/);
  assert.throws(()=>openParty({...h.cfg,members:[{...h.cfg.members[0],grants:[{sourceRef:ref}]}]}),/foreign grant/);
}

// Paid choice is a real alternate input, with no invented prep or turn when
// the host omits currentTurn. Use the bundled information factory of this edition.
const paid=await load('party_source',paidDir),info=await load('information',paidDir);
const {Dice:PaidDice}=await load('native',paidDir);
const paidParty=paid.openParty({members:[{pick:paidPick,id:'paid',inventory,lastLongRestFinished:null}],clock:()=>0,
  dice:new PaidDice(seed),createInformationState:info.createInformationState,
  bindInformation:state=>info.createInformationResolver({state,adapters:{now:()=>0}})});
const [paidMember]=paidParty.actors;
const paidProfile=JSON.parse(readFileSync(`${paidDir}/packet.json`)).selections[paidPick].profile;
assert.equal(paidMember.actor.p.paidFeat,paidProfile.paidFeat);
assert.deepEqual(paidMember.actor.p.stat,paidProfile.stat);
assert.deepEqual(paidMember.martial.enumerate(),[]);
assert.equal(paidMember.martial.resources().find(x=>x.counter==='wind').status,'unresolved-turn-authority');
assert.ok([...paidParty.gaps].map(JSON.parse).some(x=>x.resource==='Second Wind' && x.reason==='missing martial own-turn authority'));

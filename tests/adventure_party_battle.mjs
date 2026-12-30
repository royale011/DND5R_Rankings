// Fresh source bundle only. No fixture actors, synthetic slot arrays, mock RNG
// or expected encounter outcome. The scene is a bounded regression, not a card.
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const [dir,...picks]=process.argv.slice(2),load=n=>import(pathToFileURL(`${dir}/adventure/${n}.mjs`));
const {openPartyBattle}=await load('party_battle'),{Actor,Day,Dice,observeDuring}=await load('native-battle');
const {armorRule,baseACRule}=await load('operation_rules');
const {nativeDayClock}=await load('battle_clock'),{AdventureSession}=await load('session');
const arena={sourceRef:'test:open-level-floor',testRefs:['tests/adventure_party_battle.mjs'],
  certify:({options,positions})=>options.reach===15 && positions.every(p=>p.at==='hall'),turnOffset:e=>e.ordinal===0?1:4};
function custody(history=true){
  let revision=0,pouch=true;
  const worn=new Set(),dons=new Map();
  const members=picks.map(pick=>{
    const id=pick.split(':')[0];
    return {id,pick,zone:'hall',lastLongRestFinished:null,inventory:{
      read:()=>({revision,canSpeak:true,freeHand:true,wearingArmor:worn.has(id),usingShield:false,held:pouch?'component pouch':null}),
      ...(history && {armorHistory:actorId=>({actorId,donCount:dons.get(actorId)??0})}),readableBook:()=>true,
      allows:(_n,c)=>c.materials.every(m=>pouch&&m.focusOrPouchAllowed&&!m.consumed)}};
  });
  return {members,pouch(value){pouch=value;revision++;},don(id){assert.ok(!worn.has(id));worn.add(id);dons.set(id,(dons.get(id)??0)+1);revision++;},
    doff(id){assert.ok(worn.delete(id));revision++;}};
}
const equipment=custody(),{members}=equipment;
const bindings=[{kind:'study-ciphers',id:'script',actorId:'Rogue',zone:'hall',arena,sourceRef:'test:visible-inscription',
  testRefs:['tests/adventure_party_battle.mjs'],certify:({targetId})=>targetId==='cipher',ciphers:[{id:'cipher',dc:13}]}];
const inspect={id:'inspect',sourceRef:'test:check-own-injuries',edition:dir.split('/').at(-1),testRefs:['tests/adventure_party_battle.mjs'],
  propose:()=>[{}],precheck:()=>({channel:'main',duration:6,payment:null}),begin:()=>({ok:true}),
  resolve:ctx=>({ok:true,information:[{sourceRef:'test:check-own-injuries',hp:ctx.own.state.hp}]})};
const scene={zones:[{id:'hall',sourceRef:arena.sourceRef}],geometry:{sense:()=>[]},adapters:[inspect]};
const declaration={adapterId:'self-mage-armor'};
const defense=m=>m.io.snapshot().state.defense;
function assertAC(m,effect){
  const dex=m.actor.p.stat[1],active=effect==='active',baseAC=(active?13:10)+dex;
  assert.deepEqual(defense(m),{inputAC:13+dex,dex,baseAC,effect,rule:(active?armorRule:baseACRule).sourceId,gap:null});
  assert.equal(m.actor.p.ac,baseAC);
}
function castArmor(session,m){
  const [q]=session.quotes(m.id,declaration),slots=m.actor.slots.slice();
  session.start(q);session.advanceTo(session.now+q.duration);
  slots[q.cost.slotRank-1]--;assert.deepEqual(m.actor.slots,slots);assertAC(m,'active');
}
const {party,day,session:s,nativeClock,enrollment,coverage}=openPartyBattle({members,seed:821,operations:bindings,scene});
const [w,c,k,r]=party.actors,rest=party.rests,refs=party.actors.map(m=>m.actor);
const balances=()=>refs.map(a=>a.slots.slice()),health=()=>refs.map(a=>a.hp),prep=()=>refs.map(a=>[...a.prepared].sort());
function bound(){
  assert.equal(party.clock(),s.now);assert.equal(rest.now(),s.now);assert.ok(Math.abs(day.hours*3600-s.now)<1e-7);
  for(const [i,m] of party.actors.entries()){
    assert.equal(m.actor,refs[i]);assert.equal(day.party[i],refs[i]);assert.equal(m.actor.sccDay,day);
    assert.equal(m.actor.sccIndex,i);assert.equal(m.actor.w,day.w);assert.equal(m.actor.p.adventureActorId,m.id);
    assert.deepEqual([...m.actor.prepared].sort(),[...m.access().prepared].sort());
    const state=s.view(m.id).observation.own.state;assert.deepEqual(state.slots,m.actor.slots);assert.equal(state.hp,m.actor.hp);
    assert.deepEqual(state.prepared,[...m.actor.prepared].sort());
  }
}
const spec={zone:'hall',names:['Orog','Orog'],operationId:'script',options:{reach:15,rounds:2},arena};
const plain={...spec,operationId:undefined};
assert.ok(day instanceof Day && day.r instanceof Dice && refs.every(a=>a instanceof Actor));
assert.deepEqual(party.actors.map(m=>m.io.snapshot().version),enrollment.versions);bound();
assert.equal(party.sourceSnapshot,s.manifest().sourceSnapshot);assert.ok(party.actors.every(m=>m.selection && m.access().edition===party.edition));
const full=balances(),initialPrep=prep(),initialHp=health();assert.deepEqual(full,refs.map(a=>a.p.slots));
assert.equal(w.actor.spent,0,'no free or unconditional setup debit');assertAC(w,'not-cast');
assert.equal(coverage.rankEligible,false);assert.equal(coverage.complete,false);assert.ok(coverage.limits.some(x=>x.includes('blastOrWeapon')));
const seeds=()=>[day.r.x,...day.rd.map(d=>d.x)];const setupDice=seeds();
assert.throws(()=>new Day(day.w,refs.map(a=>a.p),5,0,'original','ordinary',821,refs),/enrollment/);
assert.throws(()=>{day.party[0]=c.actor;},TypeError);assert.throws(()=>{day.party=[...refs];},TypeError);
assert.throws(()=>{w.actor.p=c.actor.p;},TypeError);assert.throws(()=>{w.actor.w={...day.w};},TypeError);
assert.throws(()=>nativeDayClock({day,members:party.actors.map(m=>({...m,sourceRef:m.selection})),edition:party.edition,
  sourceRef:nativeClock.sourceRef,payRef:'test:double-bind'}),/already has a clock/);
assert.throws(()=>new AdventureSession({...scene,nativeClock,actors:party.actors.map(m=>({...m,zone:'hall'})),
  sourceSnapshot:party.sourceSnapshot}),/actual native roster/);
assert.throws(()=>day.tick(),/session clock/);assert.throws(()=>day.overnight(),/RestAuthority/);assert.deepEqual(seeds(),setupDice);
// Negative entry faults do not spend or roll.
{
  const bad=openPartyBattle({members,seed:821,scene});const before=bad.day.r.x;
  assert.equal(bad.session.startNative({...plain,options:{onTurn(){throw Error('unexpected callback');}}}),false);
  assert.match(bad.session.assessment().executionFaults.at(-1).reason,/unbound battle option/);
  assert.equal(bad.session.startNative({...plain,names:[{m:{},hp:1}]}),false);
  assert.match(bad.session.assessment().executionFaults.at(-1).reason,/monster names/);
  assert.equal(bad.day.r.x,before);assert.equal(bad.day.at,0);
}
// Unbuffed is a legal combat state, including when the Wizard lacks materials.
{
  const inv=custody();inv.pouch(false);
  const trial=openPartyBattle({members:inv.members,seed:821,scene}),m=trial.party.actors[0];
  const gaps=[...trial.party.gaps],snap=m.io.snapshot();assertAC(m,'not-cast');
  // The native candidate exists; only the source inventory vetoes it in dispatch.
  assert.ok(m.actor.can('Mage Armor'));
  assert.equal(observeDuring([m],[],()=>m.actor.can('Mage Armor')),null);
  assert.deepEqual([...trial.party.gaps],gaps);assert.deepEqual(m.io.snapshot(),snap);
  assert.equal(trial.session.startNative(plain),true);trial.session.advanceTo(12);
  assert.deepEqual(trial.session.assessment().executionFaults,[]);
  const steps=trial.session.audit().filter(e=>e.type==='native-step');assert.ok(steps.at(-1).result.turns>0);
  assert.deepEqual(steps[0].before[m.id].state.defense,snap.state.defense);
  assert.deepEqual(steps[0].before[m.id].state.slots,full[0]);assertAC(m,'not-cast');
}
// Same custody revisions, different evidence: a real intervening don/doff
// ends the spell, whereas an unknown history supports neither AC assertion.
for(const history of [true,false]){
  const inv=custody(history),trial=openPartyBattle({members:inv.members,seed:821,scene}),m=trial.party.actors[0];
  castArmor(trial.session,m);const slots=m.actor.slots.slice();
  if(history){
    inv.don(m.id);inv.doff(m.id);assertAC(m,'donned');assert.equal(trial.session.startNative(plain),true);
  }else{
    inv.pouch(false);const d=defense(m);assert.equal(d.effect,'unproved-armor-history');assert.equal(d.baseAC,null);
    assert.match(d.gap,/no actor-specific armor history/);assert.throws(()=>m.actor.p.ac,/armor history/);
    assert.equal(trial.session.startNative(plain),false);assert.match(trial.session.assessment().executionFaults.at(-1).reason,/armor history/);
  }
  assert.deepEqual(m.actor.slots,slots);
}
// A real pre-battle rest window replaces an ordinary prepared book spell.
rest.begin(w.id,'short');s.advanceTo(3600);const short=rest.apply(rest.finish(w.id).recovery).event;
const before=w.access().ordinaryPrepared, replacement=w.sourceInventory.find(g=>g.basis==='spellbook' &&
  w.access().shortBook.includes(g.resource)&&!w.access().prepared.includes(g.resource)).resource;
const drop=before.find(n=>n!=='Mage Armor');w.prepare(short,before.map(n=>n===drop?replacement:n));
assert.ok(w.actor.prepared.has(replacement)&&!w.actor.prepared.has(drop));assert.throws(()=>w.prepare(short,before));
const battlePrep=prep();assert.notDeepEqual(battlePrep,initialPrep);assert.deepEqual(balances(),full);
// An optional, component-checked self cast; revoking custody invalidates its ticket.
const [stale]=s.quotes(w.id,declaration);assert.equal(stale.cost.spell,'Mage Armor');
assert.ok(w.access().grants.some(g=>g.id===stale.cost.grantId));assert.ok(!k.access().grants.some(g=>g.id===stale.cost.grantId));
const claim={spell:stale.cost.spell,grantId:stale.cost.grantId,route:'slot'};assert.deepEqual(k.io.enumerate({claim},k.io.snapshot()),[]);
equipment.pouch(false);assert.throws(()=>s.start(stale),/stale/);assert.throws(()=>s.quotes(w.id,declaration),/no legal/);
assert.deepEqual(balances(),full);assertAC(w,'not-cast');equipment.pouch(true);castArmor(s,w);const expires=s.now+8*3600;
equipment.don(r.id);equipment.doff(r.id);assertAC(w,'active');
assert.deepEqual(balances().slice(1),full.slice(1));assert.deepEqual(health(),initialHp);bound();
const entering=balances(),at=s.now,initiativeSeed=seeds();assert.equal(s.startNative(spec),true);assert.deepEqual(seeds(),initiativeSeed);
assert.throws(()=>rest.begin(r.id,'short'),/occupied/);s.advanceTo(at);
const audit=()=>s.audit().filter(e=>e.type==='native-step');assert.ok(audit().length>0);
const snapshot=audit()[0].before;assert.deepEqual(party.actors.map(m=>snapshot[m.id].state.slots),entering);
assert.deepEqual(snapshot[w.id].state.defense,defense(w));assert.deepEqual(party.actors.map(m=>snapshot[m.id].state.prepared),battlePrep);
assert.notDeepEqual(seeds(),initiativeSeed);s.advanceTo(at+1);const parked=seeds(),count=audit().length;
assert.equal(day.at,1);s.advanceTo(at+2);bound();s.advanceTo(at+3);assert.equal(audit().length,count);assert.deepEqual(seeds(),parked);
s.advanceTo(at+12);assert.deepEqual(s.assessment().executionFaults,[]);bound();
const steps=audit(),result=steps.at(-1).result;assert.equal(day.at,result.turns);assert.ok(result.turns>0);
assert.equal(steps.filter(e=>e.boundary.kind==='encounter').length,1);assert.equal(day.battleIds,null);
const turns=round=>steps.filter(e=>e.boundary.kind==='turn'&&e.boundary.round===round).map(e=>e.boundary.index);
if(result.turns>1)assert.deepEqual(turns(2),turns(1).slice(0,turns(2).length));
assert.ok(steps.some(e=>e.operation?.targetId==='cipher'&&e.operation.ruleRef.name==='Study'));
assert.ok(steps.some(e=>e.payments.some(p=>p.kind==='Actor.pay'&&p.actorSource===party.actors.find(m=>m.id===p.actorId).selection)));
assert.deepEqual(prep(),battlePrep);assert.ok(health().some((hp,i)=>hp<initialHp[i]),'real enemy turns must injure this party');
const afterHp=health(),afterSlots=balances();assert.notDeepEqual(afterSlots[1],full[1]);
// The next task sees the actual injury, not a summary injected into new Actors.
const injured=party.actors.find((m,i)=>afterHp[i]>0&&afterHp[i]<initialHp[i]);
const [inspection]=s.quotes(injured.id,{adapterId:'inspect'});const action=s.start(inspection);s.advanceTo(s.now+6);
assert.equal(s.audit().find(e=>e.actionId===action && e.type==='completion').information[0].hp,injured.actor.hp);
assert.deepEqual(health(),afterHp);assert.deepEqual(balances(),afterSlots);bound();
assert.ok(c.actor.hp>0);rest.begin(c.id,'long');const start=s.now;
s.advanceTo(expires-1);assertAC(w,'active');s.advanceTo(expires);assertAC(w,'expired');
s.advanceTo(start+8*3600-1);assert.equal(rest.finish(c.id).status,'unfinished');assert.deepEqual(health(),afterHp);
s.advanceTo(start+8*3600);const receipt=rest.finish(c.id).recovery,applied=rest.apply(receipt);assert.equal(applied.status,'applied');
const e=applied.event;assert.equal(e.at,s.now);assert.equal(e.recoveryEvidence.method,'Actor.rest');assert.throws(()=>rest.apply(receipt));
assert.throws(()=>rest.consume(e,'information'),/already consumed/);assert.equal(party.information.acceptRecovery(e).status,'rejected');
assert.equal(party.information.acceptRecovery({...e}).status,'rejected');assert.deepEqual(prep(),battlePrep);
assert.deepEqual(c.actor.slots,full[1]);assert.equal(c.actor.hp,c.actor.p.hp);assert.deepEqual(w.actor.slots,afterSlots[0]);
const ordinary=c.access().ordinaryPrepared,next=c.sourceInventory.find(g=>g.basis==='class-list' && !c.access().prepared.includes(g.resource));
assert.throws(()=>c.prepare({...e},ordinary));c.prepare(e,[next.resource,...ordinary.slice(1)]);assert.ok(c.actor.prepared.has(next.resource));
assert.throws(()=>c.prepare(e,ordinary));bound();assert.deepEqual(s.assessment().executionFaults,[]);
console.log('Verified shared source party, optional paid Wizard defense, native dispatch and real recovery; rankEligible=false.');

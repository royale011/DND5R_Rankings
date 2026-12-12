import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {test} from 'node:test';
const [root]=process.argv.slice(2),load=p=>import(pathToFileURL(root+'/'+p));
const [{openPartyBattle},{selectDamage,POWER_WORD_POLICY},{resolvePowerWordKill}]=await Promise.all([
  load('adventure/party_battle.mjs'),load('adventure/damage_policy.mjs'),load('adventure/damage_power_word.mjs')]);
const rules=JSON.parse(readFileSync(root+'/adventure/damage-spells.json')).powerWordKill;
const ids=['Wizard','Cleric','Warlock','Rogue'],sourceRef='test:source-power-word-courtyard';
const decisions=s=>s.audit().flatMap(e=>e.damageDecisions??[]);
const payments=(s,id)=>s.audit().flatMap(e=>(e.payments??[]).filter(p=>p.actorId===id).map(p=>({spell:p.spell,rank:p.rank,family:p.family})));
const members=({freeHand=true,canSpeak=true}={})=>ids.map(id=>({id,pick:`${id}:17:0:0:0:0`,zone:'arena',lastLongRestFinished:null,
  inventory:{read:()=>({revision:0,canSpeak:id==='Wizard'?canSpeak:true,freeHand:id==='Wizard'?freeHand:true,
    wearingArmor:id!=='Wizard',usingShield:false,componentPouch:true,held:id==='Wizard'&&!freeHand?['walking-stick','rope']:[]}),
    armorHistory:()=>({actorId:id,donCount:0}),readableBook:()=>true,
    allows:(_n,c)=>(!c.verbal||id!=='Wizard'||canSpeak)&&(!c.somatic||id!=='Wizard'||freeHand)&&
      (!c.materials.length||id!=='Wizard'||freeHand)&&c.materials.every(m=>m.focusOrPouchAllowed&&!m.consumed&&!m.minCp)}}));

function run({name='Fire Giant',hp=100,learn=null,afterSelection=null,state='bound',rounds=4,urgent=true,freeHand=true}={}){
  let h,ref=null,far=false,declaration=null,view=null,beforeRng=null;
  // This private scene authority is the actual effect ledger for the closed
  // test encounter. It stores the exact spawned body/source, and tracked
  // active effects/interruption state. Player data cannot mint these records.
  const effectState=new WeakMap();
  const arena={sourceRef,testRefs:['tests/adventure_power_word_kill.mjs'],turnOffset:b=>Math.floor(6*b.ordinal/b.count),
    canSeeAttacker:()=>true,certify:()=>true,
    position(day,index,round,foes,near){
      if(ref===null){
        assert.equal(index,0);assert.equal(round,1);[ref]=foes;assert.equal(ref.m,day.w.monsters[name]);
        assert.equal(ref.hp,ref.m.hp);assert(hp>0&&hp<=ref.m.hp);
        // Counterfactual initial wounds are installed once at the actual first
        // native turn boundary. No stat block/proxy/Actor is substituted, and
        // observation or quotation never changes this state.
        ref.hp=hp;effectState.set(ref,{creatureSource:rules.targets[name].ref.sourceId,revision:0,activeEffects:[],castingInterruptions:[]});
        if(learn)assert.equal(h.party.information.resolve({actor:'Wizard',opportunity:'read-disclosure',args:{}}).status,'resolved');
      }
      return near;
    },
    observeDamage({foes}){return {sourceRef,targets:foes.map(e=>{
      assert.equal(e,ref);return {target:e,handle:'visible-creature',distanceFt:far?120:30};
    })};},
    powerWordKillState({target,targetHandle,at}){
      assert.equal(target,ref);assert.equal(h.session.now,at);
      const record=effectState.get(target);assert(record);
      if(state==='throw')throw Error('fixture authority became unavailable');
      if(state==='unknown-protection')return {...record,kind:'unbound-current-effects',target,targetHandle,at,sourceRef};
      if(state==='stale')return {...record,kind:'tracked-current-effects',target,targetHandle,at:at-1,sourceRef};
      return {...record,kind:'tracked-current-effects',target,targetHandle,at,sourceRef};
    }};
  if(state==='missing')delete arena.powerWordKillState;
  h=openPartyBattle({members:members({freeHand}),seed:1,information:{opportunities:[{id:'read-disclosure',method:'observe',label:'Read the actual marked encounter state'}],adapters:{
    quote:()=>({ok:true,token:{sourceRef}}),pay:()=>({ok:true,costs:[]}),time:(_r,charge)=>({status:charge({sourceRef})?'completed':'denied'}),
    geometry:()=>({ok:true,scope:'actual-marked-state',senses:['sight']}),
    perceive:()=>({observations:[{sense:'sight',subject:'visible-creature',predicate:'damage-statistic',
      value:{field:'hitPoints',value:hp,sourceRef:sourceRef+'#marked-wound-level'}}]})}},
    scene:{zones:[{id:'arena',sourceRef}],adapters:[],deadline:{at:60,sourceRef},
      briefing:{site:'One visible source creature, 30 feet away. Exact HP/defenses not disclosed absent a completed observation.',urgent},
      geometry:{sense:()=>({visibleEntities:[{id:'visible-creature',distanceFt:30}]})},
      damagePolicy:{enabled:true,onDeclaration(record){
        if(record.actorId!=='Wizard')return;declaration=record;view=ids.map(id=>h.session.view(id));
        const snapshots=h.party.actors.map(m=>m.io.snapshot()),rng=[h.day.r.x,...h.day.rd.map(r=>r.x)],history=h.damageSelection.audit();
        const preview=h.damageSelection.preview('Wizard');
        for(let n=0;n<3;n++){assert.deepEqual(h.damageSelection.preview('Wizard'),preview);assert.deepEqual(ids.map(id=>h.session.view(id)),view);}
        assert.deepEqual(h.party.actors.map(m=>m.io.snapshot()),snapshots);assert.deepEqual([h.day.r.x,...h.day.rd.map(r=>r.x)],rng);
        assert.deepEqual(h.damageSelection.audit(),history);beforeRng=h.day.rd[0].x;
        // These are adjudicator events after the genuine declaration, before
        // payment/effect. No substituted Actor, spell grant, payment or RNG.
        if(afterSelection==='far')far=true;
        if(afterSelection==='dead'){ref.hp=0;ref.dead=true;}
        if(afterSelection==='unresolved-effect')effectState.get(ref).activeEffects.push({sourceRef:'test:unresolved-live-effect'});
      }}}});
  const actors=h.party.actors.map(m=>m.actor),ios=h.party.actors.map(m=>m.io),slots=actors.map(a=>[...a.slots]);
  const initial=h.party.actors.map(m=>m.io.snapshot()),rng=[h.day.r.x,...h.day.rd.map(r=>r.x)],gaps=[...h.party.gaps];
  for(const id of ids){const p=h.damageSelection.preview(id);assert.deepEqual(h.damageSelection.preview(id),p);}
  assert.deepEqual(h.party.actors.map(m=>m.io.snapshot()),initial);assert.deepEqual([h.day.r.x,...h.day.rd.map(r=>r.x)],rng);assert.deepEqual([...h.party.gaps],gaps);
  assert(h.session.startNative({zone:'arena',names:[name],arena,options:{rounds,reach:30,urgent}}),JSON.stringify(h.session.assessment()));
  h.session.advanceTo(0);assert(declaration,'seed 1 reaches a genuine Wizard declaration at the first native boundary');
  assert(h.party.actors.every((m,i)=>m.actor===actors[i]&&m.io===ios[i]));
  const paid=payments(h.session,'Wizard'),execution=decisions(h.session).find(d=>d.kind==='damage-execution'&&d.declaration.actorId==='Wizard');
  const effect=decisions(h.session).find(d=>d.kind==='power-word-kill-effect');
  assert.equal(paid.length,1);assert(execution.paid);assert.equal(execution.cost.channel,'main');assert.equal(execution.cost.duration,6);
  for(let i=0;i<slots[0].length;i++)assert.equal(actors[0].slots[i],slots[0][i]-Number(i+1===paid[0].rank));
  return {h,ref,view,declaration,execution,effect,paid,slots,beforeRng,afterRng:actors[0].sccDay.rd[0].x};
}

test('real Wizard acquisition and source V-only payment precede the 100/101 private HP branch',()=>{
  const low=run({hp:100}),high=run({hp:101});
  assert.deepEqual(low.view,high.view);assert.deepEqual(low.declaration.input,high.declaration.input);
  assert.deepEqual(low.declaration.declaration,high.declaration.declaration);assert.deepEqual(low.paid,high.paid);
  assert.deepEqual(low.paid,[{spell:'Power Word Kill',rank:9,family:'slot'}]);
  const member=low.h.party.actors[0];assert(member.access().longBook.includes('Power Word Kill'));assert(member.actor.prepared.has('Power Word Kill'));
  assert.match(low.declaration.input.own.sourceRef,/adventure-initial-wizard-growth-v2:/);
  assert(low.declaration.declaration.grantId===member.sourceInventory.find(g=>g.resource==='Power Word Kill'&&g.basis==='spellbook').grantId);
  assert.deepEqual(low.execution.cost.cast.components,{verbal:true,somatic:false,materials:[]});
  assert.equal(low.effect.status,'instant-death');assert.equal(low.ref.dead,true);assert.equal(low.ref.hp,0);assert.equal(low.effect.actualDamage,0);
  assert.equal(low.effect.hitPointsRemoved,100);assert.deepEqual(low.effect.rolls,[]);assert.equal(low.beforeRng,low.afterRng);
  assert.equal(high.effect.status,'psychic-damage');assert.equal(high.effect.rolls.length,12);assert.notEqual(high.beforeRng,high.afterRng);
  assert.equal(high.effect.actualDamage,high.effect.rolled);assert.equal(high.ref.hp,101-high.effect.rolled);
  assert.equal(low.effect.permanentDefeat,false);assert.deepEqual(low.h.session.assessment().executionFaults,[]);
  assert.deepEqual(high.h.session.assessment().executionFaults,[]);
  console.log(JSON.stringify({scope:'Mechanism regression; no success-rate estimate',privateHP:[100,101],sameChoiceAndPayment:true,
    payment:low.paid,effects:[low.effect,high.effect]}));
});

test('printed Iron Golem psychic immunity affects damage after payment, never the no-damage death branch',()=>{
  const giant=run({hp:101}),low=run({name:'Iron Golem',hp:100}),high=run({name:'Iron Golem',hp:101});
  for(const r of [low,high]){
    assert.deepEqual(r.view,giant.view);assert.deepEqual(r.declaration.input,giant.declaration.input);
    assert.deepEqual(r.declaration.declaration,giant.declaration.declaration);assert.deepEqual(r.paid,giant.paid);
    assert(r.ref.m.immune.includes('psychic'));assert.equal(r.ref.m.hp,210);
  }
  assert.equal(low.ref.hp,0);assert.equal(low.effect.actualDamage,0);assert.equal(low.effect.psychicImmunityUsed,false);
  assert.equal(high.ref.hp,101);assert.equal(high.effect.actualDamage,0);assert.equal(high.effect.rolls.length,12);
  assert.deepEqual(high.effect.rolls,giant.effect.rolls);assert.equal(high.effect.status,'psychic-damage');
});

test('completed source-qualified HP observation can alter the finite strategy; psychic immunity does not imply death immunity',()=>{
  const unknown=run({hp:101}),known=run({hp:101,learn:'hp'});
  assert.notDeepEqual(known.view,unknown.view);assert.notEqual(known.declaration.declaration.spell,'Power Word Kill');
  assert(known.declaration.input.facts.some(f=>f.predicate==='damage-statistic'&&f.value.value===101&&f.provenance.sourceId));
  const knownLow=run({hp:100,learn:'hp'});assert.equal(knownLow.declaration.declaration.spell,'Power Word Kill');
  const input=knownLow.declaration.input, target=input.targets[0];
  // Pure forecast probes are not claims that an unimplemented Death Ward was
  // cast. They use the same witnessed fact schema, with explicit source refs.
  const immunity={id:'received-psychic-immunity',subject:target.handle,predicate:'damage-multiplier',observedBy:['Wizard'],
    provenance:{sourceId:rules.targets['Iron Golem'].ref.sourceId},value:{type:'psychic',factor:0,sourceRef:rules.targets['Iron Golem'].ref.sourceId}};
  const protectedFact={id:'received-active-death-ward',subject:target.handle,predicate:'death-protection',observedBy:['Wizard'],
    provenance:{sourceId:rules.refs.deathWard.sourceId},value:{kind:'instant-death',active:true,sourceRef:rules.refs.deathWard.sourceId}};
  const immune=selectDamage({...input,facts:[...input.facts,immunity]});assert.equal(immune.selected.candidateId,knownLow.declaration.forecast.selected.candidateId);
  const ward=selectDamage({...input,facts:[...input.facts,protectedFact]});assert.notEqual(ward.selected?.candidateId,immune.selected.candidateId);
  const candidate=input.candidates.find(c=>c.effect==='power-word-kill');assert(candidate,'a policy deferral does not remove the legal owned source candidate');
  assert.equal(ward.forecasts.find(f=>f.candidateId===candidate.id).policyEligible,false);
});

test('lost range or target after declaration preserves the same exact paid spell and never reselects',()=>{
  const base=run(),far=run({afterSelection:'far'}),dead=run({afterSelection:'dead'});
  for(const r of [far,dead]){
    assert.deepEqual(r.view,base.view);assert.deepEqual(r.declaration.declaration,base.declaration.declaration);assert.deepEqual(r.paid,base.paid);
    assert.equal(r.execution.status,'paid-no-valid-target');assert.equal(r.effect.status,'no-valid-target');
    assert.equal(r.beforeRng,r.afterRng);assert.equal(decisions(r.h.session).filter(d=>d.kind==='damage-declaration').length,1);
    assert.deepEqual(r.h.session.assessment().executionFaults,[]);
  }
  assert.equal(far.ref.hp,100);
});

test('unbound current effects/interruption are audited paid gaps before the encounter is stopped',()=>{
  for(const options of [{state:'missing'},{state:'unknown-protection'},{state:'stale'},{state:'throw'},{afterSelection:'unresolved-effect'}]){
    const r=run(options),audit=r.h.session.audit();
    assert.equal(r.effect.status,'coverage-gap');assert.equal(r.ref.hp,100);assert.equal(r.ref.dead,undefined);assert.equal(r.beforeRng,r.afterRng);
    assert.equal(r.h.party.actors[0].actor.slots[8],0);assert.equal(r.h.session.nativeActive,false);
    const step=audit.findIndex(e=>e.damageDecisions?.some(d=>d.kind==='power-word-kill-effect'));
    const fault=audit.findIndex(e=>e.type==='native-fault');
    assert(step>=0&&fault>step);assert.equal(audit[step].payments[0].spell,'Power Word Kill');
    assert(r.h.session.assessment().executionFaults.length);assert(audit.some(e=>e.type==='native-release'&&e.reason==='unscorable'));
    assert(!audit.some(e=>e.result?.won===true));
  }
});

test('Vecna has no casting ban: actual ownership pays, then unbound VEoR Counterspell/Undying is a gap',()=>{
  const r=run({name:'Vecna the Archlich',hp:100});
  assert.equal(r.declaration.declaration.spell,'Power Word Kill');assert.deepEqual(r.paid,[{spell:'Power Word Kill',rank:9,family:'slot'}]);
  assert.equal(r.ref.hp,100);assert.equal(r.effect.status,'coverage-gap');assert.match(r.effect.reason,/Dread Counterspell.*Undying/);
  assert.equal(r.h.session.nativeActive,false);assert(r.h.session.assessment().executionFaults.length);
  assert.match(rules.namedRestriction,/not a prohibition/);assert.equal(rules.targets['Vecna the Archlich'].ref.sourceId.split(':')[0],'VEoR');
});

test('real source availability, V-only hands, no forged Arcanum/DI, and horizon independence',()=>{
  const a=run({rounds:1}),b=run({rounds:4}),hands=run({freeHand:false});
  assert.deepEqual(a.declaration.input,b.declaration.input);assert.deepEqual(a.paid,b.paid);assert.deepEqual(hands.paid,b.paid);
  assert.deepEqual(hands.execution.cost.cast.components,{verbal:true,somatic:false,materials:[]});
  for(const id of ['Cleric','Warlock']){
    const view=b.h.damageSelection.preview(id),m=b.h.party.actors.find(m=>m.id===id);
    assert(!view.input.candidates.some(c=>c.spell==='Power Word Kill'));assert(!m.actor.prepared.has('Power Word Kill'));
    assert(!Object.keys(m.actor.arcanum??{}).includes('Power Word Kill'));
  }
  const notUrgent=run({urgent:false});assert.notEqual(notUrgent.declaration.declaration.spell,'Power Word Kill');
  assert.equal(notUrgent.declaration.input.urgent,false);assert.deepEqual(b.declaration.input.powerWordPolicy,POWER_WORD_POLICY);
  assert.equal(POWER_WORD_POLICY.unknownHitPoints,null);assert.equal(POWER_WORD_POLICY.unknownDeathProbability,null);
  assert.throws(()=>selectDamage({...b.declaration.input,powerWordPolicy:{...POWER_WORD_POLICY,unknownHitPoints:100}}),/unreviewed Power Word Kill strategy/);
  const silent=openPartyBattle({members:members({canSpeak:false}),seed:1,scene:{damagePolicy:true,zones:[{id:'arena',sourceRef}],adapters:[],
    geometry:{sense:()=>({at:'arena'})}}});
  assert(!silent.damageSelection.preview('Wizard').input.candidates.some(c=>c.spell==='Power Word Kill'),'the actual verbal component remains required');
  assert(!b.h.damageSelection.preview('Wizard').input.candidates.some(c=>c.spell==='Power Word Kill'),'the one real ninth-level slot remains spent');
  const wizard=b.h.party.actors[0],actor=wizard.actor,io=wizard.io,firstSlots=[...actor.slots];
  b.h.session.advanceTo(6);assert.equal(b.h.session.nativeActive,false);assert.deepEqual(actor.slots,firstSlots);
  assert.throws(()=>b.h.session.quotes('Wizard',{adapterId:'self-mage-armor'}),/no legal self Mage Armor payment/,
    'time and queries alone do not mint another own turn');
  b.h.session.scheduleOwnTurn({actorId:'Wizard',at:6,sourceRef:sourceRef+'#reviewed-exploration-window'});
  b.h.session.advanceTo(6);assert.equal(b.h.session.currentTurn('Wizard').kind,'exploration');
  const [armor]=b.h.session.quotes('Wizard',{adapterId:'self-mage-armor'});assert(armor);
  b.h.session.start(armor);b.h.session.advanceTo(12);
  assert.equal(wizard.actor,actor);assert.equal(wizard.io,io);assert.equal(actor.slots[8],0);assert.equal(actor.slots[0],firstSlots[0]-1);
  assert.equal(b.h.session.now,12);assert.deepEqual(b.h.session.assessment().executionFaults,[]);
});

test('effect scope rejects a changed/unreviewed body rather than inventing a death or a casting ban',()=>{
  let damageCalls=0,rollCalls=0;
  const base=run(), target={...base.ref,hp:100,dead:undefined,m:{...base.ref.m,immune:[]}};
  const gap=resolvePowerWordKill({rules,target,handle:'visible-creature',at:0,arena:{},roll:()=>{rollCalls++;},damage:()=>{damageCalls++;}});
  assert.equal(gap.status,'coverage-gap');assert.equal(target.hp,100);assert.equal(rollCalls,0);assert.equal(damageCalls,0);
});

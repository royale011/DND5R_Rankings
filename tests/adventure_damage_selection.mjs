import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {test} from 'node:test';
const [root]=process.argv.slice(2),load=p=>import(pathToFileURL(root+'/'+p));
const [{openPartyBattle},{openRitual,playRitual,times},{stations},{selectDamage,DAMAGE_PRIOR}]=await Promise.all([
  load('adventure/party_battle.mjs'),load('adventure/ritual.mjs'),load('adventure/ritual_turns.mjs'),load('adventure/damage_policy.mjs')]);
const ids=['Wizard','Cleric','Warlock','Rogue'],sourceRef='test:observed-courtyard',ward='test:visible-force-ward-v1';
const decisions=s=>s.audit().flatMap(e=>e.damageDecisions??[]);
const payments=(s,id)=>s.audit().flatMap(e=>(e.payments??[]).filter(p=>p.actorId===id).map(p=>({at:e.at,spell:p.spell,rank:p.rank,family:p.family})));
const sameChoice=d=>({spell:d.spell,rank:d.rank,route:d.route,grantId:d.grantId,targetHandles:d.targetHandles});
const members=()=>ids.map(id=>({id,pick:`${id}:14:0:0:0:0`,zone:'arena',lastLongRestFinished:null,
  inventory:{read:()=>({revision:0,canSpeak:true,freeHand:true,wearingArmor:id!=='Wizard',usingShield:false,componentPouch:true,held:[]}),
    armorHistory:()=>({actorId:id,donCount:0}),readableBook:()=>true,
    allows:(_n,c)=>c.materials.every(m=>m.focusOrPouchAllowed&&!m.consumed&&!m.minCp)}}));

function ordinary({hp=26,save=null,resist=null,immune=null,ac=null,learn=false,learnStatistic=false,afterSelection=null,rounds=4,urgent=false}={}){
  let h;const refs=new Map(),distances=new Map(),declarations=[];
  const arena={sourceRef,testRefs:['tests/adventure_damage_selection.mjs'],turnOffset:b=>Math.floor(6*b.ordinal/b.count),
    sightRef:sourceRef,canSeeAttacker:()=>true,certify:()=>true,
    observeDamage({foes,near,reach}){return {sourceRef,targets:foes.map(e=>{
      let handle=[...refs].find(([,v])=>v===e)?.[0];if(!handle){handle='foe-'+refs.size;refs.set(handle,e);}
      return {target:e,handle,distanceFt:distances.get(handle)??(near?5:reach)};
    })};}};
  h=openPartyBattle({members:members(),seed:17,information:{opportunities:[{id:'read-ward',method:'observe',label:'Read the visible ward'},
    {id:'read-save',method:'observe',label:'Read the disclosed Dexterity defense'}],adapters:{
    quote:()=>({ok:true,token:{sourceRef:ward}}),pay:()=>({ok:true,costs:[]}),
    time:(_r,charge)=>({status:charge({sourceRef:ward})?'completed':'denied'}),
    geometry:req=>({ok:true,scope:req.opportunity,senses:['sight']}),
    // A declared site rule, not a projection of e.m.immune. This genuine
    // information receipt is absent until the actor actually observes it.
    perceive:({scope})=>({observations:[scope==='read-save'?{sense:'sight',subject:'foe-1',predicate:'damage-statistic',
      value:{field:'save:dex',value:15,sourceRef:ward+'#declared-dexterity'}}:
      {sense:'sight',subject:'foe-1',predicate:'damage-multiplier',value:{type:'force',factor:0,sourceRef:ward}}]})}},
    scene:{zones:[{id:'arena',sourceRef}],adapters:[],deadline:{at:urgent?6:60,sourceRef},
      damagePolicy:{enabled:true,onDeclaration(record){
        if(record.actorId!=='Wizard')return;
        const before=h.party.actors.map(m=>m.io.snapshot()),rng=[h.day.r.x,...h.day.rd.map(r=>r.x)],history=h.damageSelection.audit();
        const view=ids.map(id=>h.session.view(id));
        const quote=h.damageSelection.preview('Wizard');
        for(let i=0;i<3;i++){assert.deepEqual(h.damageSelection.preview('Wizard'),quote);assert.deepEqual(ids.map(id=>h.session.view(id)),view);}
        assert.deepEqual(h.party.actors.map(m=>m.io.snapshot()),before);assert.deepEqual([h.day.r.x,...h.day.rd.map(r=>r.x)],rng);
        assert.deepEqual(h.damageSelection.audit(),history,'preview does not mint observations or declarations');
        declarations.push(record);
        // Counterfactual adjudicator event AFTER a genuine declaration, before
        // payment/effects. No source Actor, permission, component or RNG mock.
        if(afterSelection==='dead')for(const handle of record.declaration.targetHandles)refs.get(handle).hp=0;
        if(afterSelection==='immune')for(const handle of record.declaration.targetHandles)refs.get(handle).m={...refs.get(handle).m,immune:['force']};
        if(afterSelection==='out-of-range')for(const handle of record.declaration.targetHandles)distances.set(handle,1200);
      }},
      briefing:{site:'Visible hostiles; exact HP and defenses are not disclosed.',wardRule:ward,urgent,deadline:urgent?6:60},
      geometry:{sense:()=>({visibleEntities:[{id:'foe-0',distanceFt:30},{id:'foe-1',distanceFt:30}]})}}});
  const actors=h.party.actors.map(m=>m.actor),ios=h.party.actors.map(m=>m.io);
  const firstSnapshots=h.party.actors.map(m=>m.io.snapshot()),firstRng=[h.day.r.x,...h.day.rd.map(d=>d.x)],firstGaps=[...h.party.gaps].sort();
  for(const id of ids){const quote=h.damageSelection.preview(id);assert.deepEqual(h.damageSelection.preview(id),quote);}
  assert.deepEqual(h.party.actors.map(m=>m.io.snapshot()),firstSnapshots);assert.deepEqual([h.day.r.x,...h.day.rd.map(d=>d.x)],firstRng);
  assert.deepEqual([...h.party.gaps].sort(),firstGaps,'pure candidate queries do not write coverage state');
  assert(h.session.startNative({zone:'arena',names:['Orog','Orog'],arena,options:{rounds,reach:30,urgent}}));
  h.session.advanceTo(3);assert.equal(declarations.length,0);
  const target=refs.get('foe-1');assert(target&&target.hp>0);assert.equal(target.m.hp,42);
  // Private-state diagnostic variants, never new canonical Orog stat blocks.
  target.hp=hp;
  if(save!==null)target.m={...target.m,save:[...target.m.save].map((v,i)=>i===1?save:v)};
  if(resist!==null)target.m={...target.m,resist};if(immune!==null)target.m={...target.m,immune};if(ac!==null)target.m={...target.m,ac};
  if(learn)assert.equal(h.party.information.resolve({actor:'Wizard',opportunity:'read-ward',args:{}}).status,'resolved');
  if(learnStatistic)assert.equal(h.party.information.resolve({actor:'Wizard',opportunity:'read-save',args:{}}).status,'resolved');
  const view=ids.map(id=>h.session.view(id)),beforeSlots=[...actors[0].slots],beforeHP=target.hp;
  h.session.advanceTo(4);assert.equal(declarations.length,1);assert.deepEqual(h.session.assessment().executionFaults,[]);
  const declaration=declarations[0],paid=payments(h.session,'Wizard');assert.equal(paid.length,1);
  for(let i=0;i<beforeSlots.length;i++)assert.equal(actors[0].slots[i],beforeSlots[i]-Number(i+1===paid[0].rank));
  assert(h.party.actors.every((m,i)=>m.actor===actors[i]&&m.io===ios[i]));
  const execution=decisions(h.session).findLast(e=>e.kind==='damage-execution'&&e.declaration.actorId==='Wizard');
  assert(execution.paid);assert.equal(execution.cost.duration,6);assert.equal(execution.cost.channel,'main');
  assert(execution.cost.cast.components.verbal&&execution.cost.cast.components.somatic);
  assert(execution.cost.cast.components.materials.every(m=>m.focusOrPouchAllowed&&!m.consumed&&!m.minCp));
  return {h,target,view,declaration,execution,paid,beforeHP,afterHP:target.hp,beforeSlots};
}

test('ordinary source party: same views/private HP and defenses give the same owned declaration and native payment',()=>{
  const base=ordinary({hp:24,save:-100}),variants=[ordinary({hp:26,save:-100}),ordinary({hp:24,save:100}),
    ordinary({hp:24,save:-100,resist:['force']}),ordinary({hp:24,save:-100,immune:['force']}),ordinary({hp:24,save:-100,ac:35})];
  for(const r of variants){assert.deepEqual(r.view,base.view);assert.deepEqual(r.declaration.input,base.declaration.input);
    assert.deepEqual(sameChoice(r.declaration.declaration),sameChoice(base.declaration.declaration));assert.deepEqual(r.paid,base.paid);}
  assert.equal(base.declaration.declaration.spell,'Disintegrate');
  assert.equal(base.afterHP,0);assert.equal(variants[1].afterHP,24);assert.equal(variants[3].afterHP,24);
  assert.equal(base.beforeHP-base.afterHP,24);assert.equal(variants[0].beforeHP-variants[0].afterHP,26);
});

test('real observed ward knowledge may change policy; private immunity alone cannot',()=>{
  const unknown=ordinary({immune:['force']}),known=ordinary({immune:['force'],learn:true});
  assert.notDeepEqual(known.view,unknown.view);assert.notDeepEqual(sameChoice(known.declaration.declaration),sameChoice(unknown.declaration.declaration));
  assert(known.declaration.input.facts.some(f=>f.subject==='foe-1'&&f.value?.sourceRef===ward&&f.provenance.sourceId));
  assert.equal(known.declaration.input.prior.id,DAMAGE_PRIOR.id);
  const privateSave=ordinary({save:15}),knownSave=ordinary({save:15,learnStatistic:true});
  assert.notDeepEqual(knownSave.view,privateSave.view);assert.notDeepEqual(sameChoice(knownSave.declaration.declaration),sameChoice(privateSave.declaration.declaration));
  assert(knownSave.declaration.input.facts.some(f=>f.predicate==='damage-statistic'&&f.value.field==='save:dex'&&f.provenance.sourceId));
});

test('selected target failure or newly adjudicated immunity retains actual cost with no reselection',()=>{
  const ordinaryCast=ordinary(),dead=ordinary({afterSelection:'dead'}),immune=ordinary({afterSelection:'immune'}),far=ordinary({afterSelection:'out-of-range'});
  for(const r of [dead,immune,far]){assert.deepEqual(r.view,ordinaryCast.view);assert.deepEqual(r.declaration.input,ordinaryCast.declaration.input);
    assert.deepEqual(sameChoice(r.declaration.declaration),sameChoice(ordinaryCast.declaration.declaration));assert.deepEqual(r.paid,ordinaryCast.paid);}
  assert.equal(dead.execution.status,'paid-no-valid-target');assert.equal(far.execution.status,'paid-no-valid-target');assert.equal(far.afterHP,far.beforeHP);assert.equal(immune.afterHP,immune.beforeHP);
});

test('horizon isolation, explicit urgency, real deadline and continued resource ledger remain operative',()=>{
  const short=ordinary({rounds:1}),long=ordinary({rounds:4});
  assert.deepEqual(short.declaration.input,long.declaration.input);assert.deepEqual(short.paid,long.paid);
  const urgent=ordinary({urgent:true});assert.equal(urgent.declaration.input.urgent,true);
  assert.notDeepEqual(urgent.declaration.forecast.forecasts,long.declaration.forecast.forecasts);
  urgent.h.session.advanceTo(60);assert.equal(urgent.h.session.now,6);
  const before=[...long.h.party.actors[0].actor.slots];long.h.session.advanceTo(12);
  assert(long.h.party.actors[0].actor.slots.every((n,i)=>n<=before[i]));
  assert.deepEqual(long.h.session.assessment().executionFaults,[]);
});

function reachTemple(t,until){
  const p=t.player,entry=times['temple-entry'],lead=p.ids[0];
  const act=(id,name,to)=>p.start(id,p.view(id).attempts.find(a=>a.adapterId===name&&(!to||a.to===to)));
  const walk=to=>p.wait(p.now()+Math.max(...p.ids.map(id=>act(id,'walk',to))));
  p.wait(p.now()+act(lead,'receive-scout-report'));p.wait(p.now()+act(lead,'deliver-intelligence'));
  walk('pens');p.fightEscort();while(t.session.nativeActive&&p.now()<entry-15)p.wait(p.now()+1);
  p.wait(p.now()+act(lead,'take-prisoners-into-escort'));walk('threshold');p.wait(entry-1);walk('temple');
  p.wait(until);
}
test('real 3E route: 24/26 HP and private defense perturbations preserve the same pre-payment choice',()=>{
  const reference=openRitual({seed:1,variant:'assault'}),originalActors=reference.party.actors.map(m=>m.actor),originalIO=reference.party.actors.map(m=>m.io);
  const originalSlots=originalActors.map(a=>[...a.slots]);playRitual(reference);
  for(const [i,m] of reference.party.actors.entries()){
    assert.equal(m.actor,originalActors[i]);assert.equal(m.io,originalIO[i]);
    const paid=payments(reference.session,m.id);
    originalSlots[i].forEach((n,rank)=>assert.equal(m.actor.slots[rank],n-paid.filter(p=>p.family==='slot'&&p.rank===rank+1).length));
  }
  const event=decisions(reference.session).find(d=>d.kind==='damage-declaration'&&d.actorId===reference.player.ids[0]&&
    d.at>times['temple-entry']&&d.declaration.targetHandles[0].startsWith('wizard-'));
  assert(event,'a real temple Wizard source declaration is required');
  const pause=event.at-1,handle=event.declaration.targetHandles[0],index=stations.findIndex(s=>s.id===handle);assert(index>=0);
  function run(hp,immune=false){
    const t=openRitual({seed:1,variant:'assault'});reachTemple(t,pause);
    const target=t.nativeFoes()[index];assert.equal(target.m.name,'Red Wizard');assert.equal(target.m.hp,40);assert(hp>20);
    const oldHP=target.hp;target.hp=hp;if(immune)target.m={...target.m,immune:['acid','cold','fire','force','lightning','necrotic','poison','psychic','radiant','thunder']};
    const views=t.player.ids.map(id=>t.player.view(id)),start=t.session.audit().length,slots=[...t.party.actors[0].actor.slots];
    t.player.wait(event.at);
    const rows=t.session.audit().slice(start),decision=rows.flatMap(e=>e.damageDecisions??[]).find(d=>d.kind==='damage-declaration'&&d.actorId===t.player.ids[0]);
    assert(decision);const paid=rows.flatMap(e=>(e.payments??[]).filter(p=>p.actorId===t.player.ids[0]).map(p=>({spell:p.spell,family:p.family,rank:p.rank})));
    assert.equal(paid.length,1);assert.deepEqual(t.session.assessment().executionFaults,[]);
    for(let i=0;i<slots.length;i++)assert.equal(t.party.actors[0].actor.slots[i],slots[i]-Number(i+1===paid[0].rank));
    return {views,decision,paid,afterHP:target.hp,oldHP};
  }
  const a=run(24),b=run(26),c=run(24,true);
  for(const r of [b,c]){assert.deepEqual(r.views,a.views);assert.deepEqual(r.decision.input,a.decision.input);assert.deepEqual(r.paid,a.paid);}
  console.log(JSON.stringify({scope:'Actual 3E counterfactual, not a new scored healing/stat block',at:event.at,handle,priorHP:a.oldHP,
    privateHP:[24,26],sameDeclaration:true,payment:a.paid,actualRemainingHP:[a.afterHP,b.afterHP,c.afterHP]}));
});

test('pure policy rejects undeclared priors/private target fields and never receives native actors',()=>{
  const r=ordinary(),input=r.declaration.input;
  assert.deepEqual(selectDamage(input),r.declaration.forecast);
  assert.throws(()=>selectDamage({...input,targets:input.targets.map(t=>({...t,hp:26}))}),/unbound public target/);
  assert.throws(()=>selectDamage({...input,prior:{...DAMAGE_PRIOR,unknownHitPointCap:26}}),/unreviewed private defense prior/);
  assert.throws(()=>selectDamage({...input,own:r.h.party.actors[0].actor}),/plain JSON data/);
});

test('real long-rest preparation is current IO authority; acquired unbound damage is visible and the initial offense cache is never consulted',()=>{
  const h=openPartyBattle({members:members(),seed:17,scene:{damagePolicy:true,zones:[{id:'arena',sourceRef}],adapters:[],
    briefing:{site:'A protected rest and a visible source courtyard.'},geometry:{sense:()=>({at:'arena'})}}});
  const w=h.party.actors[0],actor=w.actor,io=w.io,spell='Burning Hands';
  assert(w.access().longBook.includes(spell));assert(!w.access().prepared.includes(spell));assert(!actor.p.offense.some(([n])=>n===spell));
  const grant=w.sourceInventory.find(g=>g.resource===spell&&g.basis==='spellbook');assert(grant?.grantId);
  const req={actorId:w.id,claim:{spell,route:'slot',grantId:grant.grantId}};
  assert.deepEqual(io.enumerate(req,io.snapshot()),[],'acquired but not yet prepared');
  const [armor]=h.session.quotes(w.id,{adapterId:'self-mage-armor'}),full=actor.slots[0];
  h.session.start(armor);h.session.advanceTo(6);assert.equal(actor.slots[0],full-1);
  h.party.rests.begin(w.id,'long');h.session.advanceTo(6+8*3600);
  const rest=h.party.rests.apply(h.party.rests.finish(w.id).recovery);assert.equal(rest.status,'applied');
  assert.equal(actor.slots[0],full);assert.equal(h.party.actors[0].actor,actor);assert.equal(h.party.actors[0].io,io);
  const old=w.access().ordinaryPrepared;
  assert.throws(()=>w.prepare(rest.event,['Chain Lightning',...old.slice(1)]),/invalid represented occupations/,
    'an eligible print is not an acquired spellbook member');
  w.prepare(rest.event,[spell,...old.slice(1)]);assert(actor.prepared.has(spell));
  assert(!actor.p.offense.some(([n])=>n===spell),'the legacy initial cache itself has not been rewritten');
  assert(io.enumerate(req,io.snapshot()).some(q=>q.cost.rank===1));
  // A diagnostic guard on a derived cache, not a grant/stat/payment override.
  // Actual access, source rules and resources remain exactly the native ones.
  Object.defineProperty(actor.p,'offense',{get(){throw Error('read stale initial offense cache');}});
  const preview=h.damageSelection.preview(w.id);
  assert(preview.forecast.unmodeledCandidates.some(c=>c.spell===spell&&c.grantId===grant.grantId&&c.status==='effect-unbound'));
  const seen=new Map(),arena={sourceRef,testRefs:['tests/adventure_damage_selection.mjs'],turnOffset:b=>Math.floor(6*b.ordinal/b.count),
    canSeeAttacker:()=>true,certify:()=>true,observeDamage({foes,near,reach}){return {sourceRef,targets:foes.map(e=>{
      if(!seen.has(e))seen.set(e,'rest-foe-'+seen.size);return {target:e,handle:seen.get(e),distanceFt:near?5:reach};
    })};}};
  assert(h.session.startNative({zone:'arena',names:['Orog','Orog'],arena,options:{rounds:2,reach:30}}));
  h.session.advanceTo(h.session.now+5);assert.deepEqual(h.session.assessment().executionFaults,[]);
  const declaration=decisions(h.session).find(d=>d.kind==='damage-declaration'&&d.actorId===w.id);assert(declaration);
  assert(declaration.forecast.unmodeledCandidates.some(c=>c.spell===spell));
  assert(payments(h.session,w.id).length>0,'a supported owned formula still executes with actual payment');
});

test('missing observation authority is a reported gap before native work, not silent legacy or invented observations',()=>{
  const h=openPartyBattle({members:members(),seed:17,scene:{damagePolicy:true,zones:[{id:'arena',sourceRef}],adapters:[],
    geometry:{sense:()=>({at:'arena'})}}});
  const slots=h.party.actors.map(m=>[...m.actor.slots]),rng=[h.day.r.x,...h.day.rd.map(r=>r.x)];
  const arena={sourceRef,testRefs:['tests/adventure_damage_selection.mjs'],turnOffset:()=>0,certify:()=>true,canSeeAttacker:()=>true};
  assert.equal(h.session.startNative({zone:'arena',names:['Orog'],arena,options:{rounds:1,reach:30}}),false);
  assert.match(h.session.assessment().executionFaults[0].reason,/unbound damage target observation/);
  assert.deepEqual(h.party.actors.map(m=>m.actor.slots),slots);assert.deepEqual([h.day.r.x,...h.day.rd.map(r=>r.x)],rng);
  assert.equal(h.damageSelection.view('Wizard').observed,false);
});

test('the pinned full formula catalog retains Psychic Scream and Meteor Swarm composite forecasting without granting them',()=>{
  const catalog=JSON.parse(readFileSync(root+'/adventure/damage-spells.json'));
  assert.deepEqual(catalog.formulas['Psychic Scream'],[9,14,6,0,0,'int','psychic',true,10,90]);
  assert.equal(catalog.formulas['Meteor Swarm'][6],'meteor');assert.match(catalog.formulaSource.rayLfSha256,/^[a-f0-9]{64}$/);
  const r=ordinary(),base=r.declaration.input;
  const candidate={...base.candidates[0],id:'forecast-only-meteor',spell:'Meteor Swarm',rank:9,dice:40,faces:6,flat:0,
    test:'save',saveAbility:'dex',damageType:'meteor',half:true,cap:1,rangeFt:5280};
  const input={...base,candidates:[candidate],unmodeled:[],fallback:0};
  const before=selectDamage(input),known={...input,facts:[{id:'observed-fire-ward',subject:input.targets[0].handle,predicate:'damage-multiplier',
    value:{type:'fire',factor:0,sourceRef:ward},observedBy:['Wizard'],provenance:{sourceId:ward}}]};
  assert.equal(selectDamage(known).forecasts[0].expectedDamage,before.forecasts[0].expectedDamage/2);
  assert.equal(before.measurement,false);assert.equal(before.actualDamage,null);
});

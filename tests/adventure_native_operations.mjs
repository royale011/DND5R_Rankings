// Source integration, not a combat fixture: materialized by test_adventure_battle_operations.py.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const root = process.argv[2];
const load = file => import(pathToFileURL(path.join(root, file)).href);
const packet = JSON.parse(fs.readFileSync(path.join(root,'packet.json'),'utf8'));
const trial = path.dirname(packet.nativePath);
const A = await load(packet.nativePath), C = await load(packet.combatPath);
const {Day} = await load(trial+'/actions.mjs');
const {nativeDayClock} = await load('adventure/battle_clock.mjs');
const {studyRule} = await load('adventure/operation_rules.mjs');
assert.match(studyRule.sha256,/^[a-f0-9]{64}$/);
assert.equal(studyRule.name,'Study');
const {AdventureSession} = await load('adventure/session.mjs');
const edition = path.basename(root), testRefs = ['tests/adventure_native_operations.mjs'];
const zone = 'cipher-desk', sceneRef = testRefs[0]+'#desk';
const ciphers = [{id:'inscription-a', dc:5}, {id:'inscription-b', dc:30}, {id:'inscription-c', dc:15}];

function desk({certified=true, interrupt='injury'}={}) {
  const rows = ['Fighter','Cleric','Wizard','Fighter'].map(cls => packet.selections[`${cls}:5:0:0:0:0`]);
  const w = structuredClone(rows[0].world);
  w.clericSet = new Set(w.clericList); w.window ??= Array(24).fill(0);
  const profiles = A.prepareProfiles(rows.map((q,i)=>({...structuredClone(q.profile), adventureActorId:`p${i}`})), w);
  w.adventurePrepared = Object.fromEntries(profiles.map(p => [p.adventureActorId, {prepared:[...p.known], arcanum:[...p.arcanum]}]));
  profiles.forEach(p => C.readyCombat(p));
  const day = new Day(w,profiles,5,0,1,'ordinary',441);
  day.party.forEach(a => C.setup(a));
  const foes = Array.from({length:3}, () => C.enemy(day,'Ogre'));
  const worker = day.party[2]; // p2 is the Wizard; the fighters retain their native Surge decisions
  const members = day.party.map((actor,i) => ({actor, id:`p${i}`, sourceRef:rows[i].sourceId, io:{snapshot(){
    const state = {hp:actor.hp, dead:actor.dead, incapacitated:!!actor.incapacitated,
      ownerTurns:actor.special.ownerTurns??0, onTurn:!!actor.special.onTurn,
      react:actor.react, bonus:actor.bonus, slots:[...actor.slots], spent:actor.spent,
      deathSaves:actor.successes+actor.failures};
    return {state,version:JSON.stringify(state)};
  }}}));
  const checked=[], positioned=[], dispatch=[];
  const check=day.check.bind(day);
  day.check=(ids,skill,dc,opts)=>{
    const success=check(ids,skill,dc,opts); // observe, don't substitute a result or draw extra dice
    checked.push({ids:[...ids],skill,dc,opts,round:day.at,onTurn:worker.special.onTurn,success});
    return success;
  };
  const arena = {sourceRef:sceneRef, testRefs,
    // Test adjudication: the entries at the desk resolve together two seconds
    // into each round, world first then native initiative. Not a generic map.
    turnOffset:()=>2,
    certify({boundary,positions}) {
      dispatch.push({boundary,hp:foes.map(e=>e.hp)});
      return positions.every(p=>p.at===zone) && !day.publicParty;
    },
    position(d,i,r,alive,near){
      assert.equal(d,day); assert.ok(alive.every(e=>foes.includes(e)));
      positioned.push({i,r}); return near; // before offense, including attacks which miss
    }
  };
  const operation = {kind:'study-ciphers',id:'read-desk',actorId:'p2',arena,zone,sourceRef:sceneRef,testRefs,ciphers,
    // At this stationary desk p2 already holds all three distinct inscriptions.
    certify:({actorId,zone:at,targetId})=>certified && actorId==='p2' && at===zone && ciphers.some(c=>c.id===targetId)};
  const sourceRef = `${edition}:${packet.combatPath}#battle`;
  const clock = nativeDayClock({day,members,edition,sourceRef,payRef:`${edition}:${packet.nativePath}#Actor.pay`,operations:[operation]});
  const hazard = {id:'falling-stone',sourceRef:sceneRef,edition,testRefs,
    world:()=>({ok:true,apply:true}),apply(){
      assert.ok(worker.hp>0);
      if(interrupt==='injury')worker.hit(worker.hp+worker.temp,day.rd[2]);
      else worker.incapacitated=true;
    }};
  const session = new AdventureSession({nativeClock:clock,sourceSnapshot:edition,zones:[{id:zone,sourceRef}],
    actors:members.map(({id,io})=>({id,identity:id,zone,io})),adapters:[hazard],geometry:{sense:()=>[]},knowledgeView:()=>[]});
  const spec = {zone,arena,options:{rounds:3,reach:5},names:foes,operationId:operation.id};
  return {session,spec,day,foes,checked,positioned,dispatch};
}

for(const interrupt of ['injury','incapacity']){
  const {session:s,spec,day,foes,checked,positioned,dispatch}=desk({interrupt});
  s.schedule({at:14,adapterId:'falling-stone',sourceRef:sceneRef,target:'p2'});
  assert.equal(s.startNative(spec),true); s.advanceTo(2);
  const initiatives=foes.map(e=>e.order); assert.ok(initiatives.every(Number.isFinite));
  s.advanceTo(18); assert.deepEqual(s.assessment(),{scorable:true,executionFaults:[]});
  assert.deepEqual(foes.map(e=>e.order),initiatives); assert.equal(day.at,3);
  assert.ok(Math.abs(day.hours-18/3600)<1e-10);
  const events=s.audit(), steps=events.filter(e=>e.type==='native-step');
  const own=steps.filter(e=>e.boundary.kind==='turn' && e.boundary.index===2);
  assert.deepEqual(own.map(e=>e.at),[2,8,14]);
  assert.deepEqual(checked.map(q=>[q.round,q.ids,q.skill,q.dc,q.opts,q.onTurn]),
    ciphers.slice(0,2).map((c,i)=>[i+1,[2],'Investigation',c.dc,{time:false,help:false},true]));
  assert.deepEqual(checked.map(q=>q.success),[true,false]); // both cost the entire main action
  for(const [i,e] of own.slice(0,2).entries()){
    assert.deepEqual(e.operation,{id:spec.operationId,kind:'study-ciphers',actorId:'p2',sourceRef:sceneRef,testRefs,
      ruleRef:studyRule,round:i+1,targetId:ciphers[i].id,dc:ciphers[i].dc,
      channel:'main',status:checked[i].success?'deciphered':'failed'});
    const before=e.before.p2.state, after=e.after.p2.state;
    assert.equal(after.ownerTurns,before.ownerTurns+1); assert.equal(after.onTurn,false);
    assert.deepEqual(after.slots,before.slots); assert.equal(after.react,true);
  }
  assert.ok(positioned.every(q=>q.i!==2),'no normal offense path, even an attack that would miss');
  let defenders=new Set();
  for(let j=0;j+1<dispatch.length;j++){
    const {boundary:b,hp}=dispatch[j]; if(b.kind!=='turn'||b.index>=4)continue;
    const after=dispatch[j+1].hp;
    if(b.index===2)assert.deepEqual(after,hp,'no damage from the worker turn');
    else if(after.some((n,k)=>n<hp[k]))defenders.add(b.index);
  }
  assert.ok(defenders.size>=2,'other party members must actually damage source-built foes');
  const world=events.find(e=>e.type==='world'); assert.equal(world.at,own[2].at);
  assert.ok(events.indexOf(world)<events.indexOf(own[2]));
  const last=own[2]; assert.ok(!last.operation?.channel);
  if(interrupt==='injury'){
    assert.ok(world.before.p2.state.hp>0); assert.equal(last.before.p2.state.hp,0);
    assert.equal(last.after.p2.state.hp,0); assert.ok(last.after.p2.state.deathSaves>0);
    assert.equal(last.after.p2.state.ownerTurns,last.before.p2.state.ownerTurns);
  }else{
    assert.equal(last.operation.status,'incapacitated'); assert.ok(last.before.p2.state.hp>0);
  }
  assert.doesNotMatch(JSON.stringify(s.view('p2')),/ordinal|inscription-c|Ogre/);
}

// A request selects a reviewed ID; neither an option callback nor a look-alike
// binding supplied at encounter entry is executable. Refuse before initiative.
for(const change of [s=>({...s,operationId:{operate(){throw Error('executed');}}}),
                     s=>({...s,options:{...s.options,operate(){throw Error('executed');}}}),
                     s=>({...s,arena:{...s.arena}})]){
  const {session:s,spec,day,checked}=desk();
  assert.equal(s.startNative(change(spec)),false);assert.equal(day.at,0);assert.deepEqual(checked,[]);
  assert.match(s.assessment().executionFaults[0].reason,/unbound battle option|out-of-scene native operation/);
}
{
  const {session:s,spec,checked}=desk({certified:false});
  assert.equal(s.startNative(spec),false);assert.deepEqual(checked,[]);
  assert.match(s.assessment().executionFaults[0].reason,/geometry or joint timing/);
}

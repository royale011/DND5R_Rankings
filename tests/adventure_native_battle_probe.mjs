// Called by test_adventure_battle_edition.py. No fallback profiles, monsters,
// simulated payments, mock dice or expected-win values.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const [base,derived]=process.argv.slice(2);
const load=(dir,file)=>import(pathToFileURL(path.join(dir,file)).href);
const packet=dir=>JSON.parse(fs.readFileSync(path.join(dir,'packet.json'),'utf8'));
const P=packet(derived), trail=path.dirname(P.nativePath);
const picks=['Fighter:5:0:0:0:0','Cleric:5:0:0:0:0','Wizard:5:0:0:0:0','Fighter:5:0:0:0:0'];
async function runEnv(dir,seed){
  const A=await load(dir,P.nativePath), C=await load(dir,P.combatPath),{Day}=await load(dir,trail+'/actions.mjs');
  const rows=picks.map(k=>packet(dir).selections[k]);
  const w=structuredClone(rows[0].world);w.clericSet=new Set(w.clericList);w.window??=Array(24).fill(0);
  assert.ok(w.monsters && w.tables && w.spells,'selection must carry native world');
  const profiles=A.prepareProfiles(rows.map((q,i)=>({...structuredClone(q.profile),adventureActorId:`p${i}`})),w);
  w.adventurePrepared=Object.fromEntries(profiles.map(p=>[p.adventureActorId,{prepared:[...p.known],arcanum:[...p.arcanum]}]));
  for(const p of profiles)C.readyCombat(p);
  const day=new Day(w,profiles,5,0,1,'ordinary',seed);
  for(const a of day.party)C.setup(a);
  const names=['Ogre','Mage','Young Red Dragon','Adult Black Dragon','Archmage','Thayan Apprentice'].filter(n=>w.monsters[n]);
  assert.ok(names.length>=2,'need multiple represented native enemies');
  return {day,C,rows,foes:[names[0],names[1],names[0]].map(n=>C.enemy(day,n))};
}
// Normalize object links (including back-pointers in SCC/parity), not just
// aggregate damage. Avoid reserializing immutable profile/world definitions.
function state({day,foes}){
  const seen=new Map([[day.w,'world'],...day.party.map((a,i)=>[a.p,'profile'+i]),...foes.map(e=>[e.m,'monster:'+e.m.name])]);
  function visit(x,at){
    if(typeof x==='function')return '[function]';
    if(x===null||typeof x!=='object')return x;
    if(seen.has(x))return {ref:seen.get(x)};seen.set(x,at);
    if(x instanceof Set)return visit([...x],at+'.set');
    if(x instanceof Map)return visit([...x],at+'.map');
    if(Array.isArray(x))return x.map((v,i)=>visit(v,at+'.'+i));
    return Object.fromEntries(Object.keys(x).sort().map(k=>[k,visit(x[k],at+'.'+k)]));
  }
  return visit({day,foes},'$');
}
function summary({foes,...r}){return r;}
for(const [seed,opt] of [[151,{reach:5}],[592,{reach:60,pursuit:true,needKill:true,choke:true}],[981,{reach:30,healer:true}]]){
  const old=await runEnv(base,seed), next=await runEnv(derived,seed);
  assert.deepEqual(state(old),state(next));
  const o={rounds:4,...opt};
  const a=old.C.battle(old.day,old.foes,o), b=next.C.battle(next.day,next.foes,o);
  assert.deepEqual(summary(b),summary(a));assert.ok(a.turns>0);
  assert.deepEqual(state(old),state(next));
}
// Place the same external injury first via the original phase seam, then from
// OUTSIDE the suspended generator. No replay to recover the instruction pointer.
{
  const old=await runEnv(base,9001), next=await runEnv(derived,9001);
  let phases=0, resumes=0, changed=false;
  function injury(env){const a=env.day.party[0];assert.ok(a.hp>0);a.hit(a.hp+a.temp,env.day.rd[0]);assert.equal(a.hp,0);}
  const ref=old.C.battle(old.day,old.foes,{rounds:3,phase(){if(++phases===2)injury(old);}});
  const party=next.day.party.slice(),foes=next.foes.slice();
  const it=next.C.battleSteps(next.day,next.foes,{rounds:3});let q=it.next();
  while(!q.done){
    if(q.value.kind==='turn'&&++resumes===2){
      const orders=foes.map(e=>e.order);assert.ok(orders.every(Number.isFinite));
      injury(next);changed=true;q=it.next();assert.deepEqual(foes.map(e=>e.order),orders);continue;
    }
    q=it.next();
  }
  assert.ok(changed);assert.equal(resumes,phases);assert.deepEqual(summary(q.value),summary(ref));
  assert.ok(q.value.foes.every((e,i)=>e===foes[i])&&next.day.party.every((a,i)=>a===party[i]));
  assert.deepEqual(state(next),state(old));
}
const {AdventureSession}=await load(derived,'adventure/session.mjs');
const {nativeDayClock}=await load(derived,'adventure/battle_clock.mjs');
function sessionFor(env){
  const {day,rows}=env;
  const publicState=a=>({hp:a.hp,dead:a.dead,slots:a.slots.slice(),react:a.react,bonus:a.bonus,spent:a.spent});
  const members=day.party.map((actor,i)=>({actor,id:`p${i}`,sourceRef:rows[i].sourceId,io:{snapshot(){
    const state=publicState(actor);return {state,version:JSON.stringify(state)};
  }}}));
  const edition=path.basename(derived),sourceRef=`${edition}:${P.combatPath}#battle`;
  const clock=nativeDayClock({day,members,edition,sourceRef,payRef:`${edition}:${P.nativePath}#Actor.pay`});
  const job={id:'job',sourceRef:'test:overlap',edition,testRefs:['adventure_native_battle_probe'],
    propose:()=>[{}],precheck:()=>({channel:'main',duration:8,payment:null}),begin:()=>({ok:true}),resolve:()=>({ok:true}),
    world:()=>({ok:true,apply:true}),apply(){ const a=day.party[2];a.hit(a.hp+a.temp,day.rd[2]); }};
  const session=new AdventureSession({nativeClock:clock,sourceSnapshot:edition,adapters:[job],zones:[{id:'arena',sourceRef}],
    geometry:{sense:()=>[]},knowledgeView:()=>[],actors:members.map(m=>({id:m.id,zone:'arena',identity:m.id,io:m.io}))});
  // Explicit timing for this test arena, not default timing supplied by combat.
  const arena={sourceRef:'probe:one-instant-after-world',testRefs:['adventure_native_battle_probe'],
    certify:()=>true,turnOffset:e=>e.ordinal===0?0:3};
  const spec={zone:'arena',names:env.foes,options:{rounds:2,reach:5},arena};
  return {session,spec,sourceRef};
}
{
  const env=await runEnv(derived,441),{session:s,spec,sourceRef}=sessionFor(env);
  const d=env.day;
  s.schedule({at:3,adapterId:'job',sourceRef,target:'p2'});
  const before=state(env);assert.equal(s.startNative(spec),true);
  assert.deepEqual(state(env),before,'reservation is not an initiative roll');
  s.advanceTo(0);
  const quoted=state(env);const [ticket]=s.quotes('p1',{adapterId:'job'});
  assert.throws(()=>s.start(ticket),/occupied/);s.view('p1');assert.deepEqual(state(env),quoted);
  const orders=env.foes.map(e=>e.order);s.advanceTo(3);assert.deepEqual(env.foes.map(e=>e.order),orders);
  const events=s.audit().filter(e=>e.at===3);assert.equal(events[0].type,'mutation');
  assert.ok(events.find(e=>e.type==='world').after.p2.state.hp===0);
  assert.ok(events.some(e=>e.type==='native-step'&&e.before.p2.state.hp===0));
  s.advanceTo(12);assert.deepEqual(s.assessment(),{scorable:true,executionFaults:[]});
  const steps=s.audit().filter(e=>e.type==='native-step');const result=steps.at(-1).result;
  assert.ok(result.turns>0&&result.turns<=2);assert.equal(d.at,result.turns);
  assert.ok(Math.abs(d.hours-12/3600)<1e-12);assert.equal(d.battleIds,null);
  assert.equal(s.audit().find(e=>e.type==='native-release').at,result.turns*6);
  assert.ok(!JSON.stringify(s.view('p1')).includes('ordinal'));
  for(const p of steps.flatMap(e=>e.payments)){assert.equal(p.kind,'Actor.pay');assert.ok(p.sourceRef.endsWith('#Actor.pay')&&p.actorSource&&p.family);}
}
{
  const env=await runEnv(derived,56),{session:s,spec}=sessionFor(env);
  const [ticket]=s.quotes('p0',{adapterId:'job'});s.start(ticket);
  const before=state(env);assert.equal(s.startNative(spec),false);assert.deepEqual(state(env),before);
  assert.equal(s.assessment().scorable,false);assert.match(s.assessment().executionFaults[0].reason,/joint action timing/);
}

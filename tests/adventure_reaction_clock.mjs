// A real derived engine and a real Session, with authority-only sight fixtures.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const [dir]=process.argv.slice(2),load=p=>import(pathToFileURL(`${dir}/${p}`));
const P=JSON.parse(readFileSync(`${dir}/packet.json`));
const A=await load(P.nativePath),C=await load(P.combatPath);
const {Day}=await load(P.nativePath.replace(/actors\.mjs$/,'actions.mjs'));
const {nativeDayClock}=await load('adventure/battle_clock.mjs');
const {AdventureSession}=await load('adventure/session.mjs');
const {ordinaryArenaSight}=await load('adventure/visible_arena.mjs');
const selected=P.selections['Rogue:5:0:0:0:0'];
assert.ok(selected && selected.profile.cls==='Rogue' && selected.profile.level===5);
function open(value,options={}){
  const w=structuredClone(selected.world);w.clericSet=new Set(w.clericList);
  w.window=w.cards.map(c=>c.briefing==='可过夜准备'?3:c.briefing==='事前简报'?1:0);
  const index=w.window.indexOf(0);assert.ok(index>=0);
  const profiles=A.prepareProfiles(Array.from({length:4},(_,i)=>({...structuredClone(selected.profile),adventureActorId:'r'+i})),w);
  w.adventurePrepared=Object.fromEntries(profiles.map(p=>[p.adventureActorId,{prepared:[...p.known],arcanum:[...p.arcanum]}]));
  for(const p of profiles)C.readyCombat(p);
  const day=new Day(w,profiles,5,index,0,'ordinary',41);
  for(const a of day.party)C.setup(a);
  const members=day.party.map((actor,i)=>({actor,id:'r'+i,sourceRef:selected.sourceId,io:{snapshot(){
    const state={hp:actor.hp,dead:actor.dead,react:actor.react,slots:[...actor.slots]};
    return {version:JSON.stringify(state),state};
  }}}));
  const edition=dir.split('/').at(-1),sourceRef=`${edition}:${P.combatPath}#battle`;
  const clock=nativeDayClock({day,members,edition,sourceRef,payRef:`${edition}:${P.nativePath}#Actor.pay`});
  const session=new AdventureSession({nativeClock:clock,sourceSnapshot:edition,zones:[{id:'hall',sourceRef:'test:open-lit-hall'}],
    actors:members.map(m=>({id:m.id,io:m.io,identity:'Rogue',zone:'hall'})),adapters:[],geometry:{sense:()=>[]}});
  const queries=[];
  const arena={sourceRef:'test:open-lit-hall',testRefs:['tests/adventure_reaction_clock.mjs'],
    certify:({zone,positions})=>zone==='hall' && positions.every(p=>p.at==='hall'),
    turnOffset:e=>Math.floor(6*e.ordinal/e.count)};
  if(value!=='missing')arena.canSeeAttacker=hit=>{
    const m=members.find(m=>m.id===hit.defenderId);
    assert.equal(hit.day,day);assert.equal(hit.defender,m.actor);
    assert.equal(hit.attacker,day.currentAttacker);assert.equal(hit.attacker.m,w.monsters.Orog);
    assert.equal(hit.boundary.kind,'turn');assert.ok(hit.boundary.index>=16);
    assert.equal(hit.now,session.now);assert.equal(hit.zone,'hall');
    queries.push({hit,hp:m.actor.hp,react:m.actor.react});
    return value;
  };
  const spec={zone:'hall',names:Array(4).fill('Orog'),options:{rounds:2,reach:15,...options},arena};
  return {day,session,members,queries,spec};
}
for(const value of [true,false,undefined,'missing']){
  const h=open(value),{session:s}=h;
  assert.equal(s.startNative(h.spec),true);s.advanceTo(12);
  if(typeof value==='boolean'){
    assert.ok(h.queries.length>0,'actual incoming eligible attack required');
    assert.deepEqual(s.assessment().executionFaults,[]);
    assert.ok(s.audit().some(e=>e.type==='native-step'&&e.done));
  }else{
    assert.equal(s.assessment().scorable,false);
    assert.match(s.assessment().executionFaults[0].reason,/Uncanny Dodge visibility unknown/);
    assert.equal(s.audit().findLast(e=>e.type==='native-release').reason,'unscorable');
    if(value===undefined){
      assert.equal(h.queries.length,1);
      const q=h.queries[0];assert.equal(q.hit.defender.hp,q.hp);assert.equal(q.hit.defender.react,q.react);
    }
  }
}
{
  const h=open(true,{uncannyDodgeVisibility:true});
  assert.equal(h.session.startNative(h.spec),false);
  assert.match(h.session.assessment().executionFaults[0].reason,/unbound battle option/);
}
{
  const h=open(true),defender=h.day.party[0],attacker=C.enemy(h.day,'Orog'),hit={day:h.day,defender,attacker};
  const sight=ordinaryArenaSight('test:bounded-lit-pair',q=>q===hit);
  assert.equal(sight.canSeeAttacker(hit),true);
  for(const key of ['blinded','visionBlocked']){
    defender[key]=true;assert.equal(sight.canSeeAttacker(hit),undefined);delete defender[key];
  }
  attacker.invisible=true;assert.equal(sight.canSeeAttacker(hit),undefined);delete attacker.invisible;
  defender.con='Web';assert.equal(sight.canSeeAttacker(hit),undefined);defender.con=null;
  assert.equal(sight.canSeeAttacker({...hit}),undefined,'uncertified pair stays unknown');
}
console.log('Live reaction bridge: actual hit pair, authority-only sight, unknown stops before damage, and no controller sight override.');

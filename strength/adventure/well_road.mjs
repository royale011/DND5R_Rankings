import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
const [folder,requests]=process.argv.slice(2);
const load=k=>import(pathToFileURL(resolve(folder,'adventure',k+'.mjs')));
const {openAmbush,playAmbush}=await load('ambush'),{during}=await load('field_picker');
const {begin,receipt}=await load('well_dice');
const ids=['wizard','cleric','warlock','rogue'];
function observe(q){
 const {seed,level}=q;begin(seed,'event');
 const t=openAmbush({seed,level,policy:'parley',deal:q,returnMode:'adaptive'});
 const state=playAmbush(t,{finish:false,returnGuide:true});
 assert.deepEqual(state.coverage.executionFaults,[]);
 const tape=t.session.audit();
 const before=tape.findLast(e=>e.type==='native-step');
 const first=ids.map(id=>[before.after[id].state.hp,!!before.after[id].state.dead,before.after[id].state.slots]);
 let room='';
 const defeats=[],supported=[],zero=[];
 for(const e of tape){
   const v=e.detail;
   if(!v)continue;
   if(v.action==='encounter-start')room=v.room;
   if(v.range===0&&v.target&&ids.includes(e.actorId))zero.push([room,e.actorId,v.target,v.action]);
   if(room!=='road'||!v.target?.startsWith('road-goblin-')||!ids.includes(e.actorId))continue;
   assert.ok(e.payment?.paid);
   const direct=['Rapier','Ref Dagger'].includes(v.action);
   if(direct)assert.ok(v.range<=5+1e-8);
   if(direct)supported.push([e.at,e.actorId,v.action,v.target,!!v.hit]);
   if(v.damage&&v.damage.hpBefore>0&&v.damage.hpAfter===0){
     assert.ok(v.damage.amount>=v.damage.hpBefore&&v.damage.target===v.target);
     defeats.push([e.at,e.actorId,v.action,v.target,v.range,v.damage.hpBefore,v.damage.amount,direct]);
   }
 }
 const road=state.battle.enemies.filter(e=>e.id.startsWith('road-goblin-'));
 const killed=road.filter(e=>!e.alive&&e.zone!=='h6').map(e=>e.id);
 assert.equal(road.length,4);
 // A fugitive that died later in H6 is not a roadside captive.
 assert.deepEqual(killed.sort(),defeats.map(d=>d[3]).sort());
 return {q,first,start:state.at,zero,collisions:t.referee.registry.collisions(),won:!!state.battle.road.finished&&!state.battle.road.lost,defeats,supported,
   answered:!!tape.find(e=>e.detail?.action==='parley-unbound'),draws:receipt().length};
}
for(const q of JSON.parse(requests)){
 const {result}=during(q.seed,'1A',()=>observe(q));console.log(JSON.stringify(result));
}

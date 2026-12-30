// WDMM, level 23 room 7. This is an independently declared checkpoint,
// not evidence that a given group reached it with a fresh spell inventory.
import assert from "node:assert/strict";
import {readFileSync,writeFileSync,existsSync,renameSync} from 'node:fs';
import {gzipSync} from 'node:zlib';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const root=process.env.PHASE;
const read=p=>JSON.parse(readFileSync(p));
const forms=read(resolve(root,'forms.json')), base=resolve(process.env.LC,'bound',forms.edition);
const printed=read(resolve(process.env.W,'5etools-src/data/adventure/adventure-wdmm.json')).adventureData[0].data[23].entries[3].entries[8];
assert.equal(printed.name,'7. Teleportation Pillars');
assert.ok(printed.entries[5].includes('can use divination magic')&&printed.entries[6].includes('1 minute'));
const solution=printed.entries[6].match(/^Speaking ([A-Za-z]+)'s name/)[1];
assert.equal(solution,"Melair");
assert.ok(printed.entries[5].includes('"'+solution+',"'));
const {selections,control}=read(resolve(base,'packet.json'));
const line=read(resolve(base,'adventure/lineup.json'));
const load=n=>import(pathToFileURL(resolve(base,'adventure',n+'.mjs')));
const {openParty}=await load('party_source');
const {createInformationState,createInformationResolver}=await load('information');
const {Dice}=await load('native');
const {face}=await import(pathToFileURL(resolve(process.env.W,'strength/adventure/outpost_gate.mjs')));
const sub=process.env.LKEY,ref=line.picks.Ref[0][0];
const policies=["memory","informed-patron","unclear-patron","obscure-reply"];
const now=(m)=>[m.actor.di??false,m.actor.slots.slice(),m.io.snapshot().state.diLongRests??0];
function enroll(index,key,ownDelay,allyDelay){
  const [seed,hero,crew]=line.companions[index],picks=crew.with(hero,key);
  const time={value:0};
  const members=picks.map((pick,i)=>{
    const orig=pick===ref?control:selections[pick],id='seat'+i;
    const gap=i===hero?ownDelay:allyDelay;
    const history=orig.profile.cls==='Cleric'?{interventionHistory:{remainingLongRests:gap,evidence:'room 7 controlled history'}}:{};
    const pact=orig.warlockCunning?{cunningHistory:{usedSinceLastLongRest:false,sourceRef:orig.sourceId}}:{};
    return {id,pick,inventory:{read:()=>({revision:0,canSpeak:true,freeHand:true}),allows:(_,r)=>!r.materials.some(m=>m.minCp||m.consumed)},
      lastLongRestFinished:null,...history,...pact};
  });
  const party=openParty({members,clock:()=>time.value,dice:new Dice(seed),createInformationState,
      bindInformation:state=>createInformationResolver({state,adapters:{now:()=>time.value}})});
  return {actors:party.actors,time,picks,seed,hero};
}
function offer(m,route){
  const spell='Divination',r=m.sourceInventory.find(g=>g.resource===spell&&g.families?.includes(route));
  if(!r)return null;
  const req={actorId:m.id,claim:{spell,route,rank:4,grantId:r.grantId}};
  const before=m.io.snapshot();
  const [choice]=m.io.enumerate(req,before);
  if(!choice)return null;
  assert.equal(choice.cost.duration,6);
  assert.equal(choice.cost.cast.components.materials.length,0);
  assert.deepEqual(JSON.parse(r.grantId).slice(0,2),[m.id,m.selection]);
  return {m,req,route,token:{...choice,expectedVersion:before.version}};
}
// Rank only known feasible payments. A fifth-level-or-lower Cleric problem
// doesn't justify surrendering the next 2d4 uses to duplicate the same spell.
function choose(options,seed){
  for(const route of ["intervention","wish","wishArcanum","grand"]){
    const group=options.filter(o=>o.route===route).sort((a,b)=>a.m.id.localeCompare(b.m.id));
    if(group.length)return group[face(seed,group.length,"room7","first",route)-1];
  }
  return null;
}
function run(index,key,ownDelay,allyDelay){
  const {actors,time,picks,seed,hero}=enroll(index,key,ownDelay,allyDelay);
  const before=actors.map(now);
  const priest=actors.find(m=>m.identity==='Warlock');
  let patron=null;
  if(priest){
    const sel=selections[picks[actors.indexOf(priest)]];
    const feature=sel.classFeatures.find(f=>f.name==='Contact Patron');
    assert.ok(feature&&sel.profile.free.includes("Contact Other Plane")&&priest.actor.prepared.has("Contact Other Plane"));
    patron={owner:priest.id,rule:feature.sourceId,elapsed:60};
  }
  // Independent environmental branches share the same prefix. No branch
  // consults the result of a question before deciding whether to ask it.
  const options=[];
  for(const m of actors){
    for(const route of ["intervention","wish","wishArcanum","grand"]){
      const v=offer(m,route);if(v)options.push(v);
    }
  }
  const chosen=choose(options,seed);
  const legal=options.map(o=>[o.m.id,o.route]);
  assert.deepEqual(actors.map(now),before);
  // Four conscious characters have reached the circle. A single utterance
  // turns the pillars on. Each remaining character gets their own turn start.
  const release=answer=>{
    if(answer!==solution)return null;
    const trigger=6, atCircle=new Set(actors.map(a=>a.id)),arrivals=[];
    assert.ok(actors[0].io.snapshot().state.inventory.canSpeak);
    for(const [i,m]of actors.entries()){
      assert.ok(m.actor.hp>0&&!m.actor.dead&&!m.actor.incapacitated&&atCircle.delete(m.id));
      arrivals.push([m.id,trigger+(i+1)*6]);
    }
    assert.equal(atCircle.size,0);
    assert.equal(new Set(arrivals.map(v=>v[0])).size,4);
    assert.ok(arrivals.at(-1)[1]-trigger<=60);
    return {reply:answer,spoke:trigger,arrivals};
  };
  const byMemory=release(solution);
  const branches=[{case:'memory',time:30,opening:byMemory,payment:null,patronUsed:false}];
  if(patron){
    time.value+=60;
    assert.equal(priest.actor.con,'');
    assert.ok(!priest.actor.used.has('contact-patron'));
    priest.actor.used.add('contact-patron');
    assert.deepEqual(actors.map(now),before);
    branches.push({case:'informed-patron',time:time.value+30,opening:byMemory,payment:null,patronUsed:true});
  }

  let bill=null;
  if(chosen){
    const {m,req,token,route}=chosen;
    assert.ok(m.io.commit(req,token));time.value+=6;
    assert.equal(m.io.commit(req,token),false);
    const idx=actors.indexOf(m);
    const checked=actors.map(now);
    assert.equal(route==='grand',false);
    if(route==='intervention'){
      assert.ok(before[idx][0]&&!checked[idx][0]&&checked[idx][2]===1);
      assert.deepEqual(before[idx][1],checked[idx][1]);
    }else if(route==='wish'){
      assert.equal(before[idx][1][8],checked[idx][1][8]+1);
      assert.ok(m.actor.prepared.has("Wish"));
    }
    for(const [j,w]of checked.entries())if(j!==idx)assert.deepEqual(w,before[j]);
    bill=[m.id,route,req.claim.grantId];
  }
  const after=actors.map(now);
  for(const label of policies.slice(patron?2:1)){
    const opening=release(chosen&&label!=='obscure-reply'?solution:null);
    branches.push({case:label,time:time.value+(opening?30:0),payment:bill,patronUsed:!!patron,opening});
  }
  return {index,picks,seed,hero,ownDelay,allyDelay,patron,legal,before,after,branches};
}
const [tag,start,end]=process.argv.slice(2);
const identity=Object.entries(forms.groups).flatMap(([name,rows])=>rows.map(row=>[name,row.id,row.old.ordinary.key,row.weight]));
identity.push(["Ref","Ref",ref,"1"]);
for(let j=+start;j<+end;j++){
 const file=resolve(root,tag,j+'.gz');if(existsSync(file))continue;
 const results=[];
 const ally=forms.companions[j][3].length>0;
 for(const [name,id,key,w]of identity){
   for(const by of (ally?[0,1]:[null])){
     for(const self of name==='Ref'?[null]:[0,1]){
       try{
       const row=run(j,key,self,by);
       assert.equal(row.picks[row.hero],key);
       results.push({name,id,w,...row});
       }catch(e){console.error("failure",j,key,self,by);throw e}
     }
   }
 }
 writeFileSync(file+'.part',gzipSync(JSON.stringify(results)));renameSync(file+'.part',file);
 if(j%10===0)console.log(j,results.length);
}

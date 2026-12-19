// GM-controlled inputs on enrolled actors, not alternate character sheets.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const dir=process.argv[2], read=p=>JSON.parse(fs.readFileSync(path.join(dir,p))),
  load=p=>import(pathToFileURL(path.join(dir,p))), adv=n=>load('adventure/'+n+'.mjs');
const packet=read('packet.json'),trial=path.dirname(packet.nativePath),native=n=>load(`${trial}/${n}.mjs`);
const {Actor,Day,Dice}=await adv('native-battle'),{openPartyBattle}=await adv('party_battle');
const {dexHalf}=await native('routes'),{healAmount}=await native('healing'),{barbsTest}=await native('barbs');
const {createCastingInventory}=await adv('casting_inventory');
const ids=['Wizard','Cleric','Warlock','Rogue'],sourceRef='GM:life-test-empty-room';
function openTrial(){
 let h;
 const inventory=createCastingInventory({actors:ids.map(id=>({id,hands:2,canSpeak:true,sourceRef})),items:[],
   clock:()=>h?.session.now??0,locate:()=>'room',withinReach:()=>true,accepts:()=>true});
 h=openPartyBattle({members:ids.map(id=>({id,zone:'room',pick:`${id}:19:0:0:0:0`,lastLongRestFinished:null,inventory:inventory.forActor(id)})),
   seed:1,scene:{zones:[{id:'room',sourceRef}],geometry:{sense:()=>[]}}});
 inventory.bindSession(h.session);
 assert(h.day instanceof Day);assert.equal(packet.edition,'adventure-party-battle-life-v1');assert.equal(packet.rankEligible,false);
 for(const [i,m] of h.party.actors.entries()){
   assert(m.actor instanceof Actor);assert.equal(h.day.party[i],m.actor);assert(h.session.ownsActorIO(m.id,m.io));
 }
 return h;
}
const life=a=>[a.hp,a.temp,a.stable,a.successes,a.failures,a.dead];
const h=openTrial(),{day}=h,a=day.party[3],d=day.rd[3],io=h.party.actors[3].io;
const gm=(temp=0,hp=0)=>Object.assign(a,{hp,temp,dead:false,failures:0,successes:0,stable:hp===0,prone:hp===0,barrierPool:0,incapacitated:false});
function check(hp,temp,stable,successes,failures,dead=false){const expected=[hp,temp,stable,successes,failures,dead];assert.deepEqual(life(a),expected);
 assert.deepEqual(life(io.snapshot().state),expected);}
assert.equal(a.p.hp,155);gm();assert.equal(day.r.x,1364076727);
const raw=day.r.sum(10,8),post=day.r.x;assert.equal(raw,44);assert.equal(post,2555418635);
let calls=0;const save=(mod,edge)=>{calls++;return barbsTest(a,day.r,20,mod,edge);};
const applied=dexHalf(day,a,raw,save);assert.equal(applied,44);a.hit(applied,d);check(0,0,false,0,1);assert.equal(calls,0);assert.equal(day.r.x,post);
// Same post-damage die stream: success, Evasion only for an able Rogue.
for(const incap of [false,true]){gm(0,155);a.incapacitated=incap;day.r.x=post;
 assert.equal(dexHalf(day,a,44,save),incap?22:0);assert.equal(day.r.x,3781560771);}
assert.equal(calls,2);
for(const temp of [0,9]){gm(temp);const x=d.x,version=io.snapshot().version;
 a.hit(6,d);check(0,Math.max(0,temp-6),false,0,1);assert.notEqual(io.snapshot().version,version);
 a.hit(6,d);check(0,0,false,0,2);assert.equal(d.x,x);}
gm(9);a.hit(0,d,false,{critical:true});check(0,9,true,0,0);
// GM binding of native barrier state, not a claim this Rogue cast a barrier.
a.barrierPool=9;a.hit(1,d);check(0,9,true,0,0);a.hit(6,d);check(0,6,false,0,1);assert.equal(a.barrierPool,6);
a.hit(3,d,true,{critical:true});check(0,3,false,0,3,true);a.hit(2,d);check(0,3,false,0,3,true);assert.equal(healAmount(a,4),0);
for(const n of [154,155]){gm(160);a.hit(n,d);check(0,160-n,false,0,1,n===155);}
for(const n of [12,166,167]){gm(7,5);a.hit(n,d,false,{critical:true});check(0,0,false,0,0,n===167);}
gm(9);a.hit(6,d,false,{critical:true});check(0,3,false,0,2);assert.equal(healAmount(a,7),7);check(7,3,false,0,0);
const healed=d.x;a.deathSave(d);assert.equal(d.x,healed);a.hit(10,d);check(0,0,false,0,0);
// Controlled prior successes, and align a REAL Day die to an ordinary success.
// No injected face/result or substitute deathSave. Stabilization resets BOTH counters.
a.successes=2;a.hit(1,d);check(0,0,false,2,1);
const peek=new Dice(1);function nextFace(){peek.x=d.x;return peek.die(20);}
while(nextFace()<10||nextFace()===20)d.die(20);
a.deathSave(d);check(0,0,true,0,0);const skipped=d.x;a.deathSave(d);assert.equal(d.x,skipped);
a.hit(1,d);check(0,0,false,0,1);const face=nextFace();a.deathSave(d);assert.equal(d.x,peek.x);
if(face===20)check(1,0,false,0,0);else if(face>=10)check(0,0,false,1,1);else check(0,0,false,0,face===1?3:2,face===1);

// Separate fresh seed-1 lifetime. No replay, alignment, injected roll,
// prescribed victim or direct critical argument anywhere in this encounter.
function initiativeWitness({day,session}){
 const rogue=day.party[3],die=day.rd[3],m=day.w.monsters.Orog,rounds=18;
 const attackRef='5etools-src/data/bestiary/bestiary-mm.json#/monster/300/action/1';
 assert.deepEqual([m.source,m.attack,m.hit,m.swings,m.dice],['MM','Greataxe',6,2,[[1,12,4]]]);
 // GM: already stable Rogue; incapacitated PCs so they do not dispatch
 // attacks/healing. The native Orog still chooses its own living target.
 Object.assign(rogue,{hp:0,prone:true,stable:true});
 for(const pc of day.party)pc.incapacitated=true;
 const arena={sourceRef,testRefs:['tests/adventure_life.mjs'],turnOffset:e=>e.ordinal+1,
   certify:({positions,options})=>options.reach===5&&positions.every(p=>p.at==='room')};
 const restore=[],rolls=[],ownerDice=[],turns=[];let critical,injury;
 // Observe actual input and output by delegating exactly once. Restore the
 // instance methods even on failure. Neither method issues any second hit.
 function watch(obj,key,body){assert(!Object.hasOwn(obj,key));const original=obj[key];
  obj[key]=function(...args){assert.equal(this,obj);return body(args,()=>Reflect.apply(original,this,args));};
  restore.push(()=>{delete obj[key];});}
 try{
  watch(day.r,'die',([s],run)=>{const x=day.r.x,n=run();rolls.push({s,n,x,next:day.r.x});return n;});
  watch(die,'die',([s],run)=>{const n=run();ownerDice.push({s,n});return n;});
  watch(rogue,'deathSave',([dice],run)=>{assert.equal(dice,die);const x=die.x,k=ownerDice.length,before=life(rogue);const result=run();
   turns.push({at:session.now,x,next:die.x,before,after:life(rogue),rolls:ownerDice.slice(k)});return result;});
  for(const [i,pc] of day.party.entries())watch(pc,'hit',([amount,dice,,meta],run)=>{
   const hp=pc.hp,result=run();
   if(meta?.critical&&!critical){assert.equal(day.currentAttacker.m.name,m.name);assert.equal(dice,day.rd[i]);
    const tail=rolls.slice(-3);assert.deepEqual(tail.map(r=>r.s),[20,12,12]);assert.equal(tail[0].n,20);
    assert(tail.every((r,j)=>r.x!==r.next&&(!j||tail[j-1].next===r.x)));
    assert.equal(amount,tail[1].n+tail[2].n+4);assert(hp>0);assert.equal(pc.hp,Math.max(0,hp-amount));
    critical={at:session.now,target:ids[i],attackRef,attack:m.attack,rolls:tail,amount,hp,after:pc.hp,metadata:{...meta}};
   }return result;});
  assert(session.startNative({zone:'room',names:['Orog'],options:{reach:5,rounds},arena}),JSON.stringify(session.assessment().executionFaults));
  for(let t=0;t<=6*rounds;t++){
   session.advanceTo(t);assert.deepEqual(session.assessment().executionFaults,[]);
   if(!injury&&turns.length===1){assert.deepEqual(life(rogue),[0,0,true,0,0,false]);const x=die.x;
    rogue.hit(1,die);injury={at:t,x,amount:1};}
   if(injury&&turns.length===1){assert.equal(die.x,injury.x);assert.deepEqual(life(rogue),[0,0,false,0,1,false]);}
   if(turns.length>=2&&critical)break;
  }
  assert(critical,'no actual critical hit within the observation bound');
  const [skip,resume]=turns;assert.deepEqual(skip.before,skip.after);assert.deepEqual(skip.rolls,[]);assert.equal(skip.x,skip.next);
  assert.equal(resume.at,skip.at+6);assert.equal(resume.x,injury.x);assert.notEqual(resume.next,resume.x);
  assert.deepEqual(resume.before,[0,0,false,0,1,false]);assert.equal(resume.rolls.length,1);assert.equal(resume.rolls[0].s,20);
  const n=resume.rolls[0].n;assert.deepEqual(resume.after,n===20?[1,0,false,0,0,false]:
   [0,0,false,Number(n>=10),n>=10?1:n===1?3:2,n===1]);
  const steps=session.audit().filter(e=>e.type==='native-step'&&e.boundary.kind==='turn');
  for(const [i,turn] of [skip,resume].entries()){
   const step=steps.find(e=>e.at===turn.at&&e.boundary.index===3&&e.boundary.round===i+1);assert(step);
   for(const k of ['before','after'])assert.deepEqual(life(step[k].Rogue.state),turn[k]);
  }
  const attackStep=steps.find(e=>e.at===critical.at&&e.boundary.index===16);assert(attackStep);
  critical.round=attackStep.boundary.round;
  return {critical,injury,ownTurns:[skip,resume]};
 }finally{for(const undo of restore.reverse())undo();}
}
console.log(JSON.stringify({address:path.basename(dir),parent:packet.partyBattleEdition,raw,applied,post,deathSaveFace:face,
 source:h.party.actors[3].selection,...initiativeWitness(openTrial()),modules:read(packet.lifeRules).changedModules}));

import assert from "node:assert/strict";
import test from "node:test";
import { advance, observe, target, method, destination, post, panel } from "../strength/adventure/cordon_air.mjs";
import { pursuit } from "../strength/adventure/cordon_turns.mjs";

test("a flight stops at the observed lane before approaching an open panel",()=>{
  assert.deepEqual(advance("square",0,post),{start:0,place:7,cost:35});
  assert.deepEqual(advance("alternating",0,post),{start:0,place:7,cost:40});
  assert.equal(advance("square",post,panel).place,15);
  assert.equal(advance("alternating",post,panel).place,14);
  assert.equal(advance("square",15,panel).cost,5);
  assert.equal(advance("alternating",14,panel).cost,10);
  assert.throws(()=>advance("diagonal",0,post));
});
test("no view through the hidden panel, down the stairs or into the workshop",()=>{
 for(const mode of ["square","alternating"]){
   assert.equal(observe(post,"11c","rogue",true,mode),null);
   assert.equal(observe(15,"11c","rogue",true,mode),null);
   assert.equal(observe(panel,"11c","rogue",false,mode),null);
   assert.equal(observe(panel,"11c","rogue",true,mode),10);
   assert.equal(observe(post,"11a","wizard",true,mode),10);
   assert.equal(observe(post,"13","wizard",true,mode),null);
   assert.equal(observe(panel,"11a","wizard",true,mode),null);
 }
});
test("the party must supply a cue before a chase follows the scout",()=>{
 assert.equal(destination({plan:"search",place:15,room:"hidden"}),15);
 assert.equal(destination({plan:"search",place:15,room:"open"}),panel);
 assert.equal(destination({plan:"search",place:15,room:"open",seenLeaving:true}),post);
 assert.equal(destination({plan:"guard",place:post,room:"open"}),post);
});
test("target selection uses public states only",()=>{
 const front={id:"rogue",feet:10,standing:true,knownCaster:false,bloodied:true};
 const caster={...front,id:"warlock",feet:15,knownCaster:true,bloodied:false};
 assert.equal(target([front,caster]).id,"warlock");
 assert.equal(target([front,{...caster,standing:false}]).id,"rogue");
 assert.equal(target([{...front,standing:false}]),undefined);
 const q={room:"11a",flames:1,crowd:2,charges:3};
 assert.equal(method(q),"Fireball");
 assert.equal(method({...q,room:"11c"}),"Magic Missile");
 assert.equal(method({...q,flames:0,ward:true}),"Fire Ray");
 assert.equal(method({...q,rays:true}),"Fire Ray");
});

function fixture(plan="search", version="spells",cancel=false){
 const ids=["wizard","cleric","warlock","rogue"];
 const people=Object.fromEntries(ids.map(k=>[k,{hp:1000,temp:0,dead:false,react:true,con:"",slotTurn:false,p:{hp:1000,dc:30,save:[0,0]}}]));
 const sites={wizard:"13",cleric:"13",warlock:"13",rogue:"11c"};
 const actor=k=>people[k];
 const ward={up:()=>false,cast:()=>0,ac:()=>10,
  interrupt:k=>{if(!cancel||!people[k].react)return 0;people[k].react=false;return 3}};
 const support={evasive:()=>false,hit:(k,d)=>{people[k].hp=Math.max(0,people[k].hp-d)}};
 const air=pursuit({seed:44,grid:"square",plan,version,flames:[0,0,0,0,0,0,1]},
 {actor,able:k=>!!people[k].hp,site:k=>sites[k],ward,support,drop:()=>{},open:()=>true});
 return {air,people,sites};
}
test("three paid turns to the aperture, no free volley or extra turn",()=>{
 const {air}=fixture();
 assert.throws(()=>air.round(0));
 assert.deepEqual(air.round(1).seen,[]);
 assert.deepEqual(air.round(2).moves,[]);
 let step=air.round(3);
 assert.deepEqual(step.seen,["rogue"]);
 assert.equal(step.moves.length,7);
 assert.ok(air.read().slots.every(s=>s[0]===2));
 assert.throws(()=>air.round(3));
});
test("no bridge across the two rooms and no repeated third slot",()=>{
 const {air,sites}=fixture("guard");
 assert.equal(air.round(1).moves.length,0);
 sites.wizard=sites.cleric="11a";
 const b=air.round(2);
 assert.deepEqual(b.seen,["wizard","cleric"]);
 assert.deepEqual(b.moves.filter(k=>k.spell==="Fireball").map(k=>k.i),[6]);
 assert.ok(!air.round(3).moves.some(k=>k.spell==="Fireball"));
 assert.ok(air.read().slots.every(s=>s[2]===0));
});
test("a cancelled cast consumes the action, not the slot",()=>{
 const {air,sites}=fixture("guard","spells",true);
 sites.wizard="11a";
 const b=air.round(1);
 assert.equal(b.moves.length,7);
 assert.deepEqual(b.moves[0].hit,[]);
 assert.equal(b.moves[0].cancelled,true);
 assert.equal(air.read().slots[0][0],3);
 assert.equal(air.read().slots[1][0],2);
});
test("shared dart totals on standing targets; no extra Rogue reaction",()=>{
 const a=fixture("guard"),b=fixture("guard","darts"),c=fixture("guard","rays");
 for(const x of [a,b,c])x.sites.rogue="11a";
 assert.deepEqual(a.air.round(1).after,b.air.round(1).after);
 assert.equal(c.air.round(1).moves.flatMap(x=>x.react).filter(x=>x[1]==="Uncanny Dodge").length,1);
});

import test from "node:test";
import assert from "node:assert/strict";
import * as t from "../strength/function/career_turn.mjs";

const creature = () => ({m:{type:"dragon",hp:70},hp:60});
const object = {m:{type:"object",hp:80},hp:50};
const bow = {name:"Longbow"};
function fighter(n) {
  const p={level:20,pb:6,short:"Battle Master",named:{
    class_levels:{Fighter:n,Ranger:20-n},subclass:{Fighter:"Battle Master",Ranger:"Hunter"},
    prey:"Colossus Slayer",features:["Great Weapon Master"]}};
  const a={p,wind:1,maneuver:5,hp:10};
  t.begin(a);
  return a;
}

test("a multiclass character pays by class and only once per real turn",()=>{
  assert.equal(t.canUseMind(fighter(1)),false);
  assert.equal(t.canUseMind(fighter(2)),true);
  assert.equal(t.maneuver(fighter(9)),8);
  assert.equal(t.maneuver(fighter(10)),10);
  const a=fighter(17);
  assert.equal(t.maneuver(a),8);
  assert.equal(a.maneuver,5);
  assert.equal(t.maneuver(a),10);
  assert.equal(a.maneuver,4);
  t.begin(a);
  assert.equal(t.maneuver(a),8);
  const b=fighter(18);
  assert.equal(t.maneuver(b),8);
  assert.equal(t.maneuver(b),12);
});

test("the Ranger is not level 20 and the secondary subclass still has its chosen prey",()=>{
  const a=fighter(17), e=creature();
  a.mark=e;a.con="Hunter's Mark";
  assert.equal(t.markedDie(a,e),6);
  assert.equal(t.markedDie(a,creature()),0);
  assert.equal(t.slayer(a,object,bow),false);
  assert.equal(t.slayer(a,{...e,hp:70},bow),false);
  assert.equal(t.slayer(a,e,bow),true);
  assert.equal(t.slayer(a,e,bow),false);
  t.begin(a);
  assert.equal(t.slayer(a,e,bow),true);
  a.p.named.prey="Horde Breaker";
  t.begin(a);
  assert.equal(t.slayer(a,e,bow),false);
  a.mark=object;
  assert.equal(t.markedDie(a,object),0);
  assert.equal(t.markedDie({p:{cls:'Ranger',level:20},con:a.con,mark:e},e),10);
});

test("an Attack action via Surge counts, an object or separate cantrip attack does not",()=>{
  const a=fighter(14), m=creature().m;
  for(const extra of [false,true,'haste'])assert.equal(t.heavy(a.p,bow,m,extra),6);
  for(const extra of ['trueStrike','single','nick'])assert.equal(t.heavy(a.p,bow,m,extra),0);
  assert.equal(t.heavy(a.p,bow,object.m,false),0);
});

test("Studied Attacks is target-specific through the next turn, even across a Surge",()=>{
  for(const n of [12,13]){
    const a=fighter(n),e=creature();
    t.miss(a,e);t.miss(a,object);
    assert.equal(t.studied(a,object),false);
    assert.equal(t.studied(a,creature()),false);
    assert.equal(t.studied(a,e),n===13);
    assert.equal(t.studied(a,e),false);
    t.miss(a,e);t.begin(a);
    assert.equal(t.studied(a,e),n===13);
    t.miss(a,e);t.begin(a);t.begin(a);
    assert.equal(t.studied(a,e),false);
  }
});

test("sneak dice use Rogue levels, one hit and an eligible weapon",()=>{
  const a={p:{level:20,named:{class_levels:{Rogue:4,Artificer:16}}}}, e=creature();
  assert.equal(t.sneak(a,e,{name:"Greatsword"},true,1),0);
  assert.equal(t.sneak(a,e,bow,true,-1),0);
  assert.equal(t.sneak(a,object,bow,true,1),0);
  assert.equal(t.sneak(a,e,bow,false,0),0);
  assert.equal(t.sneak(a,e,bow,true,0),2);
  assert.equal(t.sneak(a,creature(),bow,true,1),0);
  t.begin(a);
  assert.equal(t.sneak(a,e,bow,false,1),2);
});

test("the Nick attack uses the second paid blade and cannot recur on extra attacks",()=>{
  const a=fighter(20),sword={name:'Shortsword'};
  a.p.named.style='Two-Weapon Fighting';
  assert.equal(t.closeIfPossible(a,false),true);
  assert.equal(t.nick(a,sword,false),false);
  a.p.named.offhand={name:'Scimitar',mastery:'Nick'};
  assert.equal(t.nick(a,sword,false),true);
  assert.equal(t.nick(a,sword,true),false);
  assert.equal(t.nick(a,sword,false),false);
});

test("arrows are consumed even on misses, recovery is conditional and rounds down per fight",()=>{
  const a=fighter(17);a.arrows=5;
  const day={party:[a],hours:0,w:{},tick(){this.ticks=(this.ticks??0)+1}};
  for(let i=0;i<5;i++)assert.ok(t.arrow(a,bow));
  assert.equal(t.arrow(a,bow),false);
  t.retrieve(day,[[0,5]],true,false);
  assert.equal(a.arrows,0);
  a.p.named.recoverArrows=true;
  t.retrieve(day,[[0,5]],false,false);
  t.retrieve(day,[[0,5]],true,true);
  assert.equal(a.arrows,0);
  t.retrieve(day,[[0,5]],true,false);
  assert.deepEqual([a.arrows,day.ticks,day.hours],[2,1,1/60]);
});

test("another creature's turn releases slot lock, not reactions or the physical action budget",()=>{
  const a=fighter(15);
  a.slotTurn=true;a.bonus=false;a.react=false;
  t.maneuver(a);
  t.initiative([a]);
  assert.equal(a.slotTurn,false);
  assert.equal(a.react,false);
  assert.equal(a.bonus,false);
  assert.equal(t.maneuver(a),8);
  assert.equal(t.maneuver(a),10);
  t.initiative([a],false);
  assert.equal(a.battleTurn,false);
  assert.equal(a.react,false);
});

import {shortWindow} from '../strength/adventure/bard_respite.mjs';
test('a prayer pays its full time and actual slot without an invented alarm or free re-preparation',()=>{
  const member=cls=>({p:{cls,stat:[0,0,2,0,1,4],level:11,hp:80,trackBard:cls==='Bard'},
    special:{},hp:cls==='Guide'?25:80,hd:2,prepared:new Set(['Prayer of Healing']),slots:[2,1],
    inspire:cls==='Bard'?1:0,con:'',turns:0,
    round(){this.turns++},can(){return this.slots[1]?['slot',2]:null},
    pay(n){assert.equal(n,'Prayer of Healing');this.slots[1]--;return true}});
  const day={w:{},hours:0,alarm:0,party:['Bard','Guard','Guide','Ref'].map(member),
    spent:0,tick(combat){assert.equal(combat,true);this.spent++}};
  class Dice{die(){return 3}}
  const services={Dice,healAmount(a,n){const before=a.hp;a.hp=Math.min(a.p.hp,before+n);return a.hp-before}};
  const caster=day.party[0];
  caster.con='Bless';shortWindow(day,'cost','ten',services);
  assert.equal(caster.turns,0);assert.equal(caster.con,'Bless');
  caster.con='';day.party[1].away=true;shortWindow(day,'cost','ten',services);
  assert.equal(caster.turns,0);
  day.party[1].away=false;
  assert.equal(shortWindow(day,'cost','ten',services),false);
  assert.deepEqual([day.alarm,day.spent,caster.turns,caster.slots[1],caster.inspire,day.party[2].hd],[0,100,100,0,4,1]);
  assert.equal(day.hours,1/6);
  caster.slots[1]++;caster.inspire=0;shortWindow(day,'cost','ten',services);
  assert.equal(caster.slots[1],1);
  assert.equal(day.spent,100);
});

import {tryAfterTools} from '../strength/adventure/lock_followup.mjs';
test('a failed tool check gives no free spell; it takes a new action and an identified lock',()=>{
  const a={hp:8,prepared:new Set(['Knock']),slots:[0,1],
    can(){return this.slots[1]?['slot',2]:null},pay(){this.slots[1]--;return true}};
  const day={party:[a],assigned(id){assert.equal(id,0)}};
  const door={id:'padlock',knownFailure:true,visible:true,mundane:true,locked:true,distance:60,noisePermitted:true};
  let actions=0,noise;
  const host={inspect:()=>({...door}),nextAction(){actions++;return true},
             unlockOne(id,e){assert.equal(id,'padlock');noise=e;return true}};
  for(const bad of [{distance:61},{visible:false},{noisePermitted:false},{knownFailure:false},{locked:false},{mundane:false}]){
    assert.equal(tryAfterTools(day,0,'test',{...host,inspect:()=>({...door,...bad})}),false);
  }
  assert.equal(actions,0);
  assert.equal(tryAfterTools(day,0,'test',{...host,nextAction:()=>false}),false);
  assert.equal(tryAfterTools(day,0,'test',{...host,nextAction(){a.away=true;return true}}),false);
  a.away=false;
  assert.equal(a.slots[1],1);
  assert.equal(tryAfterTools(day,0,'test',host),true);
  assert.equal(actions,1);
  assert.deepEqual(noise,{caster:0,slot:2,soundFrom:'padlock',feet:300});
  assert.equal(tryAfterTools(day,0,'test',host),false);
});

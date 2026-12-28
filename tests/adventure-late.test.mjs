import assert from 'node:assert/strict';
import {test} from 'node:test';
import {locked,fixedNPC} from '../tools/adventure_late/freeze_guard.mjs';
test('externally frozen wrapping, descriptors and a mutable set do not authorize reuse',()=>{
 const v={n:0},real=Object.freeze({child:Object.freeze({n:0}),slots:Object.freeze([2,0])});
 assert.ok(locked(real));
 assert.equal(locked(Object.freeze({child:v})),false);
 assert.equal(locked(Object.freeze({a:Object.freeze(new Set([1]))})),false);
 const lazy=Object.freeze(Object.defineProperty({},'t',{enumerable:true,get:()=>{throw Error('unexpected read')}}));
 assert.equal(locked(lazy),false);
});
test('new HP, death, incapacitation, speed and a new citation require a new NPC observation',()=>{
 let title='source a';
 const state={rev:0,hp:5,maxHp:5,dead:false,stable:false,failures:0,successes:0,incapacitated:false,speed:30};
 const source=()=>title;
 const reference=()=>({
  version:JSON.stringify([state.rev,state.hp,state.dead,state.stable,state.failures,state.successes,state.incapacitated]),
  state:{hp:state.hp,maxHp:state.maxHp,dead:state.dead,incapacitated:state.hp<=0||state.dead||state.incapacitated,speed:state.speed,sourceRef:title}});
 const take=fixedNPC(state,source,reference);
 const first=take();
 assert.equal(take(),first);
 const updates=[{speed:15},{maxHp:9},{hp:0},{failures:1},{successes:2},{stable:true},{dead:true},{rev:1},{incapacitated:true}];
 for(const change of updates){
  const old=take();Object.assign(state,change);
  const value=take();assert.notEqual(value,old);assert.ok(locked(value));assert.deepEqual(value,reference());
 }
 const previous=take();title='source b';
 assert.notEqual(take(),previous);
 assert.equal(first.state.speed,30);
});

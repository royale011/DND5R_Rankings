import assert from 'node:assert/strict';
import {layout,staffReach,steps,rebuke,newTurn,vileTeleport} from './finale.mjs';
import {Dice} from './actors.mjs';
function fixture(cls,speed,haste=false){
  const p={cls,level:20,speed,hp:100,save:Array(6).fill(0)};
  const party=Array.from({length:4},()=>({p,hp:100,bonus:true,storyHaste:haste,can:()=>null,
    hit(n){this.hp=Math.max(0,this.hp-n);}}));
  return {day:{party,r:new Dice(23416),rd:party.map((_,i)=>new Dice(61871+i))},e:{m:{hp:272},hp:100,board:layout(0,2,true)}};
}
const plain=fixture('Fighter',30),b=plain.e.board;
newTurn(plain.day,plain.e,0);
assert(staffReach(plain.day,plain.e,0)&&steps(b,0)===5);
rebuke(plain.e,0);
assert(!staffReach(plain.day,plain.e,0),'a normal weapon has no ranged staff swing');
newTurn(plain.day,plain.e,0);assert(staffReach(plain.day,plain.e,0));
const fast=fixture('Monk',60);
newTurn(fast.day,fast.e,0);assert(staffReach(fast.day,fast.e,0));rebuke(fast.e,0);
assert(staffReach(fast.day,fast.e,0));
const empty=fixture('Wizard',30);empty.e.board.x=120;empty.e.board.pos.fill(0);
vileTeleport(empty.day,empty.e,[0,1,2,3]);assert.equal(empty.e.hp,100);
empty.e.board.pos[0]=100;
vileTeleport(empty.day,empty.e,[0,1,2,3]);assert.equal(empty.e.hp,180);
assert(empty.day.party[0].hp<100);
console.log('Staff reach, reaction movement, a fresh turn and healing on actual psychic damage verified.');

import {test} from 'node:test';
import assert from 'node:assert/strict';
import {envelope,trail,traverse,mouths} from '../strength/adventure/continuity_field.mjs';
import {tape} from '../strength/adventure/continuity_tape.mjs';
import {capacity,promote} from '../strength/adventure/continuity_upgrade.mjs';
import {grid} from '../strength/adventure/grid_geometry.mjs';

test('same maximum growth never recovers an expended use',()=>{
  assert.equal(capacity(2,3,4),3);
  assert.equal(capacity(116,146,154),124);
  assert.throws(()=>capacity(4,3,4));
  assert.throws(()=>capacity(2,3,1));
  assert.throws(()=>promote({completed:false},'wounds',{},{}));
});

test('one extra die on a saving throw or attack cannot displace damage or another member',()=>{
  const a=tape(82541002),b=tape(82541002);
  for(const x of [a,b])x.turn=2;
  a.begin('attack','Rogue').die(20);
  b.begin('attack','Rogue').sum(2,20);
  assert.equal(a.sum(2,8),b.sum(2,8));
  b.begin('wind','Fighter').die(10);
  assert.equal(a.begin('missile','Wizard').die(4),b.begin('missile','Wizard').die(4));
  assert.throws(()=>tape(1).die(6));
});

test('initiative starts on the first exposed square under each ruler',()=>{
  const path=trail();
  for(const mode of ['square','alternating']){
    const {start,out,group}=envelope(mode),m=grid(mode);
    assert.equal(group.length,new Set(group).size);
    const gap=i=>Math.min(...mouths.map(p=>m.distance(path[i],p)));
    assert.ok(gap(start)<=30 && gap(start-1)>30);
    assert.ok([out,out+1,out+2,out+3].every(i=>gap(i)>5));
    assert.ok(path.every((_,i)=>gap(i)>0));
  }
});

test('same five eruption orders, no shared endpoint or early credit',()=>{
  const party=['Rogue','Wizard','Cleric','Fighter'].map((id,i)=>({
    id,speed:30,dex:[5,3,2,5][i],save:[11,3,2,5][i],take:()=>true
  }));
  let unseen=0;
  for(const mode of ['square','alternating'])for(let phase=0;phase<5;phase++){
    const q={mode,phase,seed:82541001};
    const a=traverse({...q,dash:true,care:true},party);
    assert.ok(a.through&&!a.broken);
    for(const e of a.events)if(e[1]==='spring')assert.equal(new Set(e[3]).size,4);
    const b=traverse({...q,dash:false,care:false},party);
    if(b.broken){assert.equal(b.through,false);unseen++;}
  }
  assert.ok(unseen>0);
});

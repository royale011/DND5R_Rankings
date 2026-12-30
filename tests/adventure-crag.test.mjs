import {test} from 'node:test';
import assert from 'node:assert/strict';
import {offer,bargain,climb,cost,deployment,purse,route} from '../strength/adventure/crag_terms.mjs';
const visible={chief:true,hostage:true,seenLosses:2,standing:2,recovered:1,refused:true,mode:'evidence'};
test('a declined truce alone does not close another offer',()=>{
  assert.ok(offer(visible));
  assert.ok(offer({...visible,refused:false}));
  for(const name of ['hostage','chief'])assert.equal(offer({...visible,[name]:false,mode:'willing'}),false);
  for(const name of ['standing','seenLosses'])assert.equal(offer({...visible,[name]:1}),false);
  assert.equal(offer({...visible,mode:'none'}),false);
  assert.equal(offer({...visible,mode:'willing',standing:0}),false);
  assert.equal(offer({...visible,mode:'willing',standing:1}),true);
});
test('observed recovery and refusal affect only the announced gates',()=>{
  const x={...visible,mode:'strict',standing:3,recovered:2};
  assert.ok(!offer(x));assert.ok(offer({...x,refused:false}));
  assert.ok(offer({...x,seenLosses:3}));assert.ok(!offer({...x,seenLosses:3,recovered:1}));
  assert.throws(()=>offer({...x,mode:'auto'}));
});
test('no extra funds, future village reward or automatic intimidation',()=>{
  const goods={coins:3200,frog:true,stance:'firm',check:()=>assert.fail()};
  assert.equal(purse(goods.coins,goods.frog),7200);
  for(const [demand,coins,statue]of [[0,0,false],[2000,2000,false],[4000,0,true],[7200,3200,true]]){
    assert.deepEqual(bargain({...goods,demand}),{accepted:true,coins,statue,attempt:false});
  }
  assert.deepEqual(bargain({...goods,demand:10000}),{accepted:false,coins:0,statue:false,attempt:false});
  assert.throws(()=>purse(3201,true));
});
test('one negotiation for the actual inventory, with a separate hostile condition',()=>{
  for(const stance of ['hostile','hesitant']){
    let calls=0;
    const r=bargain({coins:3200,frog:true,demand:10000,stance,
      check:hostile=>{calls++;assert.equal(hostile,stance==='hostile');return {total:hostile?14:15}}});
    assert.equal(calls,1);assert.equal(r.accepted,stance!=='hostile');
    assert.equal(r.coins,r.accepted?3200:0);assert.equal(r.statue,r.accepted);
  }
});
test('climbing has three possible consequences',()=>{
  assert.deepEqual([5,6,9,10].map(climb),['fall','slow','slow','advance']);
});
test('distance depends on the mover and both gridded paths respect rock corners',()=>{
  assert.equal(cost('square',[0,0],[2,2]),10);assert.equal(cost('alternating',[0,0],[2,2]),15);
  assert.equal(cost('alternating',[1,1],[2,2],1),10);
  for(const mode of ['square','alternating']){
    const r=route([[0,0],[1,0],[1,1]],mode,[0,0],[1,1],[],10,0);
    assert.deepEqual(r.path,[[0,0],[1,0],[1,1]]);
    assert.equal(r.used,10);
  }
});
test('arrival requires a vacant landing and cannot pass through an enemy',()=>{
  const floor=[[0,0],[1,0],[2,0]],taken=floor.slice(0,2),[top,mid,end]=floor;
  const enter=(enemies,extend=true)=>deployment(floor,'square',top,end,taken,enemies,extend);
  assert.equal(enter([],false),null);
  assert.deepEqual(enter([]),{path:floor,used:10});
  assert.equal(enter([mid]),null);
  assert.equal(enter([top]),null);
  assert.equal(enter([[0,1]]),null);
});

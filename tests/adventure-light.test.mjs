import {test} from 'node:test';
import assert from 'node:assert/strict';
import {coverReader,byTarget} from '../strength/adventure/road_cover.mjs';

const actor = x => ({xy:[x,0,0],surface:0,width:5,height:6,bodyWidth:3,size:'M',actor:{prone:false}});
test('Only a matching ray can reuse cover. Positions are copied, not held by reference.',()=>{
  const [a,b,c]=[0,10,5].map(actor);
  let calls=0;
  const take=coverReader((from,to,pieces)=>{
    calls++;
    return {total:from===a && to===b && pieces.includes(c) && c.xy[0]===5 && !c.actor.prone};
  });
  const read=()=>take([a,b,c]);
  assert.equal(read()(a,b),true);
  assert.equal(read()(a,b),true);
  assert.equal(calls,1);
  assert.equal(read()(b,a),false);
  assert.equal(calls,2);
  c.actor.prone=true;
  assert.equal(read()(a,b),false);
  c.actor.prone=false;
  c.xy[0]=6;
  assert.equal(read()(a,b),false);
  c.xy[0]=5;
  assert.equal(read()(a,b),true);
  assert.equal(take([a,b])(a,b),false);
  assert.equal(read()(a,b),true);
  assert.equal(calls,7);
  for(const key of ['bodyWidth','height','surface','width','size']){
    c[key]=key==='size'?'L':c[key]+1;
    read()(a,b);
  }
  assert.equal(calls,12);
  read()(a,actor(10));
  read()(a,actor(10));
  assert.equal(calls,14);
});

test('Re-entering an observation reads current light even at a fixed position',()=>{
  const subject=actor(0);
  let turns=0,bright=true;
  const observe=()=>byTarget(()=>{turns++;return bright});
  const first=observe();
  assert.equal(first(subject),true);
  assert.equal(first(subject),true);
  bright=false;
  assert.equal(observe()(subject),false);
  assert.equal(turns,2);
});

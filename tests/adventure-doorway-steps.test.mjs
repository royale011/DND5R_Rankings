import {test} from 'node:test';
import assert from 'node:assert/strict';
import {doorwaySteps} from '../strength/adventure/doorway_steps.mjs';

test('Each half-foot PC endpoint follows adjacent zones including exact starts',()=>{
  const zone=x=>x<=20?'outside':x<90?'ramp':'fort';
  for(let i=0;i<=220;i++)for(let j=0;j<=220;j++){
    const start=i/2,end=j/2;
    let here=zone(start),last=start;
    const route=doorwaySteps(start,end);
    for(const [mark,from,to] of route){
      assert.equal(here,from);
      assert.ok(mark>=Math.min(start,end)&&mark<=Math.max(start,end));
      assert.ok((end-start)*(mark-last)>=0);
      assert.ok([20,90].includes(mark));
      assert.ok([from,to].includes('ramp')&&from!==to);
      here=to;last=mark;
    }
    assert.equal(here,zone(end));
    assert.equal(route.length,zone(start)===zone(end)?0:[zone(start),zone(end)].includes('ramp')?1:2);
    assert.deepEqual(route.slice().reverse().map(([p,a,b])=>[p,b,a]),doorwaySteps(end,start));
  }
  for(const x of [-1,111,NaN,null,'20'])assert.throws(()=>doorwaySteps(x,90));
});

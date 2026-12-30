import test from 'node:test';
import assert from 'node:assert/strict';
import {ring,lengths,circuit,order,travel} from '../strength/adventure/court_route.mjs';

test('Each sweep visits all twelve closed doors once, without reading the room key',()=>{
  for(const way of [true,false]){
    const seen=order(way);
    assert.equal(seen.length,12);
    assert.deepEqual(new Set(seen),new Set(Array.from({length:12},(_,i)=>'d'+i)));
    assert.deepEqual(order(way,'not-there'),seen);
    assert.equal(order(way,'d4')[0],'d4');
    assert.equal(circuit('south',way).length,13);
    assert.equal(seen.findIndex(v=>['d9','d6'].includes(v)),way?5:3);
  }
});
test('Every shortest journey stays on the unraised perimeter and has a paid return',()=>{
  const cost=path=>path.slice(1).reduce((sum,point,j)=>{
    const a=ring.indexOf(path[j]),b=ring.indexOf(point);
    assert.ok((a+1)%ring.length===b||(b+1)%ring.length===a);
    return sum+lengths[(a+1)%ring.length===b?a:b];
  },0);
  for(const a of ring)for(const b of ring){
    const route=travel(a,b);
    assert.equal(route[0],a);assert.equal(route.at(-1),b);
    assert.equal(cost(route),cost(travel(b,a)));
    assert.ok(2*cost(route)<=lengths.reduce((x,y)=>x+y,0));
  }
  assert.throws(()=>travel('north','secret'));
});

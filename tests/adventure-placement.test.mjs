import test from 'node:test';
import assert from 'node:assert/strict';
import { locate, approach, inspect, witness } from '../strength/adventure/placement_rule.mjs';

const cell = [150,110,0];
const observer = [170,85,5];
const plan = {canAct:true,sample:true,landmark:true,heap:true,remaining:25,distance:35,recent:0,peak:20,hp:50};
test('printed location wins, a named room alone cannot become a square', () => {
  assert.equal(locate({room:'B6',variant:[1,0,0]}).target, null);
  assert.deepEqual(locate({cell}),{source:'center',target:cell});
  const printed=[149,111,0];
  assert.deepEqual(locate({cell,printed,variant:[1,0,0]}),{source:'printed',target:printed});
  assert.throws(()=>locate({cell,variant:[2.5,1,0]}));
  assert.throws(()=>locate({cell:[100,NaN,0]}));
});
test('a policy cannot know the exact location or the next turn', () => {
  const forbidden = new Set(['position','variant','target','damage','next','score','initiative','roll']);
  assert.equal(approach(new Proxy(plan,{get(o,k){assert.ok(!forbidden.has(k));return o[k];}})), 'try');
  for (const k of ['heap','landmark','canAct','sample']) assert.equal(approach({...plan,[k]:false}), 'continue');
  assert.equal(approach({...plan,remaining:35}), 'continue');
  assert.equal(approach({...plan,recent:1}), 'exposed');
  assert.equal(approach({...plan,hp:20}), 'exposed');
});
test('differentiate light, sight, concealment and identification', () => {
  const points=[];
  const segment=(from,to)=>{points.push([from,to]);return from[0]>170 && from[1]>85 && to[0]>151;};
  const v={observer,location:locate({cell}),known:true,lit:true,concealed:false,segment};
  assert.deepEqual(inspect(v),{result:'obscured'});
  assert.equal(points.length,4);
  assert.ok(points.every(x=>x[1][0]===150 && x[1][1]===110));
  const location=locate({cell,variant:[2.4,2.4,0]});
  assert.deepEqual(inspect({...v,location}),{result:'identified',from:[172.5,87.5,5]});
  assert.equal(inspect({...v,location,known:false}).result,'unknown');
  assert.equal(inspect({...v,location,lit:false}).result,'obscured');
  assert.equal(inspect({...v,location,concealed:true}).result,'search');
  assert.equal(inspect({...v,location:locate({})}).result,'unresolved');
  assert.equal(witness(observer,null,segment),null);
});

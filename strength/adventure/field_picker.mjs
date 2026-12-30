// Scope one synchronous historical episode. Every selector gets the
// enemy, step and time, with no access to later events or the grade.
import assert from 'node:assert/strict';
import {chooseTarget} from './target_draw.mjs';

let current=null;
export function during(seed,room,fn){
  assert.equal(current,null);
  const rolls=new Map();
  current={seed,room,rolls};
  try{
    const result=fn();
    assert.ok(!result?.then,'synchronous episode required');
    return {result,rolls:[...rolls.values()]};
  }finally{current=null}
}

export function peer(actor,at,part,pool,name=v=>v,measure=()=>0){
  if(!pool.length)return undefined;
  const keys=pool.map(name),values=pool.map(measure);
  assert.equal(keys.length,new Set(keys).size);
  assert.ok(values.every(Number.isFinite));
  const best=Math.min(...values);
  const options=keys.flatMap((id,j)=>values[j]<=best+1e-8?[{id,rank:[0]}]:[]);
  if(options.length===1)return pool[keys.indexOf(options[0].id)];
  const {seed,room,rolls}=current;
  const address=[room,actor,at,part];
  const draw=chooseTarget(seed,address,options);
  // A quote and a commit may ask the same question. They must agree.
  const key=JSON.stringify([address,draw.candidates]);
  if(!rolls.has(key))rolls.set(key,{address,first:options[0].id,...draw});
  else assert.equal(rolls.get(key).target,draw.target);
  return pool[keys.indexOf(draw.target)];
}

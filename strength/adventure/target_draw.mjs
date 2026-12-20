// Priorities belong to the specific encounter. Draw only among the best
// legal, indistinguishable targets. IDs name stable seats, never classes.
import assert from 'node:assert/strict';
import {face} from './outpost_gate.mjs';

function compare(a,b) {
  for(let i=0;i<a.length;i++) if(a[i]!==b[i])return a[i]-b[i];
  return 0;
}

export function chooseTarget(seed, address, options) {
  assert.ok(Number.isSafeInteger(seed)&&seed>=0&&Array.isArray(address)&&address.length>=3);
  assert.ok(address.every(k=>typeof k==='string'&&k.length||Number.isSafeInteger(k)));
  const seen=new Set();
  let best=null, candidates=[];
  for(const {id,rank} of options){
    assert.ok(typeof id==='string'&&id.length&&!seen.has(id));
    seen.add(id);
    assert.ok(Array.isArray(rank)&&rank.length&&rank.every(Number.isFinite));
    if(best)assert.equal(rank.length,best.length);
    const cmp=best?compare(rank,best):-1;
    if(cmp<0){best=rank;candidates=[id];}
    else if(!cmp)candidates.push(id);
  }
  candidates.sort();
  const die=candidates.length>1?face(seed,candidates.length,'target-tie',...address):null;
  return {candidates,die,target:candidates[(die??1)-1]??null};
}

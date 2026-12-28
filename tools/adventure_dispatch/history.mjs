// Share prefixes of the same session's append-only audit. Membership is
// issued by the session after recursive data normalization, not by the caller.
import {createHash} from 'node:crypto';
import {isDeepStrictEqual} from 'node:util';
import assert from 'node:assert/strict';

const check=process.env.VERIFY_TERRAIN==='yes';

export function prefixAudit(issued,replaced,historical){
  let prior=[], checkpoints=[], previous=0, reused=0, encoded=0;
  const stride=64;
  const reference=values=>createHash('sha256').update(JSON.stringify(values).replaceAll(replaced,historical)).digest('hex');
  function digest(values) {
    if(!Array.isArray(values)||!values.every(v=>issued(v)))return reference(values);
    let same=0;
    while(same<Math.min(values.length,prior.length)&&prior[same]===values[same])same++;
    const keep=Math.floor(same/stride);
    const state=keep?checkpoints[keep-1].copy():createHash('sha256').update('[');
    reused+=keep*stride;
    if(values.length>=prior.length||same!==values.length){
      prior=values.slice();
      checkpoints.length=keep;
      previous=prior.length;
    }
    for(let i=keep*stride;i<values.length;i++){
      if(i)state.update(',');
      state.update(JSON.stringify(values[i]).replaceAll(replaced,historical));
      encoded++;
      if((i+1)%stride===0)checkpoints[i/stride|0]=state.copy();
    }
    const result=state.update(']').digest('hex');
    if(check)assert.equal(result,reference(values));
    return result;
  }
  return {digest, stats:()=>({reused,encoded,previous})};
}

// Called only at the snapshot IO boundary. A version match is necessary,
// never sufficient. Unknown shapes are delegated to the reference operation.
export function sameData(a,b){
  const result=match(a,b);
  if(check)assert.equal(result,isDeepStrictEqual(a,b));
  return result;
}
function match(a,b){
  if(Object.is(a,b))return true;
  if(!a||!b||typeof a!=='object'||typeof b!=='object')return false;
  const p=Object.getPrototypeOf(a);
  if(p!==Object.getPrototypeOf(b))return false;
  if((p!==Object.prototype&&p!==Array.prototype)||
     Object.getOwnPropertySymbols(a).length||Object.getOwnPropertySymbols(b).length)return isDeepStrictEqual(a,b);
  if(p===Array.prototype&&a.length!==b.length)return false;
  const keys=Object.keys(a);
  if(keys.length!==Object.keys(b).length)return false;
  for(const key of keys){
    if(!Object.prototype.propertyIsEnumerable.call(b,key)||!match(a[key],b[key]))return false;
  }
  return true;
}

// Isolated binding for an addressed replay in this trial. No drawing a
// checkpoint by the time, final result, number of deaths or remaining score.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';

const hash = value => createHash('sha256').update(JSON.stringify(value)).digest('hex');
let state=null;
export function resetTrial(seed,node,copy){
  assert.ok(Number.isSafeInteger(seed) && Number.isSafeInteger(copy) && copy>=0);
  assert.ok(['post','west','den'].includes(node));
  state={seed,node,copy,cut:null,old:new Set(),after:new Set(),prefix:[],reused:0,
    future:[],legacy:[],skip:0};
}
export function arrive(node,read){
  if(!state || state.node!==node || state.cut)return;
  const snap=read();
  state.cut={at:snap.at,rd:state.prefix.length,origin:hash([snap,state.prefix])};
}
export function scopeRoll(seed,n,keys){
  if(!state)return keys;
  assert.equal(seed,state.seed);
  const id=JSON.stringify([n,...keys]);
  if(!state.cut){state.prefix.push(id);state.old.add(id);return keys;}
  // A fact that was already rolled, e.g. observing the same trace, does
  // not become fresh information because control passed to another stage.
  if(state.old.has(id)){state.reused++;return keys;}
  state.after.add(id);
  state.future.push(id);
  return state.copy===0?keys:['paired-suffix-v1',state.node,state.copy,...keys];
}

export function originalDraw(fn){
  if(!state)return fn();
  state.skip++;
  try{return fn();}finally{state.skip--;}
}
export function watchNative(stream,seat){
  if(!state)return;
  const uniform=stream.uniform.bind(stream);
  stream.uniform=function(){
    if(!state.skip&&state.cut)state.legacy.push(seat);
    return uniform();
  };
}
export function receipt(){
  assert.ok(state && state.cut && !state.skip);
  assert.equal(state.legacy.length,0,'unaddressed draw after a repeat point: '+state.legacy.slice(0,5));
  const result={...state.cut,n:state.after.size,visits:state.future.length,reused:state.reused,
    digest:hash(state.future)};
  state=null;
  return result;
}

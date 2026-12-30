// A choice between equally eligible targets must be independent of array order.
import assert from 'node:assert/strict';
import {chooseCell} from './lane_rules.mjs';
let seed,seen,events;
export function begin(key){seed=key;seen=new Map();events=[];}
export const receipts=()=>events;
export function best(actor,scope,list,id=x=>x,rank=()=>[0]){
  if(!list.length)return undefined;
  const key=actor+'/'+scope,n=(seen.get(key)??0)+1;seen.set(key,n);
  const {plan,choice}=chooseCell(list,rank,id,seed,actor,n,'lane-'+scope);
  if(choice.peers.length>1)events.push({actor,scope,n,choice});
  return plan;
}
export function matched(step,original){
  if(!original||!original.target)return original;
  const options=step.choices.filter(v=>v.spell===original.spell&&v.move===original.move&&v.rank===original.rank&&
       !!v.target&&(v.targets??[]).length===(original.targets??[]).length);
  assert.ok(options.includes(original));
  return best(step.id,original.spell??original.move,options,v=>[v.target,...(v.targets??[]).slice().sort()].join('/'));
}

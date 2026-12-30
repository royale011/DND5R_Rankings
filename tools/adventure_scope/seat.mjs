import assert from 'node:assert/strict';
let hands,adaptive=false;
export function consult(flag){adaptive=flag;}
export function open(q){
  assert.ok(q.length===4&&q.every(Number.isSafeInteger)&&q[3]===0);
  hands=q.slice();
}
export function seat(key,i){
 const fields=key.split(':');
 assert.equal(fields[4],'0');
 fields[4]=String(hands[i]);
 return fields.join(':');
}
export function witness(party){
 return party.actors.map(m=>[m.id,m.identity,[...m.actor.prepared].sort(),[...m.actor.slots],m.actor.hp]);
}

import {createHash} from 'node:crypto';
const hash=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
export function assertBrief(party,policy){
 const ally=party.actors[1];
 const available=ally.identity==='Cleric'&&['Aid','Healing Word'].every(n=>ally.actor.prepared.has(n))&&ally.actor.slots[0]>0&&ally.actor.slots[1]>0;
 assert.equal(policy,adaptive&&!available?'last':'spend');
}
function mechanical(log,field){
 // The unimplemented spell list is context owned by each recipient.
 // A policy is not allowed to consume this display-only list.
 const labels=new Map();
 const tape=log.map(item=>{
   if(!item.view||!Object.hasOwn(item.view,field))return item;
   const v=item.view,who=v.id??item.id;
   const seen=JSON.stringify(v[field]);
   if(!labels.has(who))labels.set(who,new Set());
   labels.get(who).add(seen);
   return {...item,view:{...v,[field]:null}};
 });
 return [tape,[...labels].map(([id,values])=>[id,Array.from(values)])];
}
export function town(p,policy){
 const {record:r}=p;
 const {full:log,choice}=r;
 const n=r.prior.beforeLength;
 delete r.prior.beforeLength;delete r.full;delete r.choice;
 const signature=hash(p);
 const [tape,labels]=mechanical(log,'candidateGaps');
 const id=hash({...p,policy,record:{...r,begin:{...r.begin,prepared:null},prefix:hash(tape.slice(0,log.findIndex(t=>t.action==='civilian-arrived'))),
   prior:{...r.prior,tape:hash(tape.slice(0,n))},tape:hash(tape)}});
 return {identity:choice,labels,signature,id,value:p,policy};
}
export function road(p,party,events,assignment,state){
 const {record:r,proof}=p;
 const signature=hash(p);
 const [tape,labels]=mechanical(events,'coverageGaps');
 const card=witness(party);
 const id=hash({...p,assignment,state,proof:{...proof,outcome:null,events:null},record:{...r,
  prefix:{...r.prefix,history:null},mark:{...r.mark,history:null},report:{...r.report,history:hash(tape)},treatment:{...r.treatment,same:hash(tape.slice(0,r.treatment.firstDecision<0?tape.length:r.treatment.firstDecision))}}});
 return {identity:card,labels,signature,id,value:p,policy:assignment};
}

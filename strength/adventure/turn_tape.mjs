// Authority-only observation. Nothing in this module is passed to a decision.
import assert from 'node:assert/strict';
const books=new WeakMap();
const count=a=>[a.hp,Number(!!a.dead),Number(!!a.stable),a.failures,a.successes,a.slots[0]??0];
export function enter(day,name){
  if(!books.has(day))books.set(day,{areas:[],frame:null});
  const book=books.get(day);
  assert.ok(!book.frame);
  book.areas.push({name,turns:[]});
}
export function beginStep(day,now,boundary){
  const b=books.get(day);
  assert.ok(!b.frame);
  b.frame={at:now,rd:boundary.round,seat:boundary.index??-1,ord:boundary.ordinal??-1,
    phase:boundary.kind,begin:day.party.map(count),events:[]};
}
export function started(day,index){
  const frame=books.get(day).frame;
  assert.ok(frame.seat===index&&frame.phase==='turn'&&!frame.start);
  frame.start=count(day.party[index]);
}
export function settled(day,index){
  const frame=books.get(day).frame;
  assert.ok(frame.seat===index&&frame.start&&!frame.ready);
  frame.ready=count(day.party[index]);
}
export function recordHarm(day,index,why,prior,damage){
  const step=books.get(day).frame;
  step.events.push([why,index,prior,damage,day.party[index].hp]);
}
export function finishStep(day,events,payments,done){
  const b=books.get(day),row=b.frame;
  const end=day.party.map(count);
  const changes=end.flatMap((values,j)=>values.some((v,k)=>v!==row.begin[j][k])?[[j,row.begin[j],values]]:[]);
  const actions=events?.flatMap(e=>e.payment?.paid?[[e.actorId,e.payment.claim]]:[])??[];
  const spells=payments.map(t=>[t.actorId,t.spell,t.rank]);
  // The final scheduling boundary may have no actual turn. A death save
  // (including skipping a stable body) is reached only via started().
  if(row.start||changes.length||row.events.length||row.seat>=16||actions.length||spells.length){
    delete row.begin;
    b.areas.at(-1).turns.push({...row,changes,actions,spells,done});
  }
  b.frame=null;
}
export function observe(day){
  const b=books.get(day);
  assert.ok(!b.frame);
  return b.areas;
}

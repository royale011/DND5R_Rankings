import assert from 'node:assert/strict';
import {project, guard, rewrite} from '../tools/adventure_tail/twin.mjs';

const stock=Object.freeze([1,0,1,2,0]);
assert.deepEqual(project(stock,3,4),[1,0,2,1,0]);
assert.deepEqual(project(project(stock,3,4),4,3),stock);
assert.throws(()=>project([1,0,1,0],3,4));
assert.throws(()=>project(stock,1,4));
function monitor(slots){
  const reads=[];
  const original={own:{state:{slots,hp:13}},attempts:['dispel','first aid']};
  const observation=guard(original,3,4,name=>reads.push(name));
  assert.equal(observation.own.state.hp,13);
  return {reads,observation};
}
const enough=monitor(stock);
assert.equal(enough.observation.attempts.length,2);
assert.equal(enough.observation.own.state.slots[0],1);
assert.deepEqual(enough.reads,[]);
assert.equal(enough.observation.own.state.slots[2],1);
assert.deepEqual(enough.reads,['reserve']);
for(const after of [[1,0,0,2],[1,0,1,1]]){
  const item=monitor(after);
  assert.deepEqual(item.reads,[]);
  assert(item.observation.attempts.includes('dispel'));
  assert.deepEqual(item.reads,['options']);
}
assert.deepEqual(monitor([1,0,1,0]).reads,['exhausted']);
const old={cleric:{state:{slots:[1,0,2,2,0],maxSlots:[4,3,2,2,1]},version:'before'}};
const paid={cleric:{state:{slots:stock,maxSlots:old.cleric.state.maxSlots},version:'after'}};
const charge={actionId:'a1',actorId:'cleric',adapterId:'cast-dispel-magic',
 declaration:{rank:3},payment:{claim:{rank:3,route:'slot',grantId:'g'},
 path:'["g","slot",3]',cost:{rank:3,slotRank:3}}};
const point={...charge,id:'p',type:'payment',before:old,after:paid,first:0};
const events=[point,{...charge,id:'b',type:'begin',before:old,after:paid},
 {id:'e',actorId:'cleric',actionId:'a2',quotedVersion:'after',before:paid,after:paid}];
const revalue=(snapshot,state)=>{
  assert.equal(snapshot.version,'after');
  assert.deepEqual(state.slots,[1,0,2,1,0]);
  return 'other';
};
const alternate=rewrite(events,point,3,4,revalue);
assert.equal(alternate[1].before,old);
assert.equal(alternate[1].payment.cost.rank,4);
assert.equal(alternate[1].payment.path,'["g","slot",4]');
assert.equal(alternate[2].quotedVersion,'other');
assert.equal(events[2].quotedVersion,'after');
assert.equal(events[1].payment.cost.rank,3);
assert.throws(()=>rewrite([...events,{...events[2],quotedVersion:'stale'}],point,3,4,revalue));
assert.throws(()=>rewrite([point,{...events[1],before:paid}],point,3,4,revalue));
console.log('Slot balance, reservation, menu and separate payment histories checked.');

// The observer passes only the published order of the four team members
// and the visible snake. No knowledge of the next attack roll or damage.
import assert from 'node:assert/strict';
export function recoveryBefore(order,patient,state){
  assert.deepEqual([...order].sort((a,b)=>a-b),[0,1,2,3,16]);
  assert.ok(Number.isInteger(patient)&&patient>=0&&patient<4);
  const from=order.indexOf(16);
  const following=[...order.slice(from+1),...order.slice(0,from)];
  const usable=patient!==1&&state.standing&&state.word&&state.slots>0&&
      state.sameSide&&state.range<=60&&!state.occupied;
  return {usable,timely:usable&&following.indexOf(1)<following.indexOf(patient)};
}
export function decide(name,view){
  assert.ok(['always','later','timely','team'].includes(name));
  const window=recoveryBefore(view.lineup,view.patient,view.healer);
  if(name==='always')return true;
  if(name==='later')return !window.usable;
  if(name==='team'&&view.ready.length)return false;
  return !window.timely;
}

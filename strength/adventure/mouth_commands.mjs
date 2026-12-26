// H8. Decisions see only the message, the observer's own evidence and a
// previously agreed plan. Receipt and physical access are checked elsewhere.
import assert from 'node:assert/strict';
export const strategies=['listen','noise','wait','tight','aid','advance','edge','muffled','stay','hurry','correct','react'];
export function call(facts,mode){
  assert.ok(strategies.includes(mode));
  const {bloodied,beside,known,joined,fit,hasWord,slow}=facts;
  if(joined||slow||mode==='aid')return 'help';
  if(bloodied||beside>=2||(!hasWord||fit<3)&&known>=Math.max(2,fit))return 'back';
  return beside||known>1?'help':'up';
}
export function respond({message,clash,expired,visibleDown,afterOrder,seenReturn},mode){
  assert.ok(strategies.includes(mode));
  if(message==='help'||message==='up')return 'up';
  if(message==='back'){
    if(seenReturn)return 'lower';
    if(visibleDown||expired)return 'check';
    if(mode==='stay')return 'hold';
    return (mode==='noise'||mode==='react')&&afterOrder?'up':'lower';
  }
  if(visibleDown||expired)return 'check';
  if(!clash||mode==='wait')return 'hold';
  return mode==='advance'?'up':'look';
}
export function vacancy({depth,budget,taken,narrow,allowEdge,maximum=30}){
  assert.ok(depth>=0&&depth<30&&depth%5===0&&budget>=0);
  let to=depth;
  for(let y=depth+5;y<=maximum&&2*(y-depth)<=budget;y+=5){
    if(taken.includes(y)){
      if(narrow)break;
      continue;
    }
    if(y===5&&!allowEdge)continue;
    to=y;
  }
  return to;
}
export function audible(distance,reach,across,check){
  assert.ok(distance>=0&&reach>0);
  return distance<=reach&&(!across||check>=15);
}

export function warn({mode,top,result,order}){
  return (mode==='correct'||mode==='react')&&top&&result==='slow'&&order==='back';
}

// Tied landings share one branch-independent event address. Several paths
// to a cell cannot give it more chances. Only revealed guards enter risk.
import assert from 'node:assert/strict';
import {face} from './outpost_gate.mjs';
export function pickExit(plans,mode,seed,id,round,visible,near) {
  assert.ok(['blind','aware'].includes(mode));
  if(!plans.length)return null;
  const least=Math.min(...plans.map(v=>v.used));
  const cells=new Map();
  for(const option of plans){
    if(option.used!==least)continue;
    const goal=option.path.at(-1),key=goal.join(',');
    const count=mode==='blind'?0:visible.filter(v=>near(v,goal)).length;
    if(!cells.has(key))cells.set(key,{option,count});
  }
  const best=Math.min(...Array.from(cells.values(),v=>v.count));
  const eligible=Array.from(cells.keys()).filter(k=>cells.get(k).count===best).sort();
  const roll=eligible.length>1?face(seed,eligible.length,'shaft-exit',round,id):1;
  const choice=eligible[roll-1];
  return {...cells.get(choice).option,selection:{eligible,count:best,roll,choice,
      options:[...cells].map(([key,v])=>[key,v.count])}};
}

// Public movement decisions. The resolver must check actual visibility, reach and
// reaction at each crossing again before it moves the token.
import assert from 'node:assert/strict';
import {face} from './outpost_gate.mjs';

export function threatens({start,end,reach,visible,active=true,ready=true,disengaged=false,mode='speed'}){
  assert.ok([start,end,reach].every(n=>Number.isFinite(n)&&n>=0));
  return active&&visible&&ready&&!disengaged&&start<=reach&&end>reach&&
    ['speed','action','bonus','reaction'].includes(mode);
}
export function budget({speed,climb=0,stand=0,walk=0,dash=false}){
  assert.ok([speed,climb,stand,walk].every(v=>Number.isFinite(v)&&v>=0));
  const paid=climb+stand+walk,total=speed*(1+Number(dash));
  assert.ok(paid<=total);
  return {paid,total,left:total-paid};
}

export function chooseCell(plans,rank,key,seed,actor,round,operation){
  const cmp=(a,b)=>{for(let i=0;i<a.length;i++)if(a[i]!==b[i])return a[i]-b[i];return 0};
  const cells=new Map();
  for(const p of plans){
    const value=rank(p),name=key(p);
    assert.ok(value.length&&value.every(Number.isFinite)&&typeof name==='string');
    if(!cells.has(name)||cmp(value,cells.get(name).value)<0)cells.set(name,{p,value});
  }
  if(!cells.size)return null;
  const best=[...cells.values()].map(v=>v.value).sort(cmp)[0];
  const peers=[...cells].filter(([,row])=>cmp(row.value,best)===0).map(([name])=>name).sort();
  const die=peers.length===1?1:face(seed,peers.length,operation,round,actor);
  const chosen=peers[die-1];
  return {plan:cells.get(chosen).p,choice:{peers,die,chosen,best,operation}};
}

export function payment({risks,cunning,bonus,main,allowMain,allowRisk}){
  if(!risks)return 'move';
  if(cunning&&bonus)return 'bonus';
  if(allowMain&&main)return 'main';
  return allowRisk?'exposed':null;
}

// Compare the next mover's CURRENT legal options, not its future roll or the
// enemies' exact initiative. A square containing a friend is transit only.
export function relief(before,after){
  if(!after.count)return 0;
  if(!before.count)return 4;
  if(!before.safe&&after.safe)return 3;
  if(after.cost<before.cost)return 2;
  if(after.safe>before.safe||after.count>before.count)return 1;
  return 0;
}

export function lanePlan({before,options,left,contact,cunning,bonus,main,policy,seed,id,round}){
  assert.ok(['wait','safe','usual','press','withdraw'].includes(policy));
  if(policy==='wait')return null;
  const plans=[];
  for(const m of options){
    if(!m.legal||m.feet>left)continue;
    const gain=relief(before,m.after);
    if(!gain)continue;
    if(policy==='safe'&&(m.risks||m.near>contact))continue;
    if(policy==='usual'&&m.near>contact&&gain<3)continue;
    const pay=payment({risks:m.risks,cunning,bonus,main,
      allowMain:policy==='withdraw'||policy==='usual'&&gain>=3,
      allowRisk:policy==='press'&&m.risks<=1});
    if(!pay)continue;
    plans.push({...m,pay,gain});
  }
  return chooseCell(plans,m=>[m.pay==='exposed'?3:m.pay==='main'?2:m.pay==='bonus'?1:0,-m.gain,m.near,m.feet],
     m=>m.to.join(','),seed,id,round,'lane-yield');
}

// Geometry local to the final five feet of the H3–H8 chimney.
// Depth is measured DOWN from the lip. The flat H8 coordinates never
// stand for a hero who is still in the shaft.
import assert from 'node:assert/strict';
import {face} from './outpost_gate.mjs';

export const HEIGHT=30;
export function span(depth){
  assert.ok(Number.isInteger(depth)&&depth%5===0&&depth>=0&&depth<=HEIGHT);
  return HEIGHT-depth;
}
export function approach(depth,speed,rise){
  span(depth);
  assert.ok(depth>=5&&speed>=rise&&rise>=0);
  const feet=Math.min(2*(depth-5),10*Math.floor((speed-rise)/10));
  return {spent:feet,end:depth-feet/2,left:speed-rise-feet};
}
export function lastRung({depth,ready,exposed,lit,above,foe}){
  return depth===5&&ready&&exposed&&lit&&!above&&foe;
}
export function grips({hp,prone,supported,secured}){
  // A secure belay and a handhold are different. No unrecorded safety line.
  if(secured)return true;
  if(hp<=0)return false;
  return !prone||supported;
}
export function below(points,depth){
  return points.filter(p=>p.ready&&!p.above&&!p.foot&&p.depth>depth&&p.depth<HEIGHT)
    .sort((a,b)=>a.depth-b.depth);
}
export function canSeeFall(wizard,target,others,light,limit){
  if(!light||!wizard||wizard.foot||wizard.above||!wizard.ready||!wizard.awake||
    Math.abs(wizard.depth-target.depth)>Math.min(limit,60))return false;
  if(wizard.id===target.id)return true;
  return !others.some(r=>!r.above&&!r.foot&&r.ready&&
    (r.depth-wizard.depth)*(r.depth-target.depth)<0);
}
export function landing(seed,id,depth,slow,missed=false){
  const height=span(depth);
  const faces=Array.from({length:missed?1:Math.min(20,Math.floor(height/10))},
    (_,k)=>face(seed,6,'shaft-impact',id,depth,k));
  return {height,faces,raw:faces.reduce((n,q)=>n+q,0),amount:slow?0:faces.reduce((n,q)=>n+q,0)};
}
export function avoid(seed,id,other,depth,bonus,automatic,kind){
  assert.ok(['passing','landing'].includes(kind)&&id!==other&&Number.isInteger(bonus));
  const die=automatic?null:face(seed,20,'shaft-contact',kind,id,other,depth);
  return {id,other,depth,kind,automatic,die,bonus,hit:automatic||die+bonus<15};
}
export function split(amount,impacted){
  assert.ok(Number.isSafeInteger(amount)&&amount>=0);
  const share=impacted?Math.floor(amount/2):0;
  return {own:impacted?share:amount,other:share};
}
export function freeHand(shield,braced){
  return !shield&&braced;
}
export function upperThreat(target,guard,top){
  // Diagonal hand-to-hand attacks through solid stone do not exist.
  return target?.depth===5&&guard.every((x,i)=>x===top[i]);
}

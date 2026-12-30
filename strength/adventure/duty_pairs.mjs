// A protected stopping place on the known path is a condition. No use of
// the expected time of an inspection or of the patient's hidden wake roll.
import * as board from './picket_board.mjs';
const tag=p=>p.join(',');
export function partners({crew,grid}){
  const awake=crew.filter(p=>p.able&&p.free);
  const patients=crew.filter(p=>!p.able);
  if(!patients.length||patients.length>awake.length||patients.some(k=>!k.stable))return null;
  const attempts=[];
  function extend(plan,positions){
    if(plan.length===patients.length){
      attempts.push(plan);return;
    }
    const target=patients[plan.length];
    for(const who of awake){
      if(plan.some(p=>p.by===who.id))continue;
      const start=positions[who.id];
      const blocked=Object.entries(positions).filter(([id])=>id!==who.id).map(v=>v[1]);
      const reach=p=>Math.abs(p[0]-target.point[0])+Math.abs(p[1]-target.point[1])===1;
      const move=board.walk({grid,start,blocked,occupied:blocked,goal:reach,
        budget:who.speed-(who.prone?who.speed/2:0),allowed:p=>['bank','post','walk'].includes(board.inside(p))});
      if(!reach(move.end))continue;
      const step={by:who.id,target:target.id,patient:target.point,move,rise:who.prone?who.speed/2:0,
        speed:who.speed,grip:who.free};
      extend([...plan,step],{...positions,[who.id]:move.end});
    }
  }
  const starts=Object.fromEntries(crew.map(k=>[k.id,k.point]));
  if(new Set(Object.values(starts).map(tag)).size!==crew.length)return null;
  extend([],starts);
  const cost=p=>p.reduce((v,x)=>v+x.rise+x.move.paid,0);
  return attempts.sort((a,b)=>cost(a)-cost(b))[0]??null;
}

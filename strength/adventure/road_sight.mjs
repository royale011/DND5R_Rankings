// Use last witnessed coordinates to seek a *possible* line of sight.
// Never use a future death save or the hidden position of the casualty.
import {creatureCover,intersects,reachDistance,distance,EPS} from './steading_geometry.mjs';

function estimate(id,xy,prone=false){
  return {id,xy,width:5,height:6,size:'M',actor:{prone}};
}
const compass=[[0,1],[0,-1],[1,0],[-1,0],[1,1],[-1,1],[1,-1],[-1,-1]];
export function seek({eye,patient,obstacles,budget,risk}) {
  const ally=estimate(patient.id,patient.point,true),start=estimate('cleric',eye);
  const offers=[];
  for(let n=5;n<=budget;n+=5)for(const [x,y] of compass){
    const len=Math.hypot(x,y);
    const shift=d=>[eye[0]+x*d/len,eye[1]+y*d/len,eye[2]];
    const to=shift(n),here=estimate('cleric',to);
    if(reachDistance(here,ally)>60+EPS || creatureCover(here,ally,obstacles).total)continue;
    let blocked=false;
    const threatened=new Set();
    // The open verge near the known watch post is level. Don't plan to
    // walk through any observed creature, living or fallen.
    for(let d=0.5;d<=n;d+=0.5){
      const step=estimate('cleric',shift(d)),prev=estimate('cleric',shift(d-.5));
      if(intersects(step,ally)||obstacles.some(z=>intersects(step,z))){
        blocked=true;
        break;
      }
      for(const z of obstacles)if(z.threat&&reachDistance(prev,z)<=z.threat+EPS&&
          reachDistance(step,z)>z.threat+EPS)threatened.add(z.id);
    }
    if(blocked||threatened.size>risk)continue;
    offers.push({to,n,threats:[...threatened],near:distance(to,patient.point)});
  }
  return offers.sort((a,b)=>a.threats.length-b.threats.length||a.n-b.n||a.near-b.near)[0]??null;
}
export function describe(m){
  // Observed profile and posture only, not HP or reactions.
  return {id:m.id,xy:m.xy.slice(),width:m.width,height:m.height,size:m.size,
          actor:{prone:!!m.actor.prone},
          threat:m.team!=='steading'||m.sleep||m.actor.hp===0?0:m.kind==='Hill Giant'?10:5};
}

// Observation-only extension of the original per-member controller.
import {chooseMountainAction} from './mountain_policy.mjs';

export function chooseMountainReturn(v) {
  const plan=chooseMountainAction(v);
  if (!v.own.able || !v.rescue) return plan;
  if (v.rescue.carriedBy) return {kind:'wait'};
  if (v.rescue.passenger) {
    // Both hands are occupied. At a closed door, set down the load where it
    // fits; on a later turn the opener (possibly this PC) can move the bar.
    const hold=v.order.goal==='hold';
    const blocked=v.door.blocked&&((plan.goal<90)!==(v.point<90));
    return {...plan,goal:blocked?v.point:plan.goal,
      main:hold?'wait':blocked||v.point===plan.goal?'release':'Dash',bonus:null,target:null};
  }
  if (v.order.main!=='auto') return plan;
  const patient=v.allies.filter(a=>a.visible&&a.id!==v.id&&a.down&&!a.carriedBy&&a.point>20)
    .sort((a,b)=>a.distance-b.distance||a.id.localeCompare(b.id))[0];
  const support=(main,goal=v.point)=>({...plan,main,goal,patient:patient.id,target:null,bonus:null});
  if(patient?.reachable&&v.spells.includes('Cure Wounds'))return support('Cure Wounds');
  if(plan.bonus?.name==='Healing Word')return plan;
  const closedOnRoute=v.door.blocked&&((plan.goal<90)!==(v.point<90));
  if(closedOnRoute&&v.point>=90)return v.door.distance>5?{...plan,goal:92.5}:plan;
  if(!patient)return plan;
  if(patient.reachable){
    if(patient.loadMode&&patient.sameZone && (v.phase==='retreat'||!patient.arrivalKnown))return support('lift',plan.goal);
    if(!patient.stable)return support('stabilize');
  }else if(patient.approach!==null&&(v.spells.includes('Cure Wounds')||patient.loadMode)){
    return support('wait',patient.approach);
  }
  return plan;
}

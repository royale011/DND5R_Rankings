// Fixed declarations see no hidden spell names, remaining HP, LR, or run horizon.
export function healerChoice(view,plan){
  if(!view.seesPatient||!view.able)return null;
  if(plan==='dream'&&view.portal&&view.zone==='F2'&&view.prepared.length)return 'approach-door';
  const preferred=plan==='dream'?(view.entered?'Healing Word':view.zone==='Dream'?'Cure Wounds':null):
    ({mass:'Mass Heal',heal:'Heal',word:'Healing Word',cure:'Cure Wounds'})[plan];
  return view.prepared.includes(preferred)?preferred:null;
}
export function interruptChoice(view){return view.enabled&&view.seesHostileCast&&view.able&&view.reaction;}

// Referee predicates. A condition fixture is not a new prepared spell or an effect lifetime.
const has=(a,k)=>!!(a[k]||a.special?.[k]);
export const unconscious=a=>a.hp===0||has(a,'unconscious');
const aware=a=>a.hp>0&&!a.dead&&!unconscious(a);
export const capable=a=>aware(a)&&!has(a,'incapacitated');
export function automaticFailure(a,ability){return (ability==='str'||ability==='dex')&&unconscious(a);}
export function sees(a,target,distance,range,senses=[]){
  if(!aware(a)||!Number.isFinite(distance)||distance>range)return false;
  const within=name=>senses.some(s=>{const m=/^(Truesight|Blindsight) (\d+) ft\.$/i.exec(s);
    return m&&m[1].toLowerCase()===name&&distance<=Number(m[2]);});
  if(within('blindsight'))return true;
  if(has(a,'blind')||has(a,'blinded'))return false;
  return !has(target,'invisible')||within('truesight')||a.special?.seeInvisible===true||a.con==='See Invisibility'||(a.con==='True Seeing'&&distance<=120);
}

// Only for a Rend already in reach against a visible target. Unconscious includes Prone;
// multiple reasons on one side never outweigh even a single reason on the other.
export function rendConditions(attacker,target,distance,seenByTarget){
  const out=unconscious(target),prone=out||has(target,'prone'),near=distance<=5;
  return {advantage:out||!seenByTarget||(near&&prone),
    disadvantage:(!near&&prone)||has(attacker,'prone')||has(attacker,'poisoned'),
    criticalOnHit:near&&out};
}

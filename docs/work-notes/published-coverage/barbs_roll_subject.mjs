/* Eligibility of the creature that made the triggering d20 roll, at that instant. */
export function sccRollEligible(target,{abstractCreature=false,removed=false,allowedAtZero=false}={}){
  if(removed||target?.dead===true||target?.removed===true||target?.m?.type==='object'||target?.type==='object')return false;
  if(!target)return abstractCreature===true;
  if(Number.isFinite(target.hp)&&target.hp<=0)return allowedAtZero===true;
  return true;
}

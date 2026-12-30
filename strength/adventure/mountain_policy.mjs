// Pure controller. No NPC HP/AC, unobserved room contents, private timers,
// future dice or referee objects are accepted here. Mechanism coverage !=
// tactical optimality. Each member can select ordinary actions independently.
export function chooseMountainAction(v){
  if(!v.own.able)return {kind:'wait'};
  const goal=v.order.goal==='hold'?v.point:v.order.goal==='withdraw'?20:v.order.goal==='doorway'?90:100;
  const target=v.foes.slice().sort((a,b)=>a.distance-b.distance||a.id.localeCompare(b.id))[0];
  const result={kind:'turn',goal,main:'wait',bonus:null,target:null};
  const patient=v.allies.find(a=>a.down&&a.visible&&a.distance<=60);
  if(patient&&v.spells.includes('Healing Word')&&v.own.bonus)result.bonus={name:'Healing Word',target:patient.id};
  // A member already inside can reopen the visibly shut entrance for the
  // companions whose arrival they have not observed in their declared rendezvous; no hidden HP or future
  // guard behavior is consulted. Any able member can perform this ordinary use.
  const helpEntry=v.order.goal!=='hold'&&v.order.goal!=='doorway'&&v.door.blocked&&v.point>=90&&v.phase==='entry'&&v.allies.some(a=>!a.arrivalKnown);
  if(helpEntry)result.goal=92.5;
  if(v.door.blocked&&((v.point<90&&goal>=90)||(v.point>=90&&goal<90)||helpEntry)&&v.door.distance<=5){
    result.main=v.point>=90?'unbar':'force-door';return result;
  }
  const travel=Math.abs(result.goal-v.point),fast=v.order.pace==='fast';
  if(fast&&travel>v.own.speed&&v.own.cunning&&v.own.bonus&&!result.bonus)
    result.bonus={name:'Cunning Action: Dash'};
  if(fast&&travel>v.own.speed*(result.bonus?.name==='Cunning Action: Dash'?2:1))result.main='Dash';
  else if(v.order.main==='dodge')result.main='Dodge';
  else if(v.order.main==='wait')result.main='wait';
  else if(target){
    result.target=target.id;
    if(v.spells.includes('Magic Missile')&&target.distance<=120)result.main='Magic Missile';
    else if(v.spells.includes('Eldritch Blast')&&target.distance<=120)result.main='Eldritch Blast';
    else if(v.spells.includes('Ray of Frost')&&target.distance<=60)result.main='Ray of Frost';
    else if(v.spells.includes('Sacred Flame')&&target.distance<=60)result.main='Sacred Flame';
    else if(target.distance<=5&&v.weapons.includes('Rapier'))result.main='Rapier';
    else if(target.distance<=320&&v.weapons.includes('Shortbow'))result.main='Shortbow';
  }
  return result;
}

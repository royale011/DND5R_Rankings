// Local 2A rider rules. The caller owns bodies, damage, movement and the clock.
import {range as gridRange} from './giants_geometry.mjs';

// Same five-foot diagonal convention in all three axes. The rider attacks
// from its recorded saddle square, never from the full mount footprint.
export function combatRange(a,b){return Math.max(gridRange(a,b),Math.abs((a.z??0)-(b.z??0)));}

export function bindRiders({byId,blockAt,visible,structureSight,relocate,provoke,save,note,missing,ref}){
 function landings(r,m){
  const feet={...r,z:0,mount:null};
  const ring=[];
  for(const dx of [-7.5,-2.5,2.5,7.5])for(const dy of [-7.5,-2.5,2.5,7.5]){
   const xy=[m.xy[0]+dx,m.xy[1]+dy],place={...feet,xy};
   if(gridRange(m,place)===5)ring.push(place);
  }
  return ring;
 }
 const open=(p,known)=>{const {hard,contacts}=blockAt(p,p.xy,known);return !hard.length&&!contacts.length;};
 function unseat(r,m,p,detail){
  delete r.mount;delete m.rider;delete m.riderOffset;delete m.controlledBy;delete m.e.controlledBy;
  m.job='loose-mount';m.e.sceneRiderReleased=true;
  r.z=0;r.actor.prone=detail.prone;
  relocate(r,p.xy);
  note({id:r.id,mount:m.id,point:[...r.xy],...detail});
 }
 function loss(body){
  const r=body.mount?body:byId.get(body.rider),m=body.rider?body:byId.get(body.mount);
  // Only the actual drop-to-zero event is bound here, not all ways of
  // knocking a creature prone or of forcibly moving an occupied saddle.
  const check=save(r,1,10);
  const places=landings(r,m).sort((a,b)=>gridRange(r,a)-gridRange(r,b)||a.xy[0]-b.xy[0]||a.xy[1]-b.xy[1]);
  const p=places.find(p=>open(p));
  if(!p){note({action:'mount-loss-blocked',id:r.id,mount:m.id,trigger:body.id,save:check,sourceRef:ref('rider falls')});
   missing('Mounted loss has no unoccupied landing within 5 feet; landing continuation is unbound');return;}
  // Local adjudication: a dead mount never supports a rider. A passed save
  // lands upright; a failed save lands prone. No extra damage or action.
  unseat(r,m,p,{action:'mount-loss',trigger:body.id,save:check,prone:!check.passed,sourceRef:ref('rider falls')});
 }
 function dismount(r,target,budget,speed,known){
  const cost=Math.floor(speed/2),m=byId.get(r.mount);
  if(speed<=0||budget<cost||!visible(r,target))return null;
  const p=landings(r,m).filter(p=>combatRange(p,target)<=budget-cost+5&&structureSight(r,p)!=='none'&&open(p,known))
   .sort((a,b)=>combatRange(a,target)-combatRange(b,target)||combatRange(r,a)-combatRange(r,b)||a.xy[0]-b.xy[0]||a.xy[1]-b.xy[1])[0];
  if(!p)return null; // No known useful landing: stay mounted.
  if(!open(p)){note({action:'dismount-obstruction',id:r.id,mount:m.id,point:p.xy});return null;}
  if(!provoke(r,p)||!r.mount||!open(p))return null;
  unseat(r,m,p,{action:'dismount',cost,budget,remaining:budget-cost,prone:false,sourceRef:ref('rider dismount')});
  return budget-cost;
 }
 return {loss,dismount};
}

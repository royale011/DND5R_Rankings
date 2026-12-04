/* Shared English 2014 versions on the actual TCE Expert and 2024 Valda Gunslinger cards. */
const evader=a=>a?.p.level>=7&&['Gunslinger','Expert Sidekick'].includes(a.p.cls)&&a.hp>0&&!a.incapacitated&&!a.unconscious;
export function dexHalf(a,passed,points,attribute){
 if(!evader(a)||attribute!=='dex')return passed?Math.floor(points/2):points;
 return passed?0:Math.floor(points/2);
}
export function qualified(a){return evader(a);}
export function paidDodgeRoll(a,feet,people){
 if(a?.p.cls!=='Gunslinger'||a.p.level<2||a.p.level>=18||people!==1||!a.bonus||a.hp<=0||feet<=2*a.p.speed||feet>2*a.p.speed+15)return false;
 const pool=a.p.publication?.chassis.risk?.[0]||0,used=a.special.pubUsed?.risk||0;
 if(used>=pool)return false;
 a.special.pubUsed.risk=used+1;a.bonus=false;a.spent++;globalThis.residualEvent?.(a.sccDay,a,'Dodge Roll regular Bonus Action');return true;
}
export function warp(a,person,destination,origin,context={}){
 if(a?.p?.cls!=='Psion'||a.p.publication?.form!=='Psi Warper'||a.p.level<3||!a.bonus||a.hp<=0||
   person===a||!person?.willing||!['T','S','M','L'].includes(person.size)||person.visible===false||
   !person.voluntarilyFails||!destination.visible||!destination.empty||context.barrier||context.teleportBlocked)return false;
 if(destination.z!==origin.z||Math.hypot(person.x-origin.x,person.y-origin.y,person.z-origin.z)>30||
      Math.hypot(destination.x-origin.x,destination.y-origin.y)>30)return false;
 a.bonus=false;person.x=destination.x;person.y=destination.y;person.z=destination.z;
 globalThis.residualEvent?.(a.sccDay,a,'Warp Propel horizontal willing ally');return true;
}
export function field(a,t,dist,baseline,context={}){
 if(t>2||baseline>=1/3||!context.passedAccess)return baseline;
 // Same three visible teammates at 0/10/20 feet used by the field's Warlord
 // branch. At least one may agree. The caster can move before the Bonus Action.
 // The passenger's own subsequent walking is capped at their printed 30 feet.
 const step=Math.min(a.p.speed,30),origin={x:step,y:0,z:0};
 const target={x:0,y:0,z:0,size:'M',willing:true,visible:true,voluntarilyFails:true};
 const dest={x:Math.min(dist,step+30),y:0,z:0,empty:true,visible:true};
 if(dest.x+30<dist)return baseline;
 return warp(a,target,dest,origin,context)?Math.max(baseline,1/3):baseline;
}

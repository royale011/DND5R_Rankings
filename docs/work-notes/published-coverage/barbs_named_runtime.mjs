/* Additional explicit rolls outside the ordinary battle methods. */
import {barbsAvailable, barbsFace, sccSuccess, usedLegendary} from '../tier-adventure-days/trial/barbs.mjs';
import {barbsMode} from '../tier-adventure-days/trial/barbs-profiles.mjs';
const on = day => day && barbsMode(day.w)==='on';

export function ownFace(a,d,edge=0){
  if(on(a?.sccDay)&&a.special?.sccAdvUntil>(a.sccDay.sccTime??0))return barbsFace(a,d,edge);
  const first=d.die(20);
  return edge>0?Math.max(first,d.die(20)):edge<0?Math.min(first,d.die(20)):first;
}
export function namedFace(day,e,face,mod,dc,options={}){
  if(!on(day)||!day.canBarb||face+mod<dc)return face;
  return sccSuccess(day,{kind:'save',target:e,board:e?.board,face,success:true,hostile:true,
    urgent:e?.hp>0&&e?.m?.cr>=day.lv/2,test:n=>n+mod>=dc,...options});
}
export function savedAfter(day,e,face,mod,dc,options={}){
  day.sccReversedSave=null;
  return namedFace(day,e,face,mod,dc,options)+mod>=dc;
}
export function leg(day,e){if(on(day))usedLegendary(day,e);}
export function attackPet(day,enemy,pet,face,ids){
  const m=enemy.m,hit=f=>f===20||f!==1&&f+m.hit>=pet.ac;
  if(!on(day)||!day.canBarb||!hit(face))return face;
  const expected=m.dice.reduce((v,[n,s,b])=>v+n*(s+1)/2+b,0);
  const max=pet.maxHP??day.party[pet.owner]?.p.publication?.chassis?.pet?.hp??pet.hp;
  if(face!==20&&pet.hp>max*.5&&expected<pet.hp*.25)return face;
  return sccSuccess(day,{kind:'attack',target:enemy,board:enemy.board,ids,face,success:true,hostile:true,
    critical:face===20,urgent:expected>=pet.hp*.55,turnOwner:-1,test:hit});
}
export function opposed(day,a,e,d,ownMod,foeMod){
  const test=ownFace(a,d)+ownMod,face=day.r.die(20);
  // A tie retains the status quo. A genuine enemy success is needed to trigger.
  const lower=face+foeMod>test?namedFace(day,e,face,foeMod,test+1,{kind:'check',turnOwner:a.sccIndex}):face;
  return test>lower+foeMod;
}
export function encounterTick(day){
  // Preserve the ordinary reset of each actor while recording six actual seconds.
  const before=day.sccTime??0;day.tick();day.sccTime=before+6;
}
export function inReach(day,actor,ids,feet,perform){
  if(!on(day))return perform();
  const old=[day.sccLocal,day.canBarb,day.sccTurn,day.sccNext];
  day.sccLocal={actor,ids,feet};day.canBarb=ids.some(i=>barbsAvailable(day.party[i]));
  day.sccTurn=actor;day.sccNext=[...ids.filter(i=>i!==actor),actor];
  try{return perform();}finally{[day.sccLocal,day.canBarb,day.sccTurn,day.sccNext]=old;}
}
export function scopedEvent(day,e){
  const scope=day.sccLocal;if(!scope||e.ids)return e;
  const distance=Number.isFinite(scope.feet)?scope.feet:e.authenticatedRange;
  if(!Number.isFinite(distance))return {...e,ids:[]};
  return {...e,ids:scope.ids,distance,alliesTogether:true};
}
export const guaranteedRange = {
  'Command':60,'Mind Sliver':60,'Sacred Flame':60,'Vicious Mockery':60,
  'Toll the Dead':60,'Poison Spray':30,'Hold Person':60,'Fear':30,
  'Burning Hands':15,'Thunderwave':30,'Spirit Guardians':15,'Spirit Shroud':10,
  'Blight':30,'Harm':60,'Disintegrate':60,'Divine Word':30,
  'Word of Radiance':5,'Arms of Hadar':10,'Earth Tremor':10,'Sword Burst':5,
  'Cone of Cold':60,'Destructive Wave':30
};

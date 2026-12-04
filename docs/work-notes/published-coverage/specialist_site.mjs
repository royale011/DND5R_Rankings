import * as splicer from './specialist_splicer.mjs';
import * as disease from './specialist_disease.mjs';
export {splicer,disease};
export function setup(day,foes,opt){
  const entries=opt.ids.filter(i=>splicer.enrolled(day.party[i])||disease.enrolled(day.party[i]));
  if(!entries.length){delete day.specialistSite;return;}
  const previous=day.specialistSite?.serial||0;
  const allyX=day.party.map((a,i)=> a.away?NaN:0);
  day.specialistSite={serial:previous+1,foes,reach:opt.reach,rounds:opt.rounds,air:!!opt.air,pursuit:!!opt.pursuit,
    spacing:Number.isFinite(opt.spacing)?opt.spacing:opt.choke||day.recordArea?5:undefined,allyX};
}
export function start(day,index,foes,h){
  if(!day.specialistSite)return;
  // Finalise the previous opponent's end turn before starting any other actor.
  const end=day.specialistEnd;
  if(end){if(end.hp>0)disease.enemyEnd(day,end,h);splicer.endBlind(end);delete day.specialistEnd;}
  day.specialistActor=index;
  if(index<16)return;
  const e=foes[index-16];if(!e||e.hp<=0)return;
  day.specialistEnd=e;
  disease.enemyStart(day,e,h);
  if(e.hp>0&&splicer.webStart(day,e,h)){e.specialistEscaping=true;}
}
export function updatePosition(day,i,near,e){
  if(!day.specialistSite||day.specialistPositions||e.board?.pos)return;
  const x=day.specialistSite.reach;
  day.specialistSite.allyX[i]=near?Math.max(0,x-5):Math.max(0,x-(day.party[i].windowTargetGap??day.combatReach??x));
}
export function blindActor(a){return a?.special?.splicerBlindUntil!==undefined;}
export function endActor(a){
  if(blindActor(a)&&(a.special.ownerTurns??0)>=a.special.splicerBlindUntil)delete a.special.splicerBlindUntil;
}
export function checkUnderDisease(day,e,spell,owner){
  if(!e.specialistDisease)return {worse:false,better:false};
  return {worse:disease.saveDebuff(e,day.party[owner],spell),
    better:disease.immune(e)&&disease.isCarrier(spell)&&disease.enrolled(day.party[owner])};
}

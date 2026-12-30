// Pure, deliberately limited policy. Unknown spell/invocation effects remain
// candidates outside this lane; private giant HP/work counters never enter it.
export function chooseGiantsAction(v){
 if(!v.own.able)return {kind:'wait'};
 if(v.order.goal==='withdraw')return {kind:'turn',main:'Disengage',bonus:v.own.cunning&&v.own.bonus?{name:'Cunning Action: Dash'}:null,goal:[v.own.point[0],-250],desiredRange:0};
 if(v.order.main==='wait'||v.order.main==='dodge')return {kind:'turn',main:v.order.main==='wait'?'wait':'Dodge',goal:v.own.point};
 const patient=v.allies.filter(a=>a.visible&&a.down&&!a.dead&&a.distance<=60).sort((a,b)=>a.distance-b.distance)[0];
 const bonus=patient&&v.spells.includes('Healing Word')?{name:'Healing Word',target:patient.id}:null;
 const foes=v.foes.filter(f=>f.visible);
 if(!foes.length)return {kind:'turn',main:'Dash',goal:[v.own.point[0],-250],desiredRange:0,bonus};
 const carrier=foes.find(f=>f.holdingFragment),worker=foes.find(f=>f.observedAction==='dig');
 if(v.order.command&&v.spells.includes('Command')){
  const target=carrier??worker??foes.find(f=>f.kind==='Fire Giant');
  if(target&&target.distance<=60)return {kind:'turn',main:'Command',command:v.order.command,target:target.id,bonus:null,goal:v.own.point};
 }
 if(v.own.burning)return {kind:'turn',main:'douse',goal:v.own.point};
 const giants=foes.filter(f=>f.kind==='Fire Giant'&&!f.visiblyLeaving);
 const declared=foes.find(f=>f.id===v.order.target);
 const target=declared??(carrier?[carrier]:giants.length?giants:foes.filter(f=>f.threatensCivilian)).sort((a,b)=>a.distance-b.distance||a.id.localeCompare(b.id))[0]
   ??foes.filter(f=>!f.visiblyLeaving).sort((a,b)=>a.distance-b.distance||a.id.localeCompare(b.id))[0];
 let main='Dodge';
 if(target){
  if(v.spells.includes('Magic Missile')&&target.distance<=120)main='Magic Missile';
  else if(v.spells.includes('Eldritch Blast')&&target.distance<=120)main='Eldritch Blast';
  else if(v.spells.includes('Sacred Flame')&&target.distance<=60)main='Sacred Flame';
  else if(v.spells.includes('Ray of Frost')&&target.distance<=60)main='Ray of Frost';
  else if(v.weapons.includes('Rapier')&&target.distance<=5)main='Rapier';
  else if(v.weapons.includes('Shortbow')&&target.distance<=320)main='Shortbow';
 }
 const dying=v.allies.find(a=>a.visible&&a.down&&!a.dead&&a.distance<=30);
 if(dying&&v.spells.includes('Spare the Dying')&&!bonus)main='Spare the Dying';
 const desired=main==='Rapier'?5:main==='Sacred Flame'||main==='Ray of Frost'?55:
   main==='Magic Missile'||main==='Eldritch Blast'?110:main==='Shortbow'?75:
   v.order.command&&v.spells.includes('Command')?55:
   v.spells.includes('Magic Missile')||v.spells.includes('Eldritch Blast')?110:
   v.spells.includes('Sacred Flame')||v.spells.includes('Ray of Frost')?55:v.weapons.includes('Shortbow')?75:5;
 return {kind:'turn',main,target:main==='Spare the Dying'?dying.id:target?.id??null,bonus,
   goal:target&&target.distance>desired?target.point:v.own.point,desiredRange:desired};
}

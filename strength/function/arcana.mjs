// Modify Magic and Divine Arcana all refer to this actor's Channel Arcana.
// The model sees a new cast only after the original spell payment succeeds.
const selfSpells=new Set(['Shield','Misty Step','Mirror Image','Blink','Blur','False Life','Blade Ward','Armor of Agathys']);
export function active(a){
  return a?.w?.vectorArcana&&a.p.level>=3&&a.p.publication?.form==='Theurgy — Arcana Domain';
}
function trace(a,x){a.w.vectorEvent?.({actor:a.vectorActor??a.p.cls,resource:'Channel Arcana',...x});}
export function begin(a,name,payment){
  if(!active(a)||!payment)return;
  a.vectorCast={name,choice:a.vectorEmpowered===name?'divine':null,seen:new Set()};
  delete a.vectorEmpowered;
  const day=a.sccDay;
  if(day&&selfSpells.has(name))fortify(a,a,day.rd?.[day.party.indexOf(a)]??day.r);
}
export function fortify(a,patient,dice){
  if(!active(a)||!a.vectorCast||a.vectorCast.choice||!a.channel||!patient||patient.dead||!dice)return false;
  // Substituting a THP pool never heals or revives. Avoid replacing an
  // already more valuable shield on this known recipient.
  if((patient.temp??0)>=9+a.p.level)return false;
  const old=patient.temp??0,rolled=dice.sum(2,8)+a.p.level;
  a.channel--;a.spent++;a.vectorCast.choice='fortifying';
  if(rolled>old){patient.temp=rolled;patient.barrierPool=0;}
  trace(a,{action:'Fortifying Spell',target:patient.vectorActor??patient.p?.cls,cost:{channel:1},outcome:{previous_thp:old,thp:patient.temp,rolled}});
  return true;
}
export function saving(a,e,spell){
  const cast=a?.vectorCast;
  if(!active(a)||!cast||cast.name!==spell||!e||e.hp!==undefined&&e.hp<=0||e.m?.type==='object'||e.visible===false||e.invisible||
      a.blinded||a.special?.blinded||a.blind)return null;
  if(cast.seen.has(e))return null;
  cast.seen.add(e);
  return a.channel>0&&!cast.choice?cast:null;
}
export function penalty(a,state,face,mod,dc,dice){
  // The usual table announces success. An unrevealed monster modifier cannot
  // be used to save the charge whenever the reduction could not possibly win.
  if(!state||state!==a.vectorCast||state.choice||!a.channel||face+mod<dc)return 0;
  a.channel--;a.spent++;state.choice='tenacious';
  const n=dice.die(6);
  trace(a,{action:'Tenacious Spell',target:'first saving throw of visible creature',cost:{channel:1},outcome:{face,mod,dc,reduction:n}});
  return n;
}
export function divine(a,name,count,important,attack=false){
  if(!active(a)||a.w.spells[name]?.time?.unit!=='action'||!a.bonus||!a.channel||!important||!attack&&count<2)return 0;
  if(a.sccDay&&a.sccDay.sccTurn!=null&&a.sccDay.party[a.sccDay.sccTurn]!==a)return 0;
  // With two or more opponents, the same spell DC applies to every target.
  a.channel--;a.spent++;a.bonus=false;a.vectorEmpowered=name;
  trace(a,{action:'Divine Arcana',target:'this spell',cost:{channel:1,bonus:1},outcome:{dc_increase:2}});
  return 2;
}

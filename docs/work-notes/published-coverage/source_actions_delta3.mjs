/* Third-wave overlay. Scoped features are inert outside their own published character. */
import * as earlier from './source_actions_delta2.mjs';
export * from './source_actions_delta2.mjs';
const observed=new WeakMap();
const alive=a=>a&&a.hp>0&&!a.dead&&!a.away;
const turn=a=>a.special.ownerTurns??0;
const memo=a=>a.special.deltaThree??={};
function has(a,name){
  if(!a?.p?.publication)return false;let names=observed.get(a.p);
  if(!names){names=new Set(a.p.publication.rules.filter(r=>r.deltaThree).map(r=>r.name));observed.set(a.p,names);}
  return names.has(name);
}
function charge(a,k,limit,n=1){
  const used=a.special.pubUsed??={};if((used[k]??0)+n>limit)return false;
  used[k]=(used[k]??0)+n;a.spent+=n;return true;
}
const die=(d,n)=>d.die(Math.max(1,n));
const pc=(a,index)=>Math.max(1,a.p.stat[index]);
function distance(day,i,j){
  if(day.geometry?.distance)return day.geometry.distance(i,j);
  return i===j?0:(day.combatReach??30)<=30?15:Math.abs(i-j)<=1?25:45;
}
function restKey(a,what){return 's3/rest/'+a.shortCount+'/'+what;}
function heal(a,n){if(!a||a.dead)return;const old=a.hp;a.hp=Math.min(a.p.hp,a.hp+Math.max(0,n));if(a.hp>old){a.stable=false;a.failures=0;a.successes=0;}}
function keyChoice(a,k,defaultOption){
  return a.p.publication.choices?.[k]??defaultOption;
}
function fieldOption(picks,name,value,run){picks.push({name,value,run});}
export function fieldAid(a,dist,missing,main,bonus,d){
  const picks=[earlier.fieldAid(a,dist,missing,main,bonus,d)].filter(Boolean);
  if(!alive(a)||missing<=0)return picks[0]??null;
  if(has(a,'Honeydrenaline')&&bonus&&a.bonus&&dist<=30&&(a.special.pubUsed?.['lr/honey']??0)<pc(a,4)){
    fieldOption(picks,'Honeydrenaline',Math.min(missing,a.p.level),()=>{if(!charge(a,'lr/honey',pc(a,4)))return 0;a.bonus=false;return a.p.level;});
  }
  if(has(a,"Guardian's Wings")&&bonus&&a.bonus&&dist<=2*a.p.speed+10&&!a.used.has(restKey(a,'guardianWings'))){
    const n=a.p.level+a.p.stat[3];
    fieldOption(picks,"Guardian's Wings",Math.min(missing,n),()=>{a.bonus=false;a.used.add(restKey(a,'guardianWings'));return n;});
  }
  return picks.sort((u,v)=>v.value-u.value)[0]??null;
}
export function beforeSkill(day,ids,i,s,dc,opt={}){
  const v=earlier.beforeSkill(day,ids,i,s,dc,opt),a=day.party[i];
  if(!alive(a))return v;
  if(has(a,'Celestial Tattoo')&&keyChoice(a,'celestialTattoo','Comet')==='Comet'&&opt.search&&a.focus>0&&['Perception','Insight','Survival','Medicine','Animal Handling'].includes(s)){
    a.focus--;a.spent++;v.mod+=day.rd[i].die(a.p.level>=17?12:a.p.level>=11?10:a.p.level>=5?8:6);
  }
  if(has(a,'Gunslinger: Trick Shots')&&s==='Intimidation'&&opt.gameWeaponDisplayed&&keyChoice(a,'selectedTricks',['Deadeye Shot','Bullying Shot']).includes('Bullying Shot')&&charge(a,restKey(a,'grit'),pc(a,4)))v.edge++;
  if(has(a,'Poetic Provocation')&&['Intimidation','Persuasion'].includes(s)&&opt.mobOrAntagonisticNegotiation){
    v.mod+=Math.max(0,(a.p.mod.Performance??a.p.stat[5])-(a.p.mod[s]??0));
  }
  return v;
}
export function beforeAction(day,i,foes,near,opt={},helpers={}){
  const a=day.party[i],p=a.p;if(alive(a)&&!opt.extra&&!opt.rod&&p.publication){
    const s=memo(a);
    if(s.start!==turn(a)){
      s.start=turn(a);
      if(has(a,'Monster Tattoo')&&keyChoice(a,'monsterTattoo','Troll')==='Troll'&&a.hp<=p.hp/2)heal(a,5+p.stat[4]);
      if(has(a,'Honeydrenaline')&&a.bonus&&a.hp<p.hp*.55&&charge(a,'lr/honey',pc(a,4))){a.bonus=false;heal(a,p.level);}
    }
    if(has(a,'Evil Eye')&&a.bonus&&!s.evilEye&&foes[0]?.m?.type!=='object'&&(near||day.combatReach<=60)){
      a.bonus=false;s.evilEye={target:foes[0],expires:turn(a)+10};
    }
  }
  return earlier.beforeAction(day,i,foes,near,opt,helpers);
}
export function incomingDamage(day,i,dmg,ctx={}){
  const a=day.party[i],p=a.p,s=memo(a);
  if(dmg<=0||!alive(a))return earlier.incomingDamage(day,i,dmg,ctx);
  if(a.react&&ctx.attack&&has(a,'Ghost Walker')&&charge(a,'lr/ghostWalker',pc(a,4))){a.react=false;dmg=Math.max(0,dmg-p.level);}
  if(has(a,'Shapeshift')&&ctx.type&&s.adaptUntil>turn(a)){
    s.resisted??=[];
    if(s.resisted.includes(ctx.type)&&ctx.alreadyResisted!==true)dmg=Math.floor(dmg/2);
    if(!s.resisted.includes(ctx.type)){s.resisted.push(ctx.type);if(s.resisted.length>3)s.resisted.shift();}
  }
  const ids=day.battleIds??[i];
  for(const j of ids){
    const b=day.party[j];
    if(!alive(b)||!b.react||!has(b,'Manifest Charges')||distance(day,i,j)>30||dmg<=0)continue;
    const st=memo(b),available=st.wand??1,n=Math.min(available,Math.ceil(dmg/3));
    if(n>0){b.react=false;st.wand=available-n;b.spent+=n;dmg=Math.max(0,dmg-3*n);break;}
  }
  return earlier.incomingDamage(day,i,dmg,ctx);
}
export function spellDC(caster,name,originalDC,{singleTarget=false,requiresSave=false,important=false}={}){
  if(!has(caster,'Arcane Battery')||!singleTarget||!requiresSave||!important)return originalDC;
  const st=memo(caster),n=Math.min(3,st.wand??1);st.wand=(st.wand??1)-n;caster.spent+=n;return originalDC+n;
}
export function onLevelledCast(day,caster,rank,dist=30,opts={}){
  earlier.onLevelledCast(day,caster,rank,dist);
  const a=typeof caster==='number'?day.party[caster]:caster;
  if(!alive(a)||!has(a,'Core Wand')||opts.paymentType!=='slot'||opts.hasCoreWand===false)return;
  const s=memo(a);s.wand=Math.min(7,(s.wand??1)+Math.max(1,Math.floor(rank/2)));
}
export function weaponAdjust(day,i,e,near,opt={}){
  const v=earlier.weaponAdjust(day,i,e,near,opt),a=day.party[i];
  if(!alive(a)||!e)return v;
  if(near&&has(a,'Dirty Fighting')&&e.grappledBy===a&&opt.unarmedOrImprovised)v.edge++;
  if(has(a,'Heavensent')&&opt.usesShield)v.flat+=2;
  return v;
}
export function afterStrike(day,i,e,near,res,h={}){
  const a=day.party[i];
  if(alive(a)&&e&&e.m?.type!=='object'&&res.previousHP>e.hp&&!res.rod){
    const amount=res.previousHP-e.hp,p=a.p,d=day.rd[i],x=memo(a);
    if(has(a,'Gnawing Hunger')&&near&&a.temp<amount/2&&charge(a,restKey(a,'gnaw'),pc(a,3))){
      const studied=p.publication.chassis.grimoireTypes?.includes(e.m.type);a.temp=Math.max(a.temp,studied?amount:Math.floor(amount/2));
    }
    if(has(a,'Keeper\'s End')&&e.hp<=0&&res.willingSoulRetention!==false)x.souls=(x.souls??0)+1;
    if(has(a,'Consumptive Knife')&&e.hp<=0&&res.soulKnife){
      const u=a.special.pubUsed??={};u.psi=Math.max(0,(u.psi??0)-2);
    }
    if(near&&e.hp>0&&res.isMeleeWeaponOrUnarmed!==false){
      const pal=(day.battleIds??[i]).map(j=>[j,day.party[j]]).find(([j,b])=>alive(b)&&has(b,'Aura of Fraternity')&&distance(day,i,j)<=(b.p.level>=18?30:10));
      if(pal)h.damage(e,d.sum(res.critical?2:1,4),res.damageType||'mundane');
    }
  }
  earlier.afterStrike(day,i,e,near,res,h);
}
export function allowSneak(a,target,{edge=0,usualOtherCondition=false,movedFeet=0}={}){
  if(has(a,'Never Tell Me the Odds')&&usualOtherCondition)return true;
  const eye=memo(a).evilEye;
  if(has(a,'Evil Eye')&&eye?.target===target&&eye.expires>turn(a)&&edge>=0)return true;
  if(a.p.publication?.rules.some(e=>e.deltaTwo&&e.name==='Ride Them Down')&&movedFeet>=20&&edge>=0)return true;
  return false;
}
export function bodyRecover(a,ordinary){
  if(!has(a,"Keeper's End")||a.dead||a.hp>0||(memo(a).souls??0)<1)return ordinary;
  memo(a).souls--;a.hp=1;a.stable=false;a.failures=0;a.successes=0;return 1;
}
export function extraCantripTargets(a,{isApothecary=false,baseTargets=0,damageType='',visibleInRange=0}={}){
  return has(a,'Chain Reaction')&&isApothecary&&baseTargets===1&&visibleInRange>1&&['acid','cold','fire','lightning','poison'].includes(damageType)?2:baseTargets;
}
export function offerSourceCast(a,n,min=0,opt={}){
  const sp=a?.w?.spells[n];
  if(!sp||!has(a,'Incomprehensible Arcana')||a.rageOn||a.dead||a.hp<=0)return earlier.offerSourceCast(a,n,min,opt);
  const available=earlier.offerSourceCast(a,n,min,opt);if(available)return available;
  if(a.prepared?.has(n)||a.slotTurn&&!opt.offTurn||sp.level===0||sp.level<min||sp.material?.cost&&!opt.material)return null;
  if(typeof opt.allowThisSpell==='boolean'&&!opt.allowThisSpell)return null;
  if(sp.source&&!(a.p.publication?.allowedSpellSources??['PHB','XPHB','XGE','TCE','FRHoF','AU','WoW','RHW','EFA',a.p.publication.source]).includes(sp.source))return null;
  const rank=a.slots.findIndex((v,j)=>v>0&&j+1>=sp.level);
  if(rank<0)return null;
  const price=Math.max(1,Math.floor(sp.level/2)),st=memo(a);
  // Price occurs before the spell resolves. Do not assume continued PC control
  // after six contamination levels. Different setting cures get separate runs.
  if((st.contamination??0)+price>=6)return null;
  return ['deltaContamination',rank+1,n,price];
}
export function paySourceCast(a,n,payment){
  if(payment?.[0]!=='deltaContamination')return earlier.paySourceCast(a,n,payment);
  const st=memo(a);st.contamination=(st.contamination??0)+payment[3];a.slots[payment[1]-1]--;a.spent++;a.slotTurn=true;if(a.w.spells[n]?.conc)a.con=n;return true;
}


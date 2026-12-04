/* Narrow event boundaries for real expansion class resources. */
import {plan,body,alive,left,spend,recover,feature,turn,ownerTurns,gap,allyGap,note,perish,resist} from './parity_pool.mjs';
import * as pug from './parity_pugilist.mjs';
import * as bh from './parity_blood.mjs';
import * as ill from './parity_illrigger.mjs';
import * as psi from './parity_psion.mjs';
import * as kindred from './parity_kindred.mjs';
import * as hound from './parity_hound.mjs';
import * as shape from './parity_shapes.mjs';
import * as other from './parity_other_actions.mjs';
export {pug,bh,ill,psi,kindred,hound,shape,other};

const fieldBinds=new WeakMap();
export function linkParty(day){
 day.parityActive=day.party.some(a=>plan(a)||a.prepared?.has('Psychic Scream')||a.prepared?.has('Shapechange'));
 if(day.parityActive)for(const [i,a] of day.party.entries())fieldBinds.set(a,[day,i]);
}
export function prepareRites(day,minutes){
 if(minutes<1)return;
 for(const [i,a] of day.party.entries()){
   const p=plan(a);
   if(p?.family==='magus'&&a.p.level>=2&&a.policy!==3){other.mysticMark(day,i,a.policy===2?'Aegis':'Enspell');a.bonus=true;}
   if(p?.family!=='bloodHunter'||a.p.level<2||a.policy===2)continue;
   const near=p.primaryNear,w=a.p.publication.weapon[Number(near)];
   if(!w||w.thrown)continue;
   bh.weaponRite(a,w,near,day.rd[i],day);
   // The documented briefing contains multiple rounds. Its Bonus Action is
   // accounted for here before the separate initiative/field turn begins.
   a.bonus=true;
 }
}
export function bind(day,foes,ids=[0,1,2,3],opt={}){
  if(day.parityActive===undefined)linkParty(day);
  if(!day.parityActive)return false;
  day.parityFoes=foes;
  if(opt.newEncounter){
    day.parityGroupSpacing=Number.isFinite(opt.spacing)?opt.spacing:opt.choke||day.recordArea?5:undefined;
    day.parityUrgent=!!opt.urgent;
    for(const i of ids){const a=day.party[i];if(!a)continue;fieldBinds.set(a,[day,i]);pug.onInitiative(a);psi.initiative(a);other.initiative(a);}
    day.parityRounds=opt.rounds??day.parityRounds;
    for(const e of foes)e.parityHasActed=false;
  }
  for(const i of ids){const a=day.party[i];if(a&&plan(a))fieldBinds.set(a,[day,i]);}
  for(const e of foes)if(e.parityDay!==day)Object.defineProperty(e,'parityDay',{value:day,writable:true,configurable:true});
  return true;
}
export function beginTurn(day,index,round,foes,opt={}){
  if(!bind(day,foes,day.battleIds||[index]))return;
  day.parityActor=index;day.parityTurn=(day.at??0)+':'+index;day.parityUrgent=!!opt.urgent;
  if(index>=0&&index<day.party.length&&day.publicSite?.directSunlight){
    kindred.startSunlight(day.party[index],day.rd[index],{directSunlight:true,turnId:day.parityTurn});
  }
  if(index>=16){const e=foes[index-16];if(!e)return;e.parityStarts=(e.parityStarts||0)+1;
    e.parityHasActed=true;
    e.reactionSpent=false;
    if(e.parityProne&&(!e.parityBinding&&!e.parityGrappler)){e.prone=false;e.parityProne=false;}
    if(e.parityGrappler&&(!alive(e.parityGrappler)||gap(day,day.party.indexOf(e.parityGrappler),e,true)>5)){
      delete feature(e.parityGrappler).heldFoe;delete e.parityGrappler;
    }
    if(e.parityBinding&&(ownerTurns(e.parityBinding.a)>=e.parityBinding.until&&!e.parityBinding.repeat||!alive(e.parityBinding.a))){
      delete e.parityBinding;e.publicNoReaction=false;
    }
    if(e.parityScream&&!e.m.condition?.includes('stunned'))e.stopped=Math.max(1,e.stopped||0);
    day.parityEndFoe=e;return;
  }
}
export function actorReady(day,i,foes,opt={}){
 const a=day.party[i];if(!a||!plan(a))return;
 const s=feature(a),t=turn(day,i);if(s.readyStamp===t)return;
 s.readyStamp=t;psi.prepareTurn(day,i,foes,opt);hound.ownerTurn(day,i);ill.startOwn(day,i,foes);other.markTurn(day,i);
 if(bh.isHybrid(a))s.bloodlustTarget=bh.lycanStart(day,i,foes);
}
export function finishFoe(day,h){
 const e=day.parityEndFoe;if(!e)return;delete day.parityEndFoe;
 if(perish(e))return;
 ill.hostileEnd(day,e,h);
 if(e.parityBinding?.repeat&&h.save(e,8+e.parityBinding.a.p.pb+e.parityBinding.a.p.prime,0,false,day.party.indexOf(e.parityBinding.a))){delete e.parityBinding;e.publicNoReaction=false;}
 if(e.parityScream&&h.save(e,e.parityScream.p.dc,3,true,day.party.indexOf(e.parityScream)))delete e.parityScream;
}
export function onRest(a){if(plan(a)){pug.onRest(a,false);bh.onRest(a);psi.rest(a);other.rest(a);}}
export function attackMiss(actor,e,face,bonus,ac){
 if(!actor||!e)return false;
 const pair=fieldBinds.get(actor)||(actor.sccDay?[actor.sccDay,actor.sccIndex]:null);if(!pair)return false;
 const [day,i]=pair;
 return psi.missed(day,i,e,face,bonus,ac)||psi.afterAllyMiss(day,i,face,bonus,ac,'attack')>0;
}
export function savePressure(day,e,dc,attr,magic,i,spell){
 if(!day.parityActive)return dc;
 return dc+ill.enemySave(day,e,attr)+(spell&&magic?psi.savingCast(day,i,e,spell):0);
}
export function afterSpell(a,n,payment){
 const p=fieldBinds.get(a)||(a.sccDay?[a.sccDay,a.sccIndex]:null);
 if(p&&plan(a)?.family==='psion'&&payment)psi.beginCast(p[0],p[1],n);
 if(plan(a)?.family==='magus'&&plan(a).highSurge===n&&payment?.[0]==='free'){
   for(let k=Math.min(4,a.slots.length-1);k>=0;k--)if(a.slots[k]<a.p.slots[k]){a.slots[k]++;break;}
   note(a,'Spell Surge sixth-level cast and slot recovery');
 }
 if(a.p.cls==='Kindred')kindred.paidFree(a,n,payment);
}
export function beforeAction(day,i,foes,near,opt,h){
 if(!bind(day,foes,day.battleIds||[i]))return false;
 const expected=(day.at??0)+':'+i;
 if(day.parityTurn!==expected)beginTurn(day,i,opt.round,foes,opt);
 const a=day.party[i],p=plan(a);day.parityUrgent=!!opt.urgent;
 if(a.p.level>=17&&a.prepared.has('Shapechange')&&shape.action(day,i,foes,near,h,opt))return true;
 if(!p)return false;
 other.prepare(day,i,foes[0],near,opt);
 actorReady(day,i,foes,opt);
 if(p.family==='magus')other.releaseMark(day,i,foes[0],foes,near,h,opt);
 if(p.family==='bloodHunter'&&feature(a).bloodlustTarget){
   const q=feature(a).bloodlustTarget;delete feature(a).bloodlustTarget;
   if(q.ally!==undefined){
     const target=day.party[q.ally],w=bh.adjustWeapon(a,a.p.publication.weapon[1],true);
     if(q.gap<=a.p.speed+5&&h.attack){const hit=h.attack(day.rd[i],w.hit,target.p.ac,0,20);
       if(hit)target.hit(day.rd[i].sum(hit*w.dice,w.die)+w.flat,day.rd[q.ally]);}
   }else if(q.foe&&h.strike&&q.gap<=a.p.speed+5)h.strike(day,i,q.foe,true);
   return true;
 }
 if(p.family==='illrigger')return ill.startMain(day,i,foes,near,h,opt);
 if(p.family==='psion')psi.prepareBattle(day,i,foes[0],near,h,opt);
 if(p.family==='pugilist'){pug.prepare(a,foes,{...opt,rounds:day.parityRounds});return pug.subclassAction(day,i,foes,near,h,opt);}
 if(p.family==='bloodHunter'){bh.shift(a,day,near);if(a.bonus)bh.drink(a);}
 if(p.family==='kindred'&&kindred.hungerAction(day,i,foes,h))return true;
 if(p.family==='kindred'&&day.publicSite?.directSunlight&&kindred.has(a,'Daywalker')&&
     (feature(a).endureUntil??-1)<=ownerTurns(a))kindred.endureRadiance(a);
 if(p.family==='kindred'&&a.bonus&&!feature(a).hungry&&foes[0]?.hp>8)kindred.beginBeast(a);
 return false;
}
export function damageFactor(e,type,old,flags={}){
 const day=e.parityDay;if(!day?.parityActive)return old;
 if(flags.enervating)return 2;
 if(!flags.seal&&flags.attackOrSpell!==false){
   const observed=bh.exposure(day,e,type);if(observed!=null)return observed;
 }
 if(flags.ignoreResistance&&old===.5)return 1;
 if(type==='psychic'&&old===.5&&e.parityRabbit&&ownerTurns(e.parityRabbit.by)<e.parityRabbit.until)return 1;
 return old;
}
export function afterDamage(e,amount,flags,h){
 const day=e.parityDay;if(day?.parityActive){ill.onDamage(day,e,amount,h,flags);if(e.hp<=0)bh.soulOnZero(day,e);}
}
export function beforeInjury(day,i,enemy,type,dmg,ctx,h){
 if(!day.parityActive)return dmg;
 const a=day.party[i];let v=ill.reduceAlly(day,i,enemy,dmg);
 if(ctx.attack){v=pug.counter(day,i,enemy,v,h);v=psi.onIncoming(day,i,enemy,v,h);}
 const mods=[pug.incoming(a,type,v),bh.incoming(a,type,v,ctx),ill.resistance(a,type,v),shape.resistance(a,type,v),other.incoming(a,v,type,ctx)];
 return Math.min(v,...mods);
}
export function afterInjury(day,i,e,was,amount,h,ctx={}){
 if(!day.parityActive||amount<=0)return;
 const a=day.party[i];pug.injured(a,was,amount);bh.injured(a,was);other.afterInjury(a,was);
 if(e){bh.brandedDamage(day,e,i,amount,h.damage);ill.recoil(day,i,e,amount,h);
   if(ctx.attack)ill.counterHit(day,i,e,amount,h);
 }
}
export function afterSkill(day,ids,i,skill,dc,total,opt={}){
 const a=day.party[i],ability=({Arcana:'int',History:'int',Religion:'int',Investigation:'int',Nature:'int',Insight:'wis',Perception:'wis',Medicine:'wis',Survival:'wis',
     Deception:'cha',Performance:'cha',Intimidation:'cha',Persuasion:'cha',Athletics:'str',Stealth:'dex',Acrobatics:'dex',Sleight:'dex'})[skill];
 const result=psi.skill(day,i,skill,total,dc,opt);
 const final=ill.skill(day,i,ability,dc,result,opt.face);
 if(final<dc)kindred.failedTest(a);return final;
}
export function afterSave(day,i,face,mod,dc,ctx={}){
 const a=day.party[i];
 const requiredBonus=psi.precognition(a);mod+=requiredBonus;
 const bump=ill.saveBonus(day,i,face,mod,dc,ctx);let total=face+mod+bump;
 if(a.p.publication?.form==='Telepath'&&a.p.level>=6&&ctx.attribute>=3&&
    (feature(a).bulwarkUntil??0)>ownerTurns(a))total+=day.rd[i].die(body(a).energy?.[1]||6);
 if(total<dc&&plan(a)?.family==='pugilist'&&a.p.level>=14&&spend(a,'moxie',body(a).moxie)){
   total=day.rd[i].die(20)+mod+bump;note(a,'Unbreakable reroll');
 }
 total=total>=dc?total:other.failedSave(day,i,face,total-face,dc,ctx);
 if(total<dc)kindred.failedTest(a);return total;
}
export function move(day,i,dist,options={}){
 const a=day.party[i],p=plan(a);if(!p||!alive(a))return false;
 const n=options.travellers??1,visible=options.destinationVisible!==false&&options.unoccupied!==false;
 if(!visible)return false;
 if(p.family==='psion'&&a.p.publication.form==='Psi Warper'&&a.p.level>=14&&dist<=150&&n<=Math.max(1,a.p.stat[3])&&
     (options.maxBoardingDistance??0)<=30&&options.main!==false&&options.willing!==false&&
     spend(a,'psionicEnergy',body(a).energy[0],4)){note(a,'Mass Teleportation');return true;}
 if(n!==1)return false;
 if(p.family==='illrigger'&&ill.boon(a,'Conflagrant Channel')&&a.bonus&&dist<=a.p.speed+60&&
    feature(a).lastBoon!==turn(day,i)&&spend(a,'seals',body(a).seals)){
   a.bonus=false;feature(a).lastBoon=turn(day,i);note(a,'Conflagrant Channel');return true;
 }
 if(options.needsFlight&&p.family==='bloodHunter'&&dist<=60&&bh.genieFlight(a))return true;
 if(options.allowsBonusDash&&p.family==='pugilist'&&dist<=3*a.p.speed&&a.bonus&&spend(a,'moxie',body(a).moxie)){
   a.bonus=false;note(a,'Stick and Move');return true;
 }
 return false;
}
export function saveEdge(a,attribute,ctx={}){
 let adv=other.saveEdge(a,attribute,ctx)>0,dis=false;
 if(plan(a)?.family==='bloodHunter'){
   if(!feature(a).strangeMetabolism){
     const consumed=feature(a).mutagens??plan(a).mutagensPreActive??[];
     dis=attribute===4&&consumed.includes('Celerity')||attribute===5&&consumed.includes('Sagacity')||
       attribute>=3&&consumed.includes('Cruelty');
   }
   if(attribute===0&&bh.isHybrid(a))adv=true;
 }
 if(plan(a)?.family==='psion'&&attribute===3&&(feature(a).guardUntil??0)>ownerTurns(a))adv=true;
 return adv===dis?0:adv?1:-1;
}
export function reserveNormal(a,half){
 if(!plan(a))return;
 const caps={seals:body(a).seals,moxie:body(a).moxie,maledict:body(a).maledict,psionicEnergy:body(a).energy?.[0],
     risk:body(a).risk?.[0],'lr/conduit':body(a).conduit};
 for(const [key,cap] of Object.entries(caps))if(cap)a.special.pubUsed[key]=cap-half(cap);
 if(!half(1)){a.used.add('parity/hellstorm');a.used.add('parity/majesty');a.used.add('parity/digDeep');a.used.add('parity/fightingSpirit');
   if(plan(a).highSurge)a.used.add(plan(a).highSurge);}
}

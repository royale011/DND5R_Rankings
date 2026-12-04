import * as protection from './residual_protection.mjs';
import * as choices from './residual_choices.mjs';
import * as psi from './residual_psion.mjs';
import * as dread from './residual_dread.mjs';
import {feature,alive,spend,body,gap,ownerTurns,turn} from './parity_pool.mjs';
import {amount as seals,mark as placeSeal} from './parity_illrigger.mjs';
import {changePotions} from './parity_blood.mjs';
export {protection,choices,psi,dread};
export const enabled=a=>!!a?.p?.publication?.residual;
export function setup(d,foes,o){
 if(!o.ids.some(i=>enabled(d.party[i]))){delete d.residualSite;return;}
 d.residualSite={foes,ids:o.ids,reach:o.reach,pursuit:o.pursuit,air:o.air,rounds:o.rounds,
    spacing:Number.isFinite(o.spacing)?o.spacing:o.choke||d.recordArea?5:null};
 d.residualStand=d.party.map(()=>0);
 if(o.ids.some(i=>d.party[i].p.publication?.form==='Sanguine Knight')){
   for(const patient of d.party)if(!patient.residualTracksTemp){
     patient.residualTracksTemp=true;let value=patient.temp;
     Object.defineProperty(patient,'temp',{configurable:true,get(){return value;},set(n){
       if(n>value&&patient.special?.parityBloodShield)delete patient.special.parityBloodShield;value=n;
     }});
   }
 }
}
export function position(d,i,e,near){
 if(!d.residualSite||d.residualPositions||e.board?.pos)return;
 const site=d.residualSite;
 d.residualStand[i]=near?Math.max(0,site.reach-5):Math.max(0,site.reach-(d.party[i].windowTargetGap??d.combatReach??site.reach));
}
export function start(d,i,foes,h,opt){
 if(!d.residualSite)return;
 if(i>=16){const e=foes[i-16];if(e?.hp>0)protection.presenceStart(d,e,h);return;}
 const a=d.party[i];if(!a||!enabled(a)||!alive(a))return;
 const old=feature(a).mutableChoice;if(old&&feature(a).mutableUntil<=ownerTurns(a))delete feature(a).mutableChoice;
}
export function afterReady(d,i,e,options){
 const a=d.party[i];if(!enabled(a)||!e)return;
 if(a.p.publication.form==='Metamorph')psi.mutable(d,i,{type:e.m.printedType||e.m.attackType||'bludgeoning',dash:!options.near});
 if(a.p.publication.form==='Street Saint'&&d.residualSite.rounds>1&&(d.battleIds||[]).some(j=>j!==i&&alive(d.party[j])&&
    Number.isFinite(protection.distance(d,i,j))&&protection.distance(d,i,j)<=10)){
   const type=e.m.printedType||'mundane';
   if(['piercing','slashing','bludgeoning','mundane'].includes(type))protection.saintField(d,a,e,5,true);
 }
 protection.saintReady(d,i);
}
export function beforeAction(d,i,foes,near,opt,h){
 const a=d.party[i];if(!d.residualSite||!enabled(a)||!foes.length)return false;
 const e=foes[0],tag=a.p.publication.form;
 if(a.p.cls==='Gunslinger')choices.biteBullet(d,a);
 if(tag==='Architect of Ruin')choices.mendPacts(d,a);
 if(tag==='Order of the Mutant'&&feature(a).mutagens?.length){
   if(a.hp<a.p.hp*.45)choices.exalted(d,a,'Reconstruction',changePotions);
   if((feature(a).rebuildUntil||0)>ownerTurns(a)&&feature(a).mutagens?.includes('Reconstruction')&&a.hp<a.p.hp/2&&
      feature(a).rebuildStamp!==ownerTurns(a)){feature(a).rebuildStamp=ownerTurns(a);a.hp=Math.min(a.p.hp,a.hp+a.p.pb);}
   if(opt.urgent||e.m.cr>=a.p.level/2)choices.ignoreSide(d,a);
 }
 if(tag==='Hellspeaker'){
   if(choices.charmEnemy(d,i,e)&&placeSeal(d,i,e,'bonus')&&spend(a,'lr/Charm Enemy',Math.max(1,a.p.stat[5]))){
     if(!h.save(e,8+a.p.pb+a.p.stat[5],5,true,i,{hard:true}))e.residualCharm=a;
     globalThis.residualEvent?.(d,a,'Charm Enemy');
   }else choices.beginDeal(d,i);
 }
 if(tag==='Piss and Vinegar')choices.salt(d,i,foes,h);
 if(tag==='Hand of Dread'){dread.mark(d,i,e,opt);if(dread.blast(d,i,foes,near,h))return true;}
 if(tag==='Psi Warper')psi.teleportStrike(d,i,foes,near,h,opt);
 return false;
}
export function travel(d,i,dist,number,ctx={}){
 const a=d.party[i];if(!enabled(a)||number!==1||dist<=2*a.p.speed&&!ctx.flight||dist>3*a.p.speed+15||!alive(a))return false;
 if(choices.payDash(d,a,dist,number,ctx.ground))return true;
 if(a.p.publication.form==='Metamorph'&&a.p.level>=10&&a.p.mode==='救援'&&!ctx.flight){
   const old=psi.choice(a),step=psi.mutable(d,i,{dash:true,activate:true});
   if(step?.name==='Superior Stride'&&dist<=(a.p.speed+5)*3&&a.bonus){a.bonus=false;return true;}
   if(step?.name==='Superior Stride'&&dist<=(a.p.speed+5)*2)return true;
 }
 if(a.p.publication.form==='Psi Warper'&&a.bonus&&!ctx.noTeleport&&dist<=2*a.p.speed+30){
   const q=a.can('Misty Step');if(q&&['free','psiMisty','slot'].includes(q[0])){
     a.bonus=false;a.pay('Misty Step',q);globalThis.residualEvent?.(d,a,'Misty Step movement');return true;
   }
 }
 if(a.p.publication.residualDread&&a.bonus&&a.p.mode==='拳套进攻'&&a.p.level>=6&&dist<=a.p.speed*2+30&&!ctx.noTeleport){
   const q=a.can('Misty Step');if(q){a.bonus=false;a.pay('Misty Step',q);return true;}
 }
 return false;
}
export function socialPotion(d,a,skill,pre){
 if(!enabled(a)||a.p.publication.form!=='Order of the Mutant'||!['Persuasion','Deception','Intimidation','Performance'].includes(skill))return 0;
 const state=feature(a);
 if(pre&&a.p.level>=18&&!state.mutagens?.includes('Alluring'))choices.exalted(d,a,'Alluring',changePotions);
 return Number(!!state.mutagens?.includes('Alluring'));
}
export function protectedPacket(d,i,foe,value,type,physical,attack,already,h){
 const a=d.party[i];if(!d.residualSite||!a)return {value,already};
 const immune=choices.mutant(a,type);
 if(immune)return {value:0,already:true};
 if(!already&&(psi.resist(a,type)||protection.reduceParty(d,i,type,10,false)===5)){value=Math.floor(value/2);already=true;}
 if(a.special?.parityBloodShield)protection.activeBloodShield(d,a);
 return {value,already};
}
export function fieldProtect(d,q,id,c,gap,pre){
 const a=d.party[0];
 if(!enabled(a)||a.p.publication.form!=='Street Saint'||id===1)return;
 const type=c?q.attackType:q.saveType;
 if(['piercing','slashing','bludgeoning','mundane'].includes(type)&&gap<=10)protection.saintField(d,a,q,gap,!pre);
}
export function fieldDeal(d,a,c,edge){
 if(a.p.publication?.form!=='Hellspeaker'||a.p.level<11||!alive(a)||!a.bonus||
     !spend(a,'lr/Lets Make a Deal',a.p.pb))return {edge,plus:0};
 a.bonus=false;globalThis.residualEvent?.(d,a,'field prepared willing ally deal');return {edge:true,plus:a.p.pb};
}
export function guardianStance(d,i,foe,flags){
 const a=d.party[i],other=d.parityFoes?.find(e=>e!==foe&&e.hp>0&&e.parityGrappler===a);
 if(!enabled(a)||a.p.publication.form!=='Squared Circle'||a.p.level<6||!other)return null;
 return {cover:2,held:other};
}

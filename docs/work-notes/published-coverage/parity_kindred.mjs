import {plan,body,alive,spent,left,spend,ledger,feature,ownerTurns,note,gap,allyGap,size} from './parity_pool.mjs';
const kindred=a=>a?.p?.cls==='Kindred';
export const has=(a,name)=>kindred(a)&&!!plan(a)?.feats?.includes(name);
export function blood(a){return kindred(a)?Math.max(0,Math.min(body(a).blood||0,Math.floor((body(a).blood||0)/2)-spent(a,'blood'))):0;}
export function useBlood(a,n=1){if(blood(a)<n)return false;ledger(a).blood=spent(a,'blood')+n;a.spent++;return true;}
export function gainBlood(a,n=1){const actual=Math.min(n,(body(a).blood||0)-blood(a));ledger(a).blood=spent(a,'blood')-actual;return actual;}
export function canLongRest(a,d){
 if(!kindred(a)||blood(a)>0)return true;
 return has(a,'Daywalker')&&d.die(20)+a.p.save[2]>=12;
}
export function keepBlood(a,before){if(kindred(a))ledger(a).blood=Math.floor((body(a).blood||0)/2)-before;}
export function endureRadiance(a){
 if(!alive(a)||!has(a,'Daywalker')||!a.bonus||!useBlood(a))return false;
 a.bonus=false;feature(a).endureUntil=ownerTurns(a)+10;note(a,'Daywalker Endure Radiance');return true;
}
export function applyDamage(a,d,amount,type,opt={}){
 const oldHP=a.hp,oldTemp=a.temp||0;
 let resisted=!!opt.alreadyResisted;
 if(kindred(a)){
   if(opt.sunlight&&has(a,'Daywalker'))amount=Math.max(0,amount-2);
   const barrier=a.barrierPool>0&&a.temp===a.barrierPool;
   if(!resisted&&(barrier||has(a,'Hardened Skin')&&type===plan(a).hardenedResistance)){
     amount=Math.floor(amount/2);resisted=true;
   }
   if(type==='fire'||type==='radiant'&&(feature(a).endureUntil??-1)<=ownerTurns(a))amount*=2;
 }
 a.hit(amount,d,resisted);
 if(kindred(a)&&oldHP>0&&a.hp<=0&&(type==='fire'||type==='radiant'||opt.beheaded)){a.dead=true;a.stable=false;}
 if(kindred(a)&&opt.woodenPiercing&&(opt.critical||a.hp<=0))feature(a).staked=true;
 return {hp:Math.max(0,oldHP-a.hp),temp:Math.max(0,oldTemp-(a.temp||0)),damage:amount,dead:!!a.dead};
}
export function startSunlight(a,d,{directSunlight=false,turnId=ownerTurns(a)}={}){
 if(!kindred(a)||!directSunlight||a.dead)return {hp:0,temp:0,damage:0,dead:!!a?.dead};
 const st=feature(a);if(st.lastSolar===turnId)return {hp:0,temp:0,damage:0,dead:!!a.dead};
 st.lastSolar=turnId;const result=applyDamage(a,d,5,'radiant',{sunlight:true});
 note(a,'Kindred direct sunlight');return result;
}
export function beginBeast(a){
 if(!kindred(a)||!alive(a)||!a.bonus||feature(a).hungry||!spend(a,'sr/theBeast',a.p.pb))return false;
 a.bonus=false;feature(a).beastUntil=ownerTurns(a)+1;note(a,'The Beast');return true;
}
export function beastAdvantage(a){return kindred(a)&&alive(a)&&(feature(a).beastUntil??-1)>ownerTurns(a);}
export function failedTest(a){
 if(!beastAdvantage(a))return;
 const st=feature(a);
 if(useBlood(a)){note(a,'Hunger Sated');return;}
 if(has(a,'Self-Control')&&a.react&&spend(a,'lr/selfControl',Math.max(1,a.p.stat[4]))){a.react=false;return;}
 st.hungry=ownerTurns(a)+10;note(a,'Bloodlust');
}
export function checkEdge(a,skill){
 if(!kindred(a))return 0;
 const st=feature(a);
 if(has(a,'Touch of Darkness')&&skill==='Stealth')return 1;
 if(has(a,'Forceful Presence')&&['Persuasion','Intimidation','Performance'].includes(skill)){
   if((st.aweUntil??0)<=ownerTurns(a)&&a.bonus&&spend(a,'lr/kindredAwe',a.p.pb)){
     a.bonus=false;st.aweUntil=ownerTurns(a)+100;note(a,'Forceful Presence');
   }
   return st.aweUntil>ownerTurns(a)?1:0;
 }
 return 0;
}
const edible=e=>e?.m?.hasBlood??!['construct','elemental','ooze','plant','undead','object'].includes(e?.m?.type);
export function feed(a,target,d,{distance=5,willing=false,condition='',donorHitDie=false,action=true}={}){
 if(!kindred(a)||!alive(a)||distance>5||!target||!action||!willing&&!['charmed','incapacitated','grappled','paralyzed','restrained','stunned','unconscious'].includes(condition)||
    target.m&&!edible(target))return false;
 const k=size(target)||'M',limit={T:0,S:1,M:3,L:5,H:7,G:10}[k]??3;
 const source=target.special??target,used=source.parityBloodGiven||0;
 let removed=0,take=0;
 if((willing||condition==='charmed')&&donorHitDie&&target.hd>0){
   target.hd--;removed=d.die(target.hitDieFaces||8);take=1;
 }else{
   const n=body(a).feed?.[0]||1;
   for(let j=0;j<n;j++){
     let v=d.die(6);
     if(a.p.level>=14&&v<4)v=d.die(6);
     removed+=v;take+=Number(v===6);
   }
   removed=Math.max(1,removed+a.p.stat[2]);
 }
 const maximum=target.p?.hp??target.parityMaxHP??target.m.hp,after=Math.max(0,maximum-removed);
 if(!after)take++;
 if(target.p)target.p={...target.p,hp:after};else target.parityMaxHP=after;
 target.hp=Math.min(target.hp,after);if(!after&&target.p)target.dead=true;
 const points=Math.max(0,Math.min(take,limit-used));source.parityBloodGiven=used+points;gainBlood(a,points);
 delete feature(a).hungry;note(a,'Feed lowers true maximum');return true;
}
export function hungerAction(day,i,foes,h){
 const a=day.party[i];if(!kindred(a)||!alive(a))return false;
 const st=feature(a);if(!st.hungry||st.hungry<=ownerTurns(a)){delete st.hungry;return false;}
 const candidates=foes.filter(e=>e.hp>0&&e.sight!==false&&edible(e)).map(e=>({target:e,dist:gap(day,i,e,false)}));
 for(const [j,ally] of day.party.entries())if(i!==j&&alive(ally))candidates.push({target:ally,dist:allyGap(day,i,j)});
 if(!candidates.length)return true;
 const near=Math.min(...candidates.map(v=>v.dist)),closest=candidates.filter(v=>v.dist===near);
 const prey=closest[day.rd[i].die(closest.length)-1];
 if(st.hungryHold===prey.target&&prey.dist<=5){feed(a,prey.target,day.rd[i],{condition:'grappled'});return true;}
 if(prey.dist<=a.p.speed+5){
   const dc=8+a.p.pb+a.p.stat[0],mod=prey.target.m?Math.max(prey.target.m.save[0],prey.target.m.save[1]):Math.max(prey.target.p.save[0],prey.target.p.save[1]);
   if(day.r.die(20)+mod<dc){st.hungryHold=prey.target;if(prey.target.m)prey.target.parityGrappler=a;}
 }
 return true;
}
export function innate(a,n){
 if(!kindred(a))return null;
 const allowed=n==='Command'&&has(a,'Mind Tricks')||n==='Charm Person'&&has(a,'Convincing Thoughts');
 return allowed&&left(a,'lr/kindredFeat/'+n,a.p.pb)>0?['kindredFeat',1]:null;
}
export function paidFree(a,n,charge){
 if(!kindred(a)||!['free','kindredFeat'].includes(charge[0])||!innate(a,n))return;
 const k='lr/kindredFeat/'+n;ledger(a)[k]=spent(a,k)+1;note(a,'Kindred feat '+n);
}

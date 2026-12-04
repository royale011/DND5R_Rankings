import {plan,body,alive,spent,left,spend,recover,feature,turn,ownerTurns,gap,allyGap,subset,
        note,perish,size,resist} from './parity_pool.mjs';
const ill=a=>plan(a)?.family==='illrigger';
export const boon=(a,n)=>ill(a)&&plan(a).boons.includes(n);
export const pool=a=>body(a).seals||0;
const contract=(a,n)=>ill(a)&&a.p.level>=3&&plan(a).contract===n;
const capDC=a=>8+a.p.pb+a.p.stat[5];
const majors=a=>ill(a)&&(feature(a).majestyUntil??-1)>ownerTurns(a);
function burns(a,e){return e?.paritySeals?.get(a)||[];}
export function amount(a,e){return burns(a,e).filter(v=>v>ownerTurns(a)).length;}
function reset(a,e,values){(e.paritySeals??=new Map()).set(a,values);}
function take(a,e,n){const v=burns(a,e).filter(x=>x>ownerTurns(a));if(v.length<n)return false;reset(a,e,v.slice(n));return true;}
function availableBoon(a,day,i){return feature(a).lastBoon!==turn(day,i);}
function commitBoon(a,day,i,name){feature(a).lastBoon=turn(day,i);note(a,name);}
export function mark(day,i,e,reason='weapon',n=1){
 const a=day.party[i],st=feature(a),stamp=turn(day,i);
 if(!ill(a)||!alive(a)||!e||e.hp<=0||e.m.type==='object'||gap(day,i,e,reason==='weapon'&&st.lastNear)>30||!left(a,'seals',pool(a)))return false;
 if(reason!=='hellMage'&&(st.placed===stamp||day.parityActor!==i))return false;
 if(reason==='bonus'&&(!a.bonus||e.sight===false))return false;
 const quantity=Math.min(n,left(a,'seals',pool(a)));
 if(!spend(a,'seals',pool(a),quantity))return false;
 if(reason==='bonus')a.bonus=false;
 if(reason!=='hellMage')st.placed=stamp;
 reset(a,e,[...burns(a,e).filter(x=>x>ownerTurns(a)),...Array(quantity).fill(ownerTurns(a)+10)]);
 st.lastTarget=e;note(a,'Baleful Interdict '+reason);return true;
}
export function transfer(day,i,from,to,within){
 const a=day.party[i],st=feature(a);
 if(!ill(a)||!alive(a)||!a.bonus||from.hp>0||to.hp<=0||to.sight===false||within>30||!amount(a,from))return false;
 const v=burns(a,from).filter(v=>v>ownerTurns(a));
 reset(a,to,[...burns(a,to),...v]);reset(a,from,[]);a.bonus=false;st.lastTarget=to;note(a,'Move surviving seals');return true;
}
function canBurn(day,i,a,e){return alive(a)&&!a.incapacitated&&!a.special?.incapacitated&&!a.stunned&&!a.paralyzed&&
  e.sight!==false&&gap(day,i,e,feature(a).lastNear)<=30&&amount(a,e)>0;}
function typedFactor(a,e,ty){return e.m.immune?.includes(ty)?0:a.p.level>=14?1:resist(e.m,ty);}
function pickSealType(a,e){return typedFactor(a,e,'fire')>typedFactor(a,e,'necrotic')?'fire':'necrotic';}
function rollSeals(a,e,n,d,double=false){
 const dice=(body(a).sealDice?.[0]||1)*n*(double?2:1),faces=body(a).sealDice?.[1]||6;
 let raw=0;
 for(let j=0;j<dice;j++){
   let f=d.die(faces);if(f<=2&&boon(a,"Hell's Assassin (Passive)"))f=d.die(faces);raw+=f;
 }
 if(boon(a,'Axiomatic Seals (Passive)'))raw+=n*Math.max(1,a.p.stat[5]);
 return raw;
}
export function burn(day,i,e,n,h,options={}){
 const a=day.party[i];if(!ill(a)||!canBurn(day,i,a,e)||!take(a,e,n))return 0;
 const d=day.rd[i],ty=pickSealType(a,e),face=rollSeals(a,e,n,d,options.double);
 const dealt=h.damage(e,face,ty,'self',{seal:true,ignoreResistance:a.p.level>=14,owner:i});
 note(a,'Burn seals after actual damage');
 if(contract(a,'Sanguine Knight')&&dealt>0&&!['construct','undead'].includes(e.m.type)){
   const friend=day.party.map((v,j)=>({v,j})).filter(q=>q.j!==i&&alive(q.v)&&allyGap(day,i,q.j)<=30)
     .sort((u,v)=>u.v.temp-v.v.temp||u.v.hp/u.v.p.hp-v.v.hp/v.v.p.hp)[0]?.v;
   if(friend&&dealt>friend.temp){friend.temp=dealt;friend.special.parityBloodShield={owner:a,initial:dealt};note(a,'Exsanguinate');}
 }
 if(availableBoon(a,day,i)){
   const neighbors=subset(day,e,5);
   if(boon(a,'Unleash Hell')&&a.react&&dealt>0&&neighbors.length&&(neighbors.length>=2||day.parityUrgent)){
     a.react=false;commitBoon(a,day,i,'Unleash Hell');
     for(const q of neighbors){
       const saved=h.save(q,capDC(a),1,true,i);
       h.damage(q,saved?Math.floor(dealt/2):dealt,ty,'self',{seal:true,owner:i});
     }
   }else if(boon(a,'Bedevil')&&e.hp>0){
     e.parityBedevil={by:a,until:(e.parityStarts||0)+1};
     commitBoon(a,day,i,'Bedevil');
   }else if(boon(a,'Soul Eater')&&a.temp<a.p.level){
     a.temp=a.p.level;commitBoon(a,day,i,'Soul Eater');
   }
 }
 return dealt;
}
export function onDamage(day,e,amountDealt,h,options={}){
 if(!day||!e?.paritySeals?.size||amountDealt<=0||options.seal||e.hp<=0)return;
 for(const [a] of e.paritySeals){
   const i=day.party.indexOf(a);if(i<0||!canBurn(day,i,a,e))continue;
   let n=amount(a,e);
   // Declared contracts can retain one mark for the next ally save, next
   // melee attack, or countermagic, including when a different creature hit.
   const preserve=!day.parityUrgent&&day.parityActor===i&&e.hp>30&&
     (contract(a,'Shadowmaster')||boon(a,'Spellbreaker')&&e.m.spellcaster||boon(a,'Incontrovertible (Passive)')||boon(a,'Hellish Frenzy'));
   if(preserve)n--;
   if(n)burn(day,i,e,n,h);
 }
}
export function preStrike(day,i,e,near){
 const a=day.party[i];if(!ill(a))return {edge:0,crit:20};
 const st=feature(a);st.lastNear=near;
 let edge=0,crit=20;
 if(amount(a,e)){
   const stamp=turn(day,i);
   if(contract(a,'Shadowmaster')&&st.shadowFirst!==stamp){edge++;st.shadowFirst=stamp;}
   if(boon(a,"Dispater's Supremacy (Passive)"))crit=18;
   if(contract(a,'Hellspeaker')&&e.hp>=15&&!spent(a,'sr/invokeHell')&&spend(a,'sr/invokeHell',1)){
     edge++;st.honeyTarget=e;note(a,'Honey-Sweet Blades');
   }
 }
 return {edge,crit};
}
export function beforeHit(day,i,e,hit,near,h){
 const a=day.party[i];if(!ill(a))return hit;
 const st=feature(a);let result=hit;
 if(st.honeyTarget===e){delete st.honeyTarget;if(hit)result=2;}
 if(!hit)return 0;
 // On-hit placement precedes the separate non-seal damage trigger. It must
 // be possible to put a seal on a target even if the weapon damage is absorbed.
 if(amount(a,e)===0||!day.parityUrgent)mark(day,i,e,'weapon');
 if(result!==2&&near&&contract(a,'Painkiller')&&a.p.level>=15&&a.react&&
    canBurn(day,i,a,e)&&e.hp>=15&&spend(a,'lr/deathstrike',a.p.pb)){
   a.react=false;burn(day,i,e,1,h,{double:true});result=2;note(a,'Deathstrike');
 }
 return result;
}
export function weaponDamage(day,i,e,near,crit,edge,dark,d){
 const a=day.party[i];if(!ill(a))return [];
 const out=[],st=feature(a),stamp=turn(day,i);
 if(a.p.level>=11)out.push([d.sum(crit*(majors(a)?2:1),8),plan(a).terrorType]);
 if(near&&edge>0&&contract(a,'Shadowmaster')&&amount(a,e)&&st.shadowDamage!==stamp){
   const die=a.p.level>=15?8:4,extra=dark?(a.p.level>=15?2:1):0;
   out.push([d.sum(crit*(a.p.pb+extra),die),'slashing']);st.shadowDamage=stamp;
 }
 return out;
}
export function enervate(a,n,e,rank,expected){
 if(!contract(a,'Architect of Ruin')||rank<1||!a.p.releasable?.has(n)||!a.prepared.has(n)||
   !e||e.m.type==='object'||expected<15||!left(a,'seals',pool(a))||!left(a,'sr/invokeHell',1))return false;
 spend(a,'seals',pool(a));spend(a,'sr/invokeHell',1);note(a,'Enervating Spell');return true;
}
export function spellblade(a,n,near){
 if(!near||!contract(a,'Architect of Ruin')||!a.p.releasable?.has(n)||!left(a,'sr/invokeHell',1))return false;
 spend(a,'sr/invokeHell',1);note(a,'Spellblade');return true;
}
export function startMain(day,i,foes,near,h,options={}){
 const a=day.party[i];if(!ill(a)||!alive(a))return false;
 const e=foes.find(z=>!perish(z));if(!e)return false;
 const st=feature(a);st.lastNear=near;
 const dist=gap(day,i,e,near);
 if(contract(a,'Sanguine Knight')&&a.bonus&&left(a,'sr/invokeHell',1)){
   const patients=day.party.map((v,j)=>({v,j})).filter(q=>!q.v.dead&&!q.v.away&&q.v.hp<q.v.p.hp&&allyGap(day,i,q.j)<=30);
   if(patients.some(q=>q.v.hp===0)||patients.reduce((v,q)=>v+q.v.p.hp-q.v.hp,0)>=2*a.p.level){
     spend(a,'sr/invokeHell',1);a.bonus=false;let hp=5*a.p.level;
     for(const {v} of patients.filter(q=>q.v.hp===0)){if(!hp)break;v.hp=1;v.stable=false;v.failures=0;v.successes=0;hp--;}
     for(const {v} of patients.sort((u,v)=>u.v.hp/u.v.p.hp-v.v.hp/v.v.p.hp)){const n=Math.min(hp,v.p.hp-v.hp);v.hp+=n;hp-=n;}
     note(a,'Embolden Allies shared across actual patients');
   }
 }
 if(a.p.level>=20&&!a.used.has('parity/hellstorm')&&dist<=150&&e.sight!==false){
   const targets=subset(day,e,50),dc=capDC(a);
   const modes=[['Inferno','fire','necrotic',1],['Pestilence','poison','necrotic',2],['Darkness','cold','cold',2]];
   const score=mode=>targets.reduce((sum,q)=>{
     const fail=Math.max(0,Math.min(1,(dc-q.m.save[mode[3]]-1)/20));
     const damaging=27.5*(resist(q.m,mode[1])+resist(q.m,mode[2]))*(.5+.5*fail);
     return sum+Math.min(q.hp,damaging);
   },0);
   const mode=modes.reduce((u,v)=>score(u)>=score(v)?u:v);
   const alternative=h.estimate?.(a.p,near,e.m)??12;
   if(score(mode)>Math.max(15,alternative*1.35)&&(options.urgent||targets.length>=2||e.m.cr>=12)){
     a.used.add('parity/hellstorm');a.spent++;
     const raw1=day.rd[i].sum(5,10),raw2=day.rd[i].sum(5,10);
     for(const q of targets){
       const ok=h.save(q,dc,mode[3],true,i);
       h.damage(q,ok?Math.floor(raw1/2):raw1,mode[1]);
       h.damage(q,ok?Math.floor(raw2/2):raw2,mode[2]);
       if(!ok&&mode[0]==='Inferno')q.parityBurningHell={by:a,dc,until:(q.parityStarts||0)+10};
       if(!ok&&mode[0]==='Pestilence'&&!q.m.condition?.includes('poisoned'))q.parityPestilence=(q.parityStarts||0)+10;
       if(mode[0]==='Darkness'&&!q.m.condition?.includes('blinded')){q.parityHellDark={x:q.windowX??q.x,until:(q.parityStarts||0)+10};}
     }
     if(day.recordArea&&targets.length>=2)day.areaAttempted=true;
     note(a,'Master of Hell '+mode[0]);return true;
   }
 }
 if(a.bonus&&a.p.level>=17&&!majors(a)&&!a.used.has('parity/majesty')&&
     (options.urgent&&e.m.cr>=8||options.needsFlight)){
   a.bonus=false;a.used.add('parity/majesty');st.majestyUntil=ownerTurns(a)+100;note(a,'Infernal Majesty');
 }
 if(a.p.level>=14&&a.bonus&&!left(a,'seals',pool(a))&&!a.used.has('parity/superiorSeal')){
   a.bonus=false;a.used.add('parity/superiorSeal');recover(a,'seals',1);note(a,'Superior Interdict');
 }
 if(a.bonus&&dist<=30&&(boon(a,"Dis's Onslaught (Passive)")||!near||contract(a,'Architect of Ruin'))&&mark(day,i,e,'bonus')){
   if(boon(a,'By the Throat')&&['T','S','M','L'].includes(size(e))&&!e.m.condition?.includes('restrained')&&availableBoon(a,day,i)){
     commitBoon(a,day,i,'By the Throat');
     if(!h.save(e,capDC(a),4,true,i))e.parityThroat={by:a,until:ownerTurns(a)+1};
   }
   if(boon(a,"Dis's Onslaught (Passive)")&&h.strike)h.strike(day,i,e,near);
 }
 if(contract(a,'Painkiller')&&h.strike&&e.hp>0&&options.urgent&&left(a,'sr/devastator',1)){
   const ids=(day.battleIds||[]).filter(j=>alive(day.party[j])&&day.party[j].react&&allyGap(day,i,j)<=30&&
      h.canStrike?.(day,j,e,j===i?near:undefined));
   if(ids.length>=2&&spend(a,'sr/devastator',1)){
     h.strike(day,i,e,near);
     for(const j of ids.slice(0,a.p.pb)){
       const target=foes.find(q=>!perish(q));if(!target)break;
       day.party[j].react=false;
       if(!h.reactionCantrip?.(day,j,target))h.strike(day,j,target,j===i?near:gap(day,j,target,false)<=5);
     }
     note(a,'Devastator');return true;
   }
 }
 if(contract(a,'Hellspeaker')&&left(a,'sr/invokeHell',1)&&options.urgent&&dist<=60&&foes.length>=2&&Number.isFinite(day.parityGroupSpacing)){
   const pairs=foes.flatMap(source=>{
     if(perish(source)||source.deafened||source.reactionSpent||source.m.condition?.includes('unconscious')||!source.m.dice?.length||
        !/(bite|claw|sword|mace|club|spear|knife|axe|javelin|hammer|fist|dagger|longbow|bow|tail spike|slam|gore)/i.test(source.m.attack||''))return [];
     const target=subset(day,source,/bow|javelin|spear|tail spike/i.test(source.m.attack)?30:5).find(t=>t!==source);
     return target?[{source,target}]:[];
   }).slice(0,a.p.pb);
   if(pairs.length>=2&&spend(a,'sr/invokeHell',1)){
     for(const {source,target} of pairs){
       if(perish(source)||perish(target)||h.save(source,capDC(a),5,true,i))continue;
       source.reactionSpent=true;const hit=h.attack(day.r,source.m.hit,target.m.ac);
       if(hit)h.damage(target,source.m.dice.reduce((n,[k,m,c])=>n+day.r.sum(hit*k,m)+c,0),source.m.printedType||'bludgeoning');
     }
     note(a,'Turncoat distinct hostile weapon attacks');return true;
   }
 }
 if(a.p.level>=6&&dist<=5&&options.urgent&&a.hp<a.p.hp*.65&&e.hp>12&&resist(e.m,'necrotic')>0){
   const cap=body(a).conduit;
   const n=Math.min(left(a,'lr/conduit',cap),Math.max(1,Math.ceil((a.p.hp-a.hp)/5.5)));
   if(n>0&&5.5*n>(h.estimate?.(a.p,near,e.m)||6)*.8&&spend(a,'lr/conduit',cap,n)){
     const success=h.save(e,capDC(a),2,true,i,{expected:n*5.5}),rolled=day.rd[i].sum(n,10);
     const delivered=h.damage(e,success?Math.floor(rolled/2):rolled,'necrotic','self',{ignoreResistance:true,owner:i});
     a.hp=Math.min(a.p.hp,a.hp+delivered);if(!success&&a.p.level>=11)e.parityConduitExhaust=Math.min(3,(e.parityConduitExhaust||0)+1);
     note(a,'Infernal Conduit Devour');return true;
   }
 }
 return false;
}
export function startOwn(day,i,foes){
 const a=day.party[i];if(!boon(a,'Hellish Frenzy')||!alive(a))return;
 const st=feature(a);if(st.frenzyTurn===turn(day,i))return;
 if(availableBoon(a,day,i)&&foes.some(e=>e.hp>20&&amount(a,e)>0&&gap(day,i,e,false)<=30)&&spend(a,'seals',pool(a))){
   st.frenzyTurn=turn(day,i);st.frenzyUntil=ownerTurns(a)+1;commitBoon(a,day,i,'Hellish Frenzy');
 }
}
export function frenzied(a){return ill(a)&&(feature(a).frenzyUntil??-1)>ownerTurns(a);}
export function counterHit(day,i,e,damage,h){
 const a=day.party[i];
 if(contract(a,'Painkiller')&&alive(a)&&a.react&&e&&e.hp>0&&damage>Math.max(6,a.p.level/2)&&spend(a,'sr/invokeHell',1)){
   a.react=false;
   const saved=h.save(e,capDC(a),4,true,i,{expected:damage});
   h.damage(e,saved?Math.floor(damage/2):damage,'necrotic');note(a,'Punishment');
 }
}
export function vitalize(day,ids,i,dc,skill){
 const target=day.party[i];
 for(const j of ids){
   const a=day.party[j];if(!contract(a,'Sanguine Knight')||!alive(a)||allyGap(day,j,i)>30)continue;
   const st=feature(a);
   if((st.vitalizeUntil??0)<=ownerTurns(a)){
     if(dc<=10+(target.p.mod[skill]||0)||!spend(a,'sr/invokeHell',1))continue;
     st.vitalizeUntil=ownerTurns(a)+10;note(a,'Vitalize');
   }
   return a.p.pb;
 }
 return 0;
}
export function enemySave(day,e,stat){
 const b=e.parityBedevil;if(!b)return 0;
 delete e.parityBedevil;return (e.parityStarts||0)<=b.until?b.by.p.pb:0;
}
export function hasSaveDisadvantage(e,stat){
 return [4,5].includes(stat)&&!![...(e.paritySeals?.keys()||[])].find(a=>boon(a,'Incontrovertible (Passive)')&&amount(a,e));
}
export function hostileEnd(day,e,h){
 const z=e.parityBurningHell;if(!z||perish(e))return;
 if((e.parityStarts||0)>=z.until){delete e.parityBurningHell;return;}
 const i=day.party.indexOf(z.by);
 if(i<0||h.save(e,z.dc,1,true,i)){delete e.parityBurningHell;return;}
 h.damage(e,day.rd[i].die(10),'fire');h.damage(e,day.rd[i].die(10),'necrotic');
}
export function reduceAlly(day,j,e,amount){
 if(!e||amount<=0||e.sight===false)return amount;
 for(const [i,a] of day.party.entries()){
   if(!boon(a,'Abating Seal')||!alive(a)||!a.react||allyGap(day,i,j)>30||!availableBoon(a,day,i)||
        amount<Math.min(8,day.party[j].hp)||!spend(a,'seals',pool(a)))continue;
   a.react=false;commitBoon(a,day,i,'Abating Seal');return Math.max(0,amount-day.rd[i].die(10)-Math.floor(a.p.level/2));
 }
 return amount;
}
export function recoil(day,j,e,amountDealt,h){
 if(!e||amountDealt<=0)return;
 for(const a of e.paritySeals?.keys()||[]){
   if(alive(a)&&a!==day.party[j]&&boon(a,'Blood for Blood (Passive)')&&amount(a,e))h.damage(e,a.p.pb,'necrotic');
 }
}
export function resistance(a,type,qty){return majors(a)&&['cold','fire','necrotic'].includes(type)?Math.floor(qty/2):qty;}
export function healChoice(a,distance,missing,main,bonus,d,current){
 if(!ill(a)||!alive(a)||!missing)return null;
 const options=[];
 if(a.p.level>=6&&main&&distance<=5){
   const cap=body(a).conduit,stock=left(a,'lr/conduit',cap);
   if(stock>0){
     const emergency=current===0;
     const need=emergency?1:Math.max(1,Math.ceil(missing/5.5));
     const safe=emergency?Math.max(1,Math.floor((a.hp+(a.temp||0))/6)):Math.floor((a.hp+(a.temp||0)-1)/8);
     const count=Math.min(stock,need,safe);
     if(count>0)options.push({value:Math.min(missing,5.5*count),run(){
       if(!spend(a,'lr/conduit',cap,count))return 0;
       const total=d.sum(count,10);a.hit(total,d,true);
       if(!a.hp&&!a.dead)a.stable=true;
       note(a,'Infernal Conduit Invigorate');return total;
     }});
   }
 }
 if(bonus&&a.bonus&&contract(a,'Sanguine Knight')&&distance<=30&&left(a,'sr/invokeHell',1)){
   options.push({value:Math.min(missing,5*a.p.level),run(){
     if(!spend(a,'sr/invokeHell',1))return 0;
     a.bonus=false;note(a,'Embolden Allies');return Math.min(missing,5*a.p.level);
   }});
 }
 options.sort((u,v)=>v.value-u.value);return options[0]||null;
}
export function saveBonus(day,i,face,mod,dc,opt={}){
 const a=day.party[i];if(!ill(a))return 0;
 const nearby=Math.min(5,opt.hostileWithin5??0);
 let add=plan(a).mastery==='Inexorable'?nearby:0;
 if(a.p.level>=10&&a.hd>0&&face+mod+add<dc&&dc-face-mod-add<=10){
   a.hd--;const n=day.rd[i].die(10);add+=n;note(a,'Blood Price');
   if(majors(a)&&opt.enemy&&gap(day,i,opt.enemy,false)<=10&&opt.damage)opt.damage(opt.enemy,n,'necrotic');
 }
 return add;
}
export function skill(day,i,ability,dc,result,face){
 const a=day.party[i];if(!boon(a,'Red Cant')||ability!=='cha'||!Number.isFinite(face)||face>9||result>=dc||
    result+10-face<dc||!availableBoon(a,day,i)||!spend(a,'seals',pool(a)))return result;
 commitBoon(a,day,i,'Red Cant');return result+10-face;
}

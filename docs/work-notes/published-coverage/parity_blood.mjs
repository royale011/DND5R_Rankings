import {plan,body,alive,spent,left,spend,recover,feature,ownerTurns,turn,gap,allyGap,note,size,resist} from './parity_pool.mjs';
const blood=a=>plan(a)?.family==='bloodHunter';
const form=a=>a.p.publication.form;
const ghost=a=>a.p.level>=3&&form(a)==='Order of the Ghostslayer';
const lycan=a=>a.p.level>=3&&form(a)==='Order of the Lycan';
const hem=a=>body(a).hemo||4;
export function init(a){
 if(!blood(a))return;
 const st=feature(a);st.mutagens=[...(plan(a).mutagensPreActive||[])];st.rites={};
 if(plan(a).mutagens?.length)st.initialMutagenProfile=a.p;
}
const abilities={Athletics:0,Acrobatics:1,Sleight:1,Stealth:1,Arcana:3,History:3,Investigation:3,Nature:3,Religion:3,
  'Animal Handling':4,Insight:4,Medicine:4,Perception:4,Survival:4,Deception:5,Intimidation:5,Performance:5,Persuasion:5};
function setPotions(a,to){
 const rule=plan(a);if(!rule?.mutagens?.length)return;
 const st=feature(a),origin=st.initialMutagenProfile??a.p,baked=rule.mutagensPreActive||[],original=rule.scoreBeforeMutagen,lv=origin.level;
 if(!original)return;
 const step=3+Number(lv>=11)+Number(lv>=18);
 const diff=(index,potion)=>Math.floor((original[index]+step*Number(to.includes(potion))-10)/2)-Math.floor((original[index]+step*Number(baked.includes(potion))-10)/2);
 const dex=diff(1,'Celerity'),int=diff(3,'Sagacity'),bonus=[0,dex,0,int,0,0],stat=origin.stat.map((v,i)=>v+bonus[i]);
 const prime=rule.hemocraft==='int'?int:0,hemSave=lv>=10?Math.max(1,origin.prime+prime)-Math.max(1,origin.prime):0;
 const speed=(10+5*Number(lv>=15))*(Number(to.includes('Rapidity'))-Number(baked.includes('Rapidity')));
 const arms=origin.publication.weapon.map(w=>({...w,hit:w.hit+dex,flat:w.flat+dex}));
 const mod=Object.fromEntries(Object.entries(origin.mod).map(([n,v])=>[n,v+(bonus[abilities[n]]||0)]));
 a.p={...origin,stat,mod,prime:origin.prime+prime,dc:origin.dc+prime,speed:origin.speed+speed,
       ac:origin.ac+Math.min(2,stat[1])-Math.min(2,origin.stat[1]),
       save:origin.save.map((v,i)=>v+bonus[i]+(i<3?hemSave:0)),publication:{...origin.publication,weapon:arms}};
 st.mutagens=[...to];
}
export function drink(a){
 if(!blood(a)||!alive(a)||!a.bonus||!plan(a).mutagens?.length)return false;
 const st=feature(a),active=st.mutagens??[],next=plan(a).mutagens.find(n=>!active.includes(n));
 if(!next)return false;
 a.bonus=false;setPotions(a,[...active,next]);note(a,'Mutagen '+next);return true;
}
export function stripBeforeLongRest(a){
 if(blood(a)&&feature(a).initialMutagenProfile)a.p=feature(a).initialMutagenProfile;
}
export function knows(a,n){return blood(a)&&plan(a).curses.includes('Blood Curse of '+n);}
export function die(a,d,stamp,low=false){
 const sides=hem(a),first=d.die(sides),st=feature(a);
 if(a.p.level<20||st.hemoRerolled===stamp||(low?first<=(sides+1)/2:first>=(sides+1)/2))return first;
 st.hemoRerolled=stamp;
 const second=d.die(sides);return low?Math.min(first,second):Math.max(first,second);
}
function payLife(a,d,stamp){
 const loss=die(a,d,stamp,true);
 a.hp=Math.max(0,a.hp-loss);a.special.parityLifePaid=(a.special.parityLifePaid||0)+loss;
 if(a.hp===0){a.con='';a.stable=false;}
 return loss;
}
const blooded=e=>e?.m?.hasBlood??(!['construct','ooze','undead','elemental'].includes(e?.m?.type));
export function curse(a,n,e,day,options={}){
 if(!knows(a,n)||!alive(a)||!e||e.m?.type==='object'||!left(a,'maledict',body(a).maledict))return false;
 const amplify=!!options.amplify||!ghost(a)&&!blooded(e);
 if(amplify&&a.hp<=hem(a)&&!options.emergency)return false;
 if(options.action==='bonus'&&!a.bonus||options.action==='reaction'&&!a.react)return false;
 if(!spend(a,'maledict',body(a).maledict))return false;
 if(amplify)payLife(a,day.rd[day.party.indexOf(a)],turn(day,day.party.indexOf(a)));
 if(options.action==='bonus')a.bonus=false;
 if(options.action==='reaction')a.react=false;
 note(a,amplify?n+' amplified':n);
 return true;
}
export function onRest(a){
 if(!blood(a))return;
 const st=feature(a);st.rites={};delete st.hybrid;delete st.hybridCombat;
 if(plan(a).mutagens?.length)setPotions(a,[]);
 delete st.mutagenUntil;
}
export function isHybrid(a){return blood(a)&&!!feature(a).hybrid&&a.hp>0;}
export function adjustWeapon(a,w,near){
 if(!blood(a)||!near||!isHybrid(a))return w;
 const l=a.p.level,mod=a.p.stat[1],bonus=l>=18?3:l>=11?2:l>=7?1:0;
 return {name:'Predatory Strikes',unarmed:true,lycan:true,hit:a.p.pb+mod+bonus,
    flat:mod+(l>=18?3:l>=11?2:1),die:l>=11?8:6,dice:1,type:'slashing',range:5,edge:0,crit:20,primary:false};
}
export function shift(a,day,near){
 if(!blood(a)||!lycan(a)||!near||!a.bonus||isHybrid(a))return false;
 if(a.p.level<18&&!spend(a,'sr/lycanForm',a.p.level>=11?2:1))return false;
 a.bonus=false;feature(a).hybrid=true;note(a,'Hybrid Transformation');return true;
}
export function weaponRite(a,w,near,d,day){
 if(!blood(a)||a.p.level<2||!w)return null;
 if(w.thrown){a.special.rite=null;return null;}
 const st=feature(a),saved=st.rites??={};let ty=saved[w.name];
 if(!ty){
   if(!a.bonus||a.hp<=hem(a)){a.special.rite=null;return null;}
   payLife(a,d,turn(day,day.party.indexOf(a)));a.bonus=false;
   ty=plan(a).riteDefault;saved[w.name]=ty;note(a,'Crimson Rite '+w.name);
 }
 a.special.rite=near;return ty;
}
export function activeRite(a,w){
 if(!blood(a)||!w)return null;
 return feature(a).rites?.[w.name]||null;
}
export function damage(a,e,w,critical,d,day){
 const ty=activeRite(a,w);if(!ty)return [];
 const st=feature(a),t=turn(day,day.party.indexOf(a)),isDawn=ty==='radiant';
 let n=1;
 if(isDawn&&e.m.type==='undead')n++;
 if(ghost(a)&&a.p.level>=11)n++; // operative paragraph says "a creature"
 if(st.markedTarget===e&&st.markedTurn===t)n++;
 let v=0;
 for(let j=0;j<n*critical;j++){
   let h=die(a,d,t);
   if(a.p.publication.patron==='The Fiend'&&ty==='fire'&&h<=2)h=Math.max(h,d.die(hem(a)));
   v+=h;
 }
 if(critical===2&&a.p.level>=20)recover(a,'maledict',1);
 return [[v,ty]];
}
export function brand(a,e,w,amount){
 if(!blood(a)||a.p.level<6||amount<=0||!activeRite(a,w)||e.m.type==='object'||e.hp<=0)return false;
 const st=feature(a);
 if(st.branded===e||!left(a,'sr/brand',1))return false;
 if(!spend(a,'sr/brand',1))return false;
 if(st.branded)delete st.branded.parityBrand;
 st.branded=e;e.parityBrand=a;note(a,'Brand of Castigation');return true;
}
export function brandedDamage(day,e,victim,amount,deal){
 const a=e?.parityBrand;
 if(!a||!alive(a)||amount<=0||feature(a).branded!==e)return;
 const i=day.party.indexOf(a);if(i<0||victim!==i&&allyGap(day,i,victim)>5)return;
 if(victim!==i&&(day.party[victim].away||day.party[victim].blind))return;
 const points=Math.max(1,a.p.prime)*(a.p.level>=13?2:1);
 deal(e,points,'psychic');note(a,'Brand retaliation');
}
export function teleport(day,e,save,deal){
 const a=e?.parityBrand;if(!a||a.p.level<13||feature(a).branded!==e)return true;
 const i=day.party.indexOf(a);if(i<0)return true;
 deal(e,day.rd[i].sum(4,6),'psychic');return save(8+a.p.pb+a.p.prime,4);
}
export function prepareCurse(day,i,e,w,near,ctx={}){
 const a=day.party[i];if(!blood(a)||!a.bonus||gap(day,i,e,near)>30||e.sight===false)return false;
 if(ctx.stop&&knows(a,'Binding')&&(!size(e)||['T','S','M','L'].includes(size(e))||ctx.amplify)){
   const amplify=ctx.amplify||!ghost(a)&&!blooded(e);
   if(!size(e)&&!amplify)return false;
   if(!curse(a,'Binding',e,day,{action:'bonus',amplify}))return false;
   if(!ctx.save(8+a.p.pb+a.p.prime,0)){
     e.parityBinding={a,until:ownerTurns(a)+(amplify?10:1),repeat:amplify};
     e.publicNoReaction=true;
     if(a.p.publication.patron==='The Hexblade')feature(a).hexblade={e,until:ownerTurns(a)+(amplify?10:1)};
   }
   return true;
 }
 if(ctx.urgent&&activeRite(a,w)&&knows(a,'the Marked')&&e.hp>8){
   if(!curse(a,'the Marked',e,day,{action:'bonus'}))return false;
   const st=feature(a);st.markedTarget=e;st.markedTurn=turn(day,i);
   if(a.p.publication.patron==='The Hexblade')st.hexblade={e,until:ownerTurns(a)};
   return true;
 }
 return false;
}
export function hexblade(a,e){
 if(!blood(a)||a.p.publication.patron!=='The Hexblade'||a.special.rite==null)return 0;
 const st=feature(a),q=st.hexblade;if(q?.e!==e||q.until<ownerTurns(a))return 0;
 delete st.hexblade;note(a,'Hexblade Rite Focus');return a.p.pb;
}
export function soulOnZero(day,e){
 if(e.hp>0||['construct','undead','object'].includes(e.m.type))return;
 for(const [i,a] of day.party.entries()){
   if(!knows(a,'the Souleater')||!alive(a)||!a.react||gap(day,i,e,false)>30)continue;
   const slot=a.slots.findLastIndex((n,j)=>n<a.p.slots[j]);
   const amplify=slot>=0&&!a.used.has('parity/amplifiedSouleater')&&a.hp>hem(a);
   if(curse(a,'the Souleater',e,day,{action:'reaction',amplify})){
     feature(a).souleaterUntil=ownerTurns(a)+1;
     if(amplify){a.slots[slot]++;a.used.add('parity/amplifiedSouleater');}
   }
 }
}
export function activeSoul(a){return blood(a)&&(feature(a).souleaterUntil??-1)>=ownerTurns(a)&&feature(a).souleaterUntil!=null;}
export function genieFlight(a){
 if(!blood(a)||a.p.publication.patron!=='The Genie'||a.special.rite==null||!a.bonus||!spend(a,'maledict',body(a).maledict))return false;
 a.bonus=false;feature(a).genieUntil=ownerTurns(a)+Math.max(1,a.p.prime);note(a,'Genie Rite Focus');return true;
}
export function sapping(a,e,n){
 return blood(a)&&a.p.level>=11&&!!a.p.publication.patron&&e.parityBrand===a&&a.prepared.has(n);
}
export function eyeless(day,enemy,face,mod,ac){
 if(face===1||enemy?.m?.condition?.includes('blinded'))return 0;
 for(const [i,a] of day.party.entries()){
   if(!knows(a,'the Eyeless')||!a.react||!alive(a)||enemy.sight===false||gap(day,i,enemy,false)>30)continue;
   if(face===20||face+mod<ac||face+mod-ac>=hem(a))continue;
   if(curse(a,'the Eyeless',enemy,day,{action:'reaction'}))return die(a,day.rd[i],turn(day,i));
 }
 return 0;
}
export function exposure(day,e,ty){
 const id=e.parityExposure;if(id&&id.type===ty&&(e.parityStarts||0)<=id.until)return id.factor;
 if(!e.m.resist?.includes(ty)&&!e.m.immune?.includes(ty))return null;
 for(const [i,a] of day.party.entries()){
   if(!knows(a,'Exposure')||!a.react||!alive(a)||e.sight===false||gap(day,i,e,false)>30)continue;
   const immune=e.m.immune?.includes(ty);
   if(curse(a,'Exposure',e,day,{action:'reaction',amplify:immune})){
     const factor=immune?.5:1;e.parityExposure={type:ty,factor,until:(e.parityStarts||0)+1};return factor;
   }
 }
 return null;
}
export function incoming(a,type,amount,ctx={}){
 if(!blood(a))return amount;
 if(activeSoul(a)||type==='necrotic'&&Object.values(feature(a).rites||{}).includes('radiant')||
    isHybrid(a)&&ctx.attack&&!ctx.magic&&!ctx.silver&&['slashing','bludgeoning','piercing','mundane'].includes(type))return Math.floor(amount/2);
 return amount;
}
export function injured(a,oldHP){
 if(!blood(a)||oldHP<=0||a.hp>0||a.dead)return;
 const st=feature(a);delete st.hybrid;
 if(ghost(a)&&a.p.level>=18&&Object.keys(st.rites||{}).length){st.rites={};a.special.rite=null;a.hp=1;note(a,'Rite Revival');}
}
export function lycanStart(day,i,foes){
 const a=day.party[i];if(!isHybrid(a))return null;
 if(a.p.level>=11&&a.hp>0&&a.hp<a.p.hp/2)a.hp=Math.min(a.p.hp,a.hp+Math.max(1,1+a.p.stat[2]));
 if(a.hp>=a.p.hp/2)return null;
 if(!a.con){
   const first=day.rd[i].die(20),face=a.p.level>=15?Math.max(first,day.rd[i].die(20)):first;
   if(face+a.p.save[4]>=8)return null;
 }
 const options=foes.filter(e=>e.hp>0).map(e=>({foe:e,gap:gap(day,i,e,false)}));
 for(const [j,ally] of day.party.entries())if(j!==i&&alive(ally))options.push({ally:j,gap:allyGap(day,i,j)});
 if(!options.length)return null;
 const nearest=Math.min(...options.map(z=>z.gap)),ties=options.filter(z=>z.gap===nearest);
 note(a,'Bloodlust nearest actual body');return ties[(day.rd[i].die(ties.length)-1)];
}

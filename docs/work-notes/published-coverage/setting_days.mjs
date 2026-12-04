/* Paired setting sites. All four seats can use the local people, tools and transit. */
import {out,teams,hold,fight,procure} from '../tier-adventure-days/trial/scenes.mjs';
import {siteChange} from './concentration.mjs';
const all=[0,1,2,3], avg=(...q)=>q.reduce((s,v)=>s+Number(v),0)/q.length;
const typeBySetting={
 modern:['urban','device','kit','link','stops','utility'],urban:['urban','utility'],middleEarth:['territory','council','journey','haven','shadow'],
 wickermoor:['spirit','token','curse','rite','grave'],drakkenheim:['contaminated','delerium','haven'],obojima:['spirit','portal','ingredient','vehicle','urban'],
 mythos:['tome','dread','ritual'],etharis:['curse','haven','night'],northlands:['journey','council','cold'],humblewood:['forest','canopy','fire'],
 eberron:['vehicle','urban','manifest'],bilgewater:['ship','urban','water'],arcavios:['campus','urban','archive'],ravenloft:['mist','dread','night'],
 hunt:['tracks','kit','quarry','harvest'],shadow:['shadow','portal','dark'],night:['night','donor','sunlight'],
 amonkhet:['rite','undead','urban'],kaladesh:['device','vehicle','urban'],exandria:['quarry','council'],krynn:['moon','council'],azeroth:['undead','rite','haven']
};
const referenceMonsters=[
 ['Goblin','Bugbear','Ghoul','Cultist','Animated Armor'],
 ['Orog','Hobgoblin','Gargoyle','Thayan Warrior','Shield Guardian'],
 ['Mind Flayer','Fire Giant','Gibbering Mouther','Iron Golem','Behir'],
 ['Lich','Death Knight','Pit Fiend','Horned Devil','Glabrezu']];
export function site(setting,t,id,caseId=0){
 const tags=typeBySetting[setting]||[];const slot=(id%5+5)%5;
 let z={setting,slot,urban:false,kit:false,link:false,stops:false,utility:false,device:false,gates:[]};
 for(const [i,flag] of tags.entries()){
   // A linked terminal/corresponding stop is an individual scripted permission.
   // Contact at another end, held kit, venue and actual signal can vary independently.
   z[flag]=['urban','journey','territory','kit','night'].includes(flag)||((slot+i+caseId+t)%4!==0);
 }
 if(setting==='modern'){
   z.kit=true;z.urban=slot!==4||t===4;
   z.link=(slot===1&&caseId===1||slot===2&&t>=2&&caseId===0||slot===3&&t>=3);
   z.device=slot!==4;z.stops=slot===0&&t>=2||slot===2&&t===2;
   z.utility=z.urban&&(slot===0||slot===3);
 }
 if(setting==='wickermoor'){z.living=slot!==2||t===1;z.protected=slot===3||slot===2&&t>=3;}
 if(setting==='arcavios')z.statue=z.campus&&[0,2,3].includes(slot);
 return z;
}
const named=(a,n)=>a.p.publication?.rules.some(r=>r.task===n);
function spell(a,n,opt={}){const v=a.can(n,0,opt)||a.can(n+' (UA)',0,opt);if(!v)return false;const actual=a.w.spells[n]?n:n+' (UA)';a.pay(actual,v);return true;}
function staff(d,ids,what,dc){
 const z=d.publicSite,actors=d.choices(ids);
 // An ordinary contact can deliver the same information as a dedicated class feature.
 if(what==='recon'&&z.urban){
   for(const i of actors){const a=d.party[i];if(named(a,'queryCity')&&a.channel){a.channel--;return true;}
     if(z.device&&z.link&&spell(a,'Commune with City',{ritual:true}))return true;}
 }
 if(what==='recon'&&(z.tracks||z.territory||z.hunt)){
   for(const i of actors){const a=d.party[i];if(named(a,'trackNumberSizeElapsed')&&z.territory)return true;
     if(spell(a,'Clue'))return true;}
 }
 if(what==='relay'){
   for(const i of actors){const a=d.party[i];
     if(z.stops&&named(a,'groupTeleportSameCity')&&!a.used.has('site/transit')){a.used.add('site/transit');return true;}
     if(z.link&&spell(a,'Infallible Relay'))return true;
   }
   return d.send(actors,dc,'message')||d.check(actors,'Persuasion',dc+1,{job:'message'});
 }
 if(what==='cross'){
   if(z.link)for(const i of actors){const a=d.party[i];
     if(named(a,'relayTargetedSpell')&&a.special.relayUse<a.p.prime&&spell(a,'Dimension Door')){a.special.relayUse++;return true;}}
   if(z.stops)for(const i of actors){const a=d.party[i];if(named(a,'groupTeleportSameCity')&&!a.used.has('site/transit')){a.used.add('site/transit');return true;}}
   return d.move(actors,35+20*d.t,1,'route')||d.check(actors,z.ship?'Athletics':'Survival',dc,{job:'route'});
 }
 if(what==='supplies'){
   if(z.ingredient||z.harvest||z.delerium){d.tick();return d.check(actors,'Nature',dc,{job:'supplies'})&&procure(d,actors,dc-1);}
   return procure(d,actors,dc);
 }
 if(what==='witness'){return d.talk(actors,dc,0,'witness');}
 return d.scout(actors,dc,{track:!!(z.tracks||z.territory),visible:!z.protected,job:'evidence'});
}
export function settingDay(d,setting){
 const [front,back]=teams(d),slot=d.id%5,t=d.t,dc=[12,15,17,19][t-1];d.publicSite=site(setting,t,slot,d.envSeed&1);
 for(const a of d.party){a.special.relayUse=0;siteChange(a,d.publicSite);}
 const z=d.publicSite,native=d.w.settingThreats?.[setting]?.[t-1];
 const foe=(native?.length?native:referenceMonsters[t-1])[slot];
 function pressure(ids,n=2){return hold(d,ids,[foe],n,{reach:z.ship?50:30,urgent:slot===4});}
 if(setting==='wickermoor'&&t===1&&slot===1){
   const supplied=procure(d,back,12)||d.cast(back,'Create or Destroy Water');
   const first=pressure(front),second=!!supplied&&(!!d.cast(all,'Create or Destroy Water')||d.check(back,'Athletics',12));
   return out(first,avg(supplied,second),first,second);
 }
 if(setting==='modern'&&t===4&&slot===2){
   const names=staff(d,back,'witness',dc),gather=staff(d,front,'cross',dc);const guarded=pressure(front,3);
   const crossed=guarded&&(!!d.magic(all,['Gate','Plane Shift'],{material:true})||d.check(back,'Arcana',dc,{job:'gate'}));
   return out(avg(gather,crossed),avg(names,!!names&&crossed&&staff(d,back,'relay',dc)),guarded,crossed);
 }
 if(slot===0){const told=staff(d,back,'recon',dc),cover=pressure(front);const moved=staff(d,all,'cross',dc);
   const received=!!moved&&staff(d,back,'relay',t===1?dc-1:dc);return out(avg(cover,cover&&moved),avg(told,received),cover,received);}
 if(slot===1){const supplies=staff(d,all,'supplies',dc),safe=pressure(front);
   if(!supplies&&d.policy===3)d.rest('safe');
   const second=staff(d,back,z.contaminated||z.curse?'recon':'supplies',dc);
   return out(safe,avg(supplies,second),safe,second);}
 if(slot===2){const first=staff(d,back,'recon',dc),second=staff(d,front,'witness',dc);
   const delivery=staff(d,all,'relay',dc+(first?0:2));return out(advancing(d,front,foe),avg(first,second,!!second&&delivery),first,delivery);}
 if(slot===3){const info=staff(d,all,'recon',dc),path=staff(d,back,'cross',dc+(info?0:2));
   const face=pressure(front,3);const rescue=path&&(face||staff(d,back,'witness',dc+1));return out(avg(face,rescue),avg(info,!!rescue&&staff(d,back,'relay',dc)),face,rescue);}
 const signed=staff(d,back,'witness',dc)||staff(d,back,'recon',dc);let first=pressure(front,2);
 if(!first&&d.policy===3)d.rest();const second=pressure(back,2);const final=signed&&(first||second)&&staff(d,all,'cross',dc);
 return out(avg(first,second,final),avg(signed,final),first,final);
}
function advancing(d,ids,foe){return d.t<3?1:hold(d,ids,[foe],2);}

export function settingDuty(d,id,c) {
 if(id<12)return null;
 const ids=[0],dc=[12,15,17,19][d.t-1]+c,z=d.publicSite;
 if(id===12){d.tick();const found=staff(d,ids,'recon',dc);
   d.tick();return avg(found,!!found&&(z.tome?d.check(ids,'Arcana',dc+1):d.check(ids,'Insight',dc)||!!d.magic(ids,['Detect Thoughts','Speak with Dead'],{material:true})));}
 if(id===13){d.tick();const heard=staff(d,ids,'witness',dc);d.tick();return avg(heard,!!heard&&staff(d,ids,'relay',dc));}
 if(id===14){const arrived=staff(d,ids,'cross',dc);d.tick();const safe=z.protected?d.check(ids,'Tools',dc,{time:false}):d.stealth(ids,dc);return avg(arrived,!!arrived&&safe);}
 if(id===15){const supplies=staff(d,ids,'supplies',dc);d.tick();return avg(supplies,!!supplies&&(staff(d,ids,'relay',dc)||staff(d,ids,'cross',dc)));}
 const first=staff(d,ids,'relay',dc);d.tick();const second=staff(d,ids,'cross',dc);return avg(first,second,first&&second);
}

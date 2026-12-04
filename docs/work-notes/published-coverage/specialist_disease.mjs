/* Drakkenheim spell events on a target. Only the two fixed careers that
   actually chose the 15th-level strain receive the physical vulnerability. */
import {holds} from './concentration.mjs';
import {sourceData} from './parity_pool.mjs';
import {printed} from './specialist_facts.mjs';
const data={
  'Infect':{level:1,range:60,cap:1},'Pestilence':{level:3,range:90,cap:3},
  'Blood Worm':{level:4,range:30,cap:1},'Contagion':{level:5,range:5,cap:1},
};
const physical=new Set(['mundane','bludgeoning','piercing','slashing']);
const casters=new Set(['Bard','Cleric','Druid','Sorcerer','Wizard','Apothecary','Spellcaster Sidekick']);
const blocked=e=>!e||e.hp<=0||e.barrier||e.sealed||e.sight===false||e.m.type==='object';
const clamp=(x)=>Math.max(0,Math.min(1,x));
const log=(d,i,n,v=1)=>globalThis.specialistEvent?.(d,'Pathogenist',i,n,v);
export const enrolled=a=>a?.p?.cls==='Apothecary'&&a.p.publication?.form==='Pathogenist'&&a.p.level>=15&&['远征','压制'].includes(a.p.mode);
export const isCarrier=n=>Object.hasOwn(data,n);
function active(e){
  if(!e?.specialistDisease)return [];
  return e.specialistDisease.filter(q=>q.expiry>0&&(!q.conc||holds(q.a,q.name)&&q.a.special.diseaseCast?.[q.name]===q.id));
}
export function physicalFactor(e,type,original){
  if(!e?.specialistDisease||!original)return original;
  const states=active(e).filter(x=>x.marked);if(!states.length)return original;
  if(type==='meteor'){
    const component=t=>(e.m.immune.includes(t)?0:e.m.resist.includes(t)?.5:1)*(e.m.windowVulnerable?.includes(t)?2:1);
    return (physicalFactor(e,'fire',component('fire'))+physicalFactor(e,'bludgeoning',component('bludgeoning')))/2;
  }
  // Nonmagical weapon qualifiers and ordinary B/P/S resistance follow the
  // existing effect coefficient. Immunity and duplicate vulnerability persist.
  if(states.some(s=>s.lesions)&&e.m.resist.includes(type))original*=2;
  if(physical.has(type)&&!e.m.windowVulnerable?.includes(type)&&
     !(type==='mundane'&&['piercing','slashing','bludgeoning'].every(v=>e.m.windowVulnerable?.includes(v))))original*=2;
  return original;
}
export function saveDebuff(e,a,spell){
  return !!spell&&active(e).some(s=>s.a===a&&a.p.level>=14&&a.prepared.has(spell)&&
    (isCarrier(spell)||a.special.lastSpecialistPayment?.name===spell&&a.special.lastSpecialistPayment.classSlot));
}
export function immune(e){
  const named=sourceData(e);
  return !!(e.m.diseaseImmune||printed(e).immune||named.diseaseImmune||e.m.condition?.includes('diseased')||e.m.immune?.includes('disease'));
}
const conFail=(e,a)=>clamp((a.p.dc-1-e.m.save[2])/20);
const weaponSeat=(a,e,near)=>{
  if(!a||a.hp<=0||a.dead||a.away)return 0;
  const p=a.p,w=p.publication?.weapon?.[Number(near)]??p.publication?.weapon?.[0];
  if(w?.range){
    if(!physical.has(w.type||'mundane')||w.organic||p.short==='Soulknife')return 0;
    return Math.min(e.hp,(w.dice*(w.die+1)/2+w.flat)*Math.max(1,p.atts)*Math.min(.95,Math.max(.05,(21+w.hit-e.m.ac)/20)));
  }
  if(casters.has(p.cls))return 0;
  const stat=Math.max(p.stat[0],p.stat[1]);
  return Math.max(0,(4.5+stat)*Math.max(1,p.atts)*Math.min(.95,Math.max(.05,(21+p.pb+stat-e.m.ac)/20)));
};
function spellValue(name,a,pay,enemies,turns,allies,withStrain){
  const e=enemies[0],rank=pay[1],failed=conFail(e,a);
  const chance=immune(e)||e.m.mr?failed:1-(1-failed)**2;
  const physicalGain=withStrain?Math.min(e.hp,allies)*Math.min(2,turns):0;
  const necro=e.m.immune.includes('necrotic')?0:e.m.resist.includes('necrotic')?.5:1;
  if(name==='Infect')return physicalGain+Math.min(e.hp,(1+Math.floor((rank-1)/2))*6.5*(.5+.5*chance)*Math.min(2,turns)*necro);
  if(name==='Pestilence')return physicalGain+enemies.slice(0,3).reduce((s,v)=>s+Math.min(v.hp,10.5*conFail(v,a)*Math.min(2,turns)*(v.m.immune.includes('necrotic')?0:v.m.resist.includes('necrotic')?.5:1)),0);
  if(name==='Blood Worm')return (physicalGain+(rank*3.5)*(1+chance)*necro)*Number(allies>0);
  return (Math.min(e.hp,49.5*necro)+physicalGain*.7)*failed;
}
function attach(day,i,e,name,pay,context,marked){
  const a=day.party[i],plan={name,a,i,rank:pay[1],marked,lesions:marked&&a.p.level>=18,
    conc:name!=='Contagion'&&!context.incubation,id:context.id,expiry:name==='Contagion'?Infinity:10,
    successes:0,failures:0,stamp:null,poisoned:false,exhaustion:0};
  e.specialistDisease=active(e).filter(s=>!(s.a===a&&s.name===name));
  e.specialistDisease.push(plan);return plan;
}
export function choose(day,i,foes,near,options,ordinary,h){
  const a=day.party[i];if(!enrolled(a)||options.rod||!foes.some(e=>!blocked(e)))return null;
  const available=foes.filter(e=>!blocked(e)),e=available[0],st=day.specialistSite;
  if(immune(e)&&!a.p.publication.pact)return null;
  const adjacent=near?5:day.combatReach??60;
  const turns=Math.max(1,(st?.rounds??1)-(options.round??1)+1);
  const allies=(day.battleIds??[i]).reduce((sum,id)=>sum+weaponSeat(day.party[id],e,(day.party[id].windowTargetGap??adjacent)<=5),0);
  const price=pay=>.45*pay[1]*(options.urgent?.25:a.policy===1?.5:1);
  const ref=ordinary?.[1],typ=ref?.[6];
  let bestValue=ref?Math.min(e.hp,(ref[1]+ref[3]*Math.floor((ordinary[2][1]-ref[0])/(ref[10]||1)))*(ref[2]+1)/2+ref[4])*
    Math.min(ref[8],available.length)*(e.m.immune.includes(typ)?0:e.m.resist.includes(typ)?.5:1)-price(ordinary[2]):h.estimate(a.p,near,e.m);
  let best=null;
  for(const [name,rule] of Object.entries(data)){
    if(!a.prepared.has(name)||adjacent>rule.range||active(e).some(q=>q.a===a&&q.name===name))continue;
    const q=a.can(name);if(!q||!['slot','arcanum'].includes(q[0]))continue;
    const inc=name==='Infect'&&!a.special.pubUsed?.['sr/Insidious Incubation'];
    if(a.con&&name!=='Contagion'&&!inc)continue;
    if(!options.urgent&&a.policy===2&&q[1]>Math.max(1,Math.floor(a.p.level/4)))continue;
    const value=spellValue(name,a,q,available,turns,allies,!active(e).some(s=>s.marked))-price(q);
    if(value>bestValue){best={name,pay:q,group:available.slice(0,rule.cap),incubation:inc};bestValue=value;}
  }
  return best;
}
export function cast(day,i,choice,h){
  const {name,pay,group,incubation}=choice,a=day.party[i],old=a.con,side=a.special.secondCon;
  a.pay(name,pay);
  if(incubation){
    a.con=old;if(side)a.special.secondCon=side;else delete a.special.secondCon;
    a.special.pubUsed['sr/Insidious Incubation']=1;a.spent++;
  }
  const id=(a.special.strainSerial??0)+1;a.special.strainSerial=id;
  (a.special.diseaseCast??={})[name]=id;
  for(const [j,e] of group.entries()){
    if(name==='Contagion'){
      // The revised touch still needs its real initial Constitution save.
      if(h.save(e,a.p.dc,2,true,i,{spell:name,hard:true,expected:49.5}))continue;
      h.damage(e,day.rd[i].sum(11,8),'necrotic','self',{owner:i});
      if(e.hp<=0)continue;
    }
    const s=attach(day,i,e,name,pay,{id,incubation},j===0);
    if(name==='Contagion')s.poisoned=!e.m.condition.includes('poisoned');
  }
  log(day,i,'cast '+name);day.assigned(i,'combat');return true;
}
const credited=(day,i,fn)=>day.withSpecialistCredit?day.withSpecialistCredit(i,false,fn):fn();
export function enemyStart(day,e,h){
  const states=active(e);if(!states.length)return;
  const mark=day.specialistSite?.serial??0;
  for(const s of states){
    if(s.tick===mark+':'+day.at)continue;s.tick=mark+':'+day.at;
    if(s.name==='Blood Worm'){s.expiry--;continue;}
    if(s.name==='Contagion')continue;
    const saved=h.save(e,s.a.p.dc,2,true,s.i,{spell:s.name});
    const rolled=s.name==='Infect'?day.rd[s.i].sum(1+Math.floor((s.rank-1)/2),12):day.rd[s.i].sum(3,6);
    const amount=saved?(s.name==='Infect'?Math.floor(rolled/2):0):rolled;
    if(amount)credited(day,s.i,()=>h.damage(e,amount,'necrotic','self',{owner:s.i}));
    if(saved&&++s.successes>=3)s.expiry=0;else s.expiry--;
    if(s.name==='Pestilence'&&!saved&&!e.m.condition.includes('exhaustion')){
      e.specialistExhaustion=(e.specialistExhaustion||0)+1;
      if(e.specialistExhaustion>=6)credited(day,s.i,()=>{e.hp=0;});
    }
    log(day,s.i,'target turn '+s.name);if(e.hp<=0)break;
  }
}
export function enemyEnd(day,e,h){
  for(const s of active(e)){
    if(s.name!=='Contagion'||s.failures>=3)continue;
    if(h.save(e,s.a.p.dc,2,true,s.i,{spell:s.name})){if(++s.successes>=3)s.expiry=0;}
    else s.failures++;
  }
}
export function wormHit(day,i,e,attacker,h){
  const state=active(e).find(s=>s.name==='Blood Worm');if(!state||e.hp<=0)return;
  const stamp=(day.specialistSite?.serial??0)+':'+day.at+':'+(day.specialistActor??i);
  if(state.stamp===stamp)return;state.stamp=stamp;
  const rolled=day.rd[state.i].sum(state.rank,6);
  const damage=credited(day,state.i,()=>h.damage(e,rolled,'necrotic','self',{owner:state.i}));
  if(attacker?.p&&attacker.hp>0)attacker.hp=Math.min(attacker.p.hp,attacker.hp+damage);
  if(e.hp<=0||h.save(e,state.a.p.dc,2,true,state.i,{spell:state.name}))state.expiry=0;
  log(day,state.i,'weapon hit '+state.name);
}
export function dicePenalty(e){
  return 2*Math.min(6,e.specialistExhaustion||0);
}
export function poisoned(e){return active(e).some(s=>s.poisoned);}

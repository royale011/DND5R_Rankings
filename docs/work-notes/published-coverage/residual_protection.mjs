/* Printed protective features; no team bonus without a living source, paid
   activation, actual recipient, distance and the specified damage/attack. */
import {feature,left,spend,ownerTurns,alive,gap,resist,turn,note} from './parity_pool.mjs';
import {prepare as dig} from './parity_pugilist.mjs';
const path=(a,n,lv)=>a?.p?.level>=lv&&a.p.publication?.form===n;
const bps=new Set(['bludgeoning','slashing','piercing','mundane']);
const emit=(d,a,n)=>globalThis.residualEvent?.(d,a,n);
export function distance(d,i,j){
  if(i===j)return 0;
  const p=d.residualPositions??d.specialistPositions;
  if(p&&Number.isFinite(p[i])&&Number.isFinite(p[j]))return Math.abs(p[i]-p[j]);
  const f=d.parityFoes?.find(e=>e.board?.pos);
  if(f)return Math.abs(f.board.pos[i]-f.board.pos[j]);
  const l=d.residualStand?.[i],r=d.residualStand?.[j];
  if(Number.isFinite(l)&&Number.isFinite(r))return Math.abs(l-r);
  return null;
}
export function saintReady(d,i){
  const a=d.party[i];if(!path(a,'Street Saint',11)||!alive(a))return false;
  const st=feature(a),trigger=st.deepUntil;
  if(!trigger||st.saintSawDeep===trigger)return false;
  st.saintSawDeep=trigger;
  if(!spend(a,'lr/Aura of Resilience',1))return false;
  st.saintAuraUntil=ownerTurns(a)+100;emit(d,a,'Aura of Resilience');return true;
}
export function saintField(d,a,foe,distance,main){
  if(!path(a,'Street Saint',11)||!alive(a)||distance>10||!a.bonus)return;
  const st=feature(a);
  if((st.saintAuraUntil||0)>ownerTurns(a)||!left(a,'lr/Aura of Resilience',1))return;
  // Choose the actual Dig Deep even when the higher-level personal-only Dig Deeper is available.
  if(a.used.has('parity/digDeep'))return;
  a.used.add('parity/digDeep');a.bonus=false;st.deepUntil=ownerTurns(a)+100;saintReady(d,0);
}
export function auraFactor(d,a,dist,type){
  return path(a,'Street Saint',11)&&alive(a)&&!a.incapacitated&&!a.paralyzed&&Number.isFinite(dist)&&dist<=10&&
    (feature(a).saintAuraUntil||0)>ownerTurns(a)&&bps.has(type)?.5:1;
}
export function reduceParty(d,i,type,amount,already){
  if(already||!bps.has(type))return amount;
  for(const j of d.battleIds??[]){if(j!==i&&auraFactor(d,d.party[j],distance(d,i,j),type)<1)return Math.floor(amount/2);}
  return amount;
}
export function rescue(d,a,target,dist,opt={}){
  if(!path(a,'Painkiller',11)||!alive(a)||!a.react||!target||target===a||target.hp>0||target.dead||
    !opt.justDropped||opt.killedOutright||target.deafened||a.muted||!Number.isFinite(dist)||dist>30||
    !spend(a,'sr/You Die on My Command',1))return false;
  a.react=false;target.hp=1;target.stable=false;target.failures=0;target.successes=0;emit(d,a,'You Die on My Command');return true;
}
export function allyDown(d,i,from){
 const target=d.party[i];if(from<=0||target.hp>0||target.dead)return;
 for(const j of d.battleIds??[]){if(rescue(d,d.party[j],target,distance(d,i,j),{justDropped:true}))return;}
}
export function bloodstroke(d,patient,foe,h,near,hit,tempBefore){
 const tag=patient?.special?.parityBloodShield,owner=tag?.owner;
 if(!path(owner,'Sanguine Knight',11)||!foe||foe.hp<=0||!near||!hit||!(tempBefore>0)||!(tag.initial>=tempBefore)||
    patient.temp>tempBefore)return 0;
 const type=['cold','fire','necrotic'].sort((a,b)=>resist(foe.m,b)-resist(foe.m,a))[0];
 const value=h.damage(foe,owner.p.level,type,'self',{owner:d.party.indexOf(owner)});
 if(patient.temp<=0)delete patient.special.parityBloodShield;
 emit(d,owner,'Bloodstroke');return value;
}
export function activeBloodShield(d,patient){
 // A new, larger source of temporary HP supersedes the recorded seal grant.
 const shield=patient?.special?.parityBloodShield;
 if(shield&&(patient.temp>shield.initial||patient.temp<=0))delete patient.special.parityBloodShield;
}
export function immuneCharm(d,target){
 return (d.battleIds??d.party.map((_,i)=>i)).some(i=>{
   const a=d.party[i],dist=distance(d,i,target);return path(a,'Hellspeaker',11)&&alive(a)&&!a.incapacitated&&Number.isFinite(dist)&&dist<=10;
 });
}
const petDistance=(day,i,pet,foe)=>{
 const m=day.residualSite,p=m?.foes.indexOf(foe);
 if(Number.isFinite(foe.windowX)&&Number.isFinite(m?.foes[0]?.windowX))return Math.hypot(pet.gap||0,foe.windowX-m.foes[0].windowX);
 if(p===0)return pet.gap;
 return p>=0&&Number.isFinite(m?.spacing)?Math.hypot(pet.gap,p*m.spacing):Infinity;
};
export function commandPresence(d,i,foes,primary,command,independent){
 const a=d.party[i];if(a.p.cls!=='Tamer'||a.p.level<5||!alive(a)||!primary||!command||independent||!foes.some(e=>e.hp>0&&e.sight!==false))return;
 const st=feature(a),pet=d.pets?.find(q=>q.kind==='tamer'&&q.owner===i);
 if(!pet?.present||pet.hp<=0||(a.special.petDistance??999)>100)return;
 const reachable=foes.filter(e=>e.hp>0&&!e.barrier&&!e.sealed&&e.sight!==false&&petDistance(d,i,pet,e)<=30);
 if(!reachable.length)return;
 const huge=a.p.level>=17&&reachable.filter(e=>petDistance(d,i,pet,e)<=15).length>=2;
 if(huge&&(st.magnificentUntil||0)<=ownerTurns(a)&&spend(a,'lr/Magnificent Presence',1)){
   st.magnificentUntil=ownerTurns(a)+10;st.magnificentKind=pet.hp<a.p.publication.chassis.pet.hp*.3?'shrinking':'provoking';
   emit(d,a,'Magnificent Presence');return;
 }
 if((st.magnificentUntil||0)>ownerTurns(a)||(st.malleableUntil||0)>ownerTurns(a)||!spend(a,'sr/Malleable Presence',1))return;
 st.malleableEnemy=reachable[0];st.malleableUntil=ownerTurns(a)+10;
 st.malleableKind=pet.hp<a.p.publication.chassis.pet.hp*.3?'cautious':'aggressive';
 emit(d,a,'Malleable Presence');
}
export function presenceStart(d,e,h){
 delete e.residualMalleable;
 for(const pet of d.pets||[]){
   const a=d.party[pet.owner];if(pet.kind!=='tamer'||!pet.present||pet.hp<=0||a.p.cls!=='Tamer'||e.sight===false)continue;
   const st=feature(a);if(st.malleableEnemy===e&&(st.malleableUntil||0)>ownerTurns(a)&&petDistance(d,pet.owner,pet,e)<=30&&
      !h.save(e,a.p.dc,4,false,pet.owner)){e.residualMalleable={a,kind:st.malleableKind};emit(d,a,'Malleable failed Wisdom');}
 }
}
export function presenceEdge(d,e,targetPet=null){
 if(!e||e.sight===false)return false;
 for(const pet of d.pets||[]){
   const a=d.party[pet.owner];if(pet.kind!=='tamer'||!pet.present||pet.hp<=0||a.p.cls!=='Tamer')continue;
   const st=feature(a),distanceToFoe=petDistance(d,pet.owner,pet,e);
   if((e.residualMalleable?.a===a&&e.residualMalleable.kind==='aggressive'||(st.magnificentUntil||0)>ownerTurns(a)&&
       st.magnificentKind==='provoking'&&distanceToFoe<=15)&&pet!==targetPet)return true;
   if(pet!==targetPet)continue;
   const needed=e.residualMalleable?.a===a&&e.residualMalleable.kind==='cautious'?5:
     (st.magnificentUntil||0)>ownerTurns(a)&&st.magnificentKind==='shrinking'?15:0;
   if(needed&&(d.battleIds||[]).some(j=>alive(d.party[j])&&gap(d,j,e,false)<=needed))return true;
 }
 return false;
}

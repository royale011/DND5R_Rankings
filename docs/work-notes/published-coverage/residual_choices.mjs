import {alive,feature,left,spend,ownerTurns,turn,gap,body,resist} from './parity_pool.mjs';
import {amount as seals,pool as sealPool} from './parity_illrigger.mjs';
import {distance} from './residual_protection.mjs';
const path=(a,n,l=3)=>alive(a)&&a.p.level>=l&&a.p.publication?.form===n;
const log=(d,a,n)=>globalThis.residualEvent?.(d,a,n);
const d20Hit=(n,bonus,ac)=>n===20||n!==1&&n+bonus>=ac;
export const fixedDash=a=>a?.p.level>=2&&a.p.cls==='Expert Sidekick'||a?.p.level>=8&&a.p.cls==='Ranger (Revised)';
export function payDash(d,a,dist,count,space){
 if(count!==1||space===false||dist>3*a.p.speed)return false;
 if(a.bonus&&fixedDash(a)){a.bonus=false;log(d,a,'Bonus Action Dash');return true;}
 if(a.p.cls==='Gunslinger'&&a.p.level>=18&&dist<=2*a.p.speed+15&&maneuver(d,a,'Dodge Roll')){
    log(d,a,'Dodge Roll 15 feet');return true;}
 return false;
}
export function maneuver(d,a,name){
 if(a.p.cls!=='Gunslinger'||a.p.level<18||!alive(a))return false;
 const st=feature(a),stamp=ownerTurns(a);
 if(st.deftUsed===stamp&&!a.bonus||!spend(a,'risk',body(a).risk?.[0]||0))return false;
 if(st.deftUsed===stamp)a.bonus=false;else st.deftUsed=stamp;
 log(d,a,'Deft Maneuver '+name);return true;
}
export function biteBullet(d,a){
 if(a.p.cls!=='Gunslinger'||a.p.level<18||!alive(a)||a.temp>=a.p.level||a.hp>=a.p.hp*.8)return;
 if(maneuver(d,a,'Bite the Bullet'))a.temp=Math.max(a.temp,d.rd[d.party.indexOf(a)].die(body(a).risk[1])+a.p.level);
}
export function mendPacts(d,a){
 if(!path(a,'Architect of Ruin',15)||!a.bonus)return false;
 const max=sealPool(a),spent=feature(a),missing=a.p.slots.findLastIndex((n,i)=>n>a.slots[i]);
 if(missing>=0&&left(a,'seals',max)>=3*(missing+1)&&!a.used.has('residual/slotExchange')&&a.slots.every(x=>!x)){
   a.bonus=false;spend(a,'seals',max,3*(missing+1));a.slots[missing]++;a.used.add('residual/slotExchange');
   log(d,a,'Vile Transmogrification slots');return true;
 }
 if(!left(a,'seals',max)&&!a.used.has('residual/sealExchange')){
   const slot=a.slots.findIndex(n=>n>0);
   if(slot>=0){a.bonus=false;a.slots[slot]--;a.special.pubUsed.seals=Math.max(0,(a.special.pubUsed.seals||0)-slot-1);
     a.used.add('residual/sealExchange');a.spent++;log(d,a,'Vile Transmogrification seals');return true;}
 }
 return false;
}
function burnFor(a,e,n){
 const bank=e?.paritySeals?.get(a)?.filter(v=>v>ownerTurns(a))??[];
 if(bank.length<n||!alive(a))return false;e.paritySeals.set(a,bank.slice(n));return true;
}
export function submit(d,a,e,spell){
 if(!path(a,'Architect of Ruin',11)||!spell||!a.prepared.has(spell)||!a.p.releasable.has(spell)||
   e.sight===false||seals(a,e)<2||!burnFor(a,e,2))return false;
 log(d,a,'Submit');return true;
}
export function haemal(d,e,context){
 if(!e?.paritySeals||!context.important)return 0;
 for(const [a] of e.paritySeals){
   const i=d.party.indexOf(a),victims=(d.battleIds||[]).filter(j=>j!==i&&alive(d.party[j])&&distance(d,i,j)!==null&&distance(d,i,j)<=30);
   if(!path(a,'Sanguine Knight',15)||!a.react||e.sight===false||gap(d,i,e,false)>60||!victims.length||!burnFor(a,e,1))continue;
   a.react=false;const ally=d.party[victims[0]];feature(ally).haemalDie=true;
   log(d,a,'Haemal Exchange');return d.rd[i].die(8);
 }
 return 0;
}
export function beginDeal(d,i){
 const a=d.party[i];if(!path(a,'Hellspeaker',11)||!a.bonus)return false;
 const who=(d.battleIds||[]).find(j=>j!==i&&alive(d.party[j])&&!d.party[j].deafened&&!a.muted&&
    distance(d,i,j)!==null&&distance(d,i,j)<=60&&!feature(d.party[j]).devilDeal);
 if(who===undefined||!spend(a,'lr/Lets Make a Deal',a.p.pb))return false;
 a.bonus=false;feature(d.party[who]).devilDeal={a,until:ownerTurns(a)+100};log(d,a,'Lets Make a Deal');return true;
}
export function beforeRoll(a,d,{kind='attack',edge=0,urgent=true}={}){
 if(!a?.special)return {edge,flat:0};
 const st=feature(a),next=st.dealFailure;
 if(next){delete st.dealFailure;return {edge:-1,flat:0,forced:true};}
 let flat=0;
 if(st.haemalDie){delete st.haemalDie;flat+=d.die(8);}
 const deal=st.devilDeal;
 if(!deal||ownerTurns(deal.a)>=deal.until||!urgent)return {edge,flat};
 delete st.devilDeal;return {edge:edge<0?0:Math.max(1,edge),flat:flat+deal.a.p.pb,deal};
}
export function endRoll(a,b,success){
 if(!b.deal)return;
 if(success)a.temp=Math.max(a.temp,b.deal.a.p.level);else feature(a).dealFailure=true;
}
export function charmEnemy(d,i,e){
 const a=d.party[i];
 if(!path(a,'Hellspeaker')||!a.bonus||!alive(a)||e?.m.type!=='humanoid'||e.m.condition?.includes('charmed')||
   !d.residualSite?.pursuit||!left(a,'lr/Charm Enemy',Math.max(1,a.p.stat[5])))return false;
 const st=feature(a),key=turn(d,i);if(st.placed===key||!left(a,'seals',sealPool(a))||e.sight===false||gap(d,i,e,false)>30)return false;
 return true;
}
export function salt(d,i,foes,h){
 const a=d.party[i];if(!path(a,'Piss and Vinegar',11)||!a.bonus)return false;
 const targets=foes.filter(e=>e.hp>0&&e.m.type!=='object'&&!e.barrier&&gap(d,i,e,false)<=30&&(e.sight!==false||!e.deafened));
 if(targets.length<2)return false;
 if(!spend(a,'sr/Mean Old Cuss',1)){
   if(!spend(a,'moxie',body(a).moxie,3))return false;
 }
 a.bonus=false;const [n,faces]=body(a).fists||[1,10],amount=d.rd[i].sum(n,faces)+a.p.stat[2],dc=8+a.p.pb+a.p.stat[2];
 for(const e of targets.slice(0,a.p.level))if(!h.save(e,dc,4,false,i,{expected:amount})){
   h.damage(e,amount,'psychic','self',{owner:i});e.residualCuss={a,until:ownerTurns(a)+1};
 }
 if(d.recordArea)d.areaAttempted=true;log(d,a,'Mean Old Cuss');return true;
}
export function mutant(a,type){
 return path(a,'Order of the Mutant',7)&&type==='poison';
}
export function ignoreSide(d,a){
 if(!path(a,'Order of the Mutant',7)||!a.bonus||!feature(a).mutagens?.length||a.used.has('residual/strangeMetabolism'))return false;
 a.bonus=false;a.used.add('residual/strangeMetabolism');const st=feature(a);
 st.metabolicIgnore=st.mutagens.find(n=>n==='Celerity')||st.mutagens[0];st.metabolicUntil=ownerTurns(a)+10;
 log(d,a,'Strange Metabolism '+st.metabolicIgnore);return true;
}
export function exalted(d,a,kind,change){
 if(!path(a,'Order of the Mutant',18)||!a.bonus||!a.p.publication.parity.formulas.includes(kind))return false;
 const st=feature(a),list=st.mutagens||[];
 if(!list.length||list.includes(kind))return false;
 const max=Math.max(1,a.p.stat[a.p.publication.parity.hemocraft==='wis'?4:3]);
 if(!spend(a,'lr/Exalted Mutation',max))return false;
 const old=list.find(n=>['Rapidity','Sagacity','Reconstruction','Alluring'].includes(n))||list.at(-1);
 a.bonus=false;change(a,list.map(n=>n===old?kind:n));
 if(kind==='Reconstruction')st.rebuildUntil=ownerTurns(a)+600;
 log(d,a,'Exalted Mutation '+kind);return true;
}
export function rationPsi(a,choice){
 if(a.p.cls!=='Mystic'||a.p.level<10||a.used.has('residual/Consumptive Power')||choice.available>0||a.hp<=1)return choice;
 const cap=Math.min(body(a).psiLimit||0,a.hp-1,a.p.hp-1);
 if(a.hp<.4*a.p.hp||!cap)return choice;
 return {available:cap,spend(n){if(n>cap||n<1)return false;
   a.used.add('residual/Consumptive Power');a.hp-=n;a.p={...a.p,hp:a.p.hp-n};a.spent++;
   log(a.sccDay,a,'Consumptive Power');return true;}};
}

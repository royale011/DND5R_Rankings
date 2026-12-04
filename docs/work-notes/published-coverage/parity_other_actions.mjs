/* Additional source actions only where the original encounter has a real trigger. */
import {plan,body,alive,spend,recover,spent,left,feature,ownerTurns,turn,gap,allyGap,note,size,sourceData,resist} from './parity_pool.mjs';
const cl=(a,n)=>a.p.cls===n;
export function foeType(a,e){
 const p=plan(a),m=e.m,labels=[m.type,...(sourceData(e).tags||[]).map(s=>s.toLowerCase())];
 return (p?.grimoire||p?.favoredTypes||[]).some(ty=>labels.includes(ty)||ty==='orc'&&/\borc\b/i.test(m.printed||m.name||''));
}
export function rest(a){
 if(cl(a,'Magus')&&a.p.level>=6&&a.slots.some((n,i)=>n<a.p.slots[i])&&left(a,'lr/magicalRecovery',a.p.level>=20?2:1)){
   let value=Math.ceil(a.p.level/2),recovered=0;
   for(let i=Math.min(a.slots.length,5)-1;i>=0;i--)while(i+1<=value&&a.slots[i]<a.p.slots[i]){a.slots[i]++;value-=i+1;recovered++;}
   if(recovered)spend(a,'lr/magicalRecovery',a.p.level>=20?2:1);
 }
 if(cl(a,'Messenger')&&a.p.level>=10)a.exhaust=Math.max(0,(a.exhaust||0)-1);
 if(cl(a,'Magus'))recover(a,'esotericEye',1);
}
export function initiative(a){
 if(cl(a,'Gunslinger')&&a.p.level>=15)recover(a,'risk',1);
}
export function initiativeEdge(a){
 return cl(a,'Gunslinger')||cl(a,'Ranger (Revised)')||cl(a,'Warrior Sidekick')&&a.p.level>=7||
    cl(a,'Kindred')&&plan(a)?.feats?.includes('Alacrity');
}
export function swornSpell(a,n){
 return cl(a,'Magus')&&!!plan(a)?.classSpellSchools?.[n]&&a.prepared.has(n);
}
const now=d=>Math.max(d.sccTime||0,(d.hours||0)*3600);
export function clearMark(a,kind,refund=true){
 if(!cl(a,'Magus'))return;
 const st=feature(a),previous=st[kind];if(!previous)return;
 if(refund&&a.p.level>=9)a.slots[previous.rank-1]=Math.min(a.p.slots[previous.rank-1],a.slots[previous.rank-1]+1);
 delete st[kind];
}
export function mysticMark(day,i,kind='Enspell'){
 const a=day.party[i],st=feature(a);if(!cl(a,'Magus')||a.p.level<2||!alive(a)||!a.bonus||st[kind])return false;
 const spell=['Magic Missile','Burning Hands','Thunderwave','Chromatic Orb','Scorching Ray','Shatter'].find(n=>
   swornSpell(a,n)&&a.w.spells[n]?.time.unit==='action'&&!(typeof a.w.spells[n].material==='object'&&a.w.spells[n].material?.cost));
 if(!spell)return false;
 const rank=a.slots.findIndex((v,j)=>v>0&&j+1>=a.w.spells[spell].level)+1;if(!rank)return false;
 const ray=a.p.offense?.find(([n])=>n===spell)?.[1],printed=a.p.publication?.rays?.find(r=>r.name===spell);
 const damageType=ray?.[6]??printed?.type??({'Magic Missile':'force','Burning Hands':'fire','Thunderwave':'thunder','Scorching Ray':'fire','Shatter':'thunder'})[spell];
 if(!damageType)return false;
 a.bonus=false;a.slots[rank-1]--;a.spent++;
 st[kind]={spell,rank,type:kind==='Aegis'?damageType:'force',until:now(day)+3600};note(a,'Mystic Mark '+kind);return true;
}
export function markTurn(day,i){
 const a=day.party[i];if(!cl(a,'Magus'))return;
 const st=feature(a);
 for(const k of ['Enspell','Aegis'])if(st[k]&&st[k].until<=now(day))clearMark(a,k);
 if(a.p.level>=11&&st.Aegis)a.temp=Math.max(a.temp,st.Aegis.rank+a.p.stat[3]);
}
export function releaseMark(day,i,e,foes,near,h,opt){
 const a=day.party[i];if(!cl(a,'Magus')||!a.bonus||!h.markSpell)return;
 const st=feature(a),mark=st.Enspell??st.Aegis;if(!mark)return;
 const row=a.p.offense?.find(([n])=>n===mark.spell);
 if(!row||row[1][9]!==undefined&&row[1][9]<(near?5:day.combatReach??60)||!opt.urgent)return;
 if(st.Enspell===mark&&a.p.level>=11&&e.hp>12*mark.rank&&day.parityRounds>1&&!opt.lastRound)return;
 a.bonus=false;clearMark(a,st.Enspell===mark?'Enspell':'Aegis',false);h.markSpell(day,i,[row[0],row[1],['magusMark',mark.rank]],foes);note(a,'Mystic Mark release');
}
export function prepare(day,i,e,near,opt){
 const a=day.party[i],p=a.p,l=p.level,s=feature(a);
 if(!alive(a)||!e)return;
 if(cl(a,'Magus')&&a.bonus&&e.sight!==false&&
    (s.eye!==e||(s.eyeUntil??-1)<ownerTurns(a))&&spend(a,'esotericEye',Math.max(1,p.stat[3]))){
   a.bonus=false;s.eye=e;s.eyeUntil=ownerTurns(a)+1;note(a,'Esoteric Eye');
 }
 if(cl(a,'Gunslinger')&&l>=2&&a.bonus&&a.hp<p.hp*.55&&!a.temp&&spend(a,'risk',body(a).risk?.[0]||0)){
   a.bonus=false;a.temp=day.rd[i].die(body(a).risk[1])+l;note(a,'Bite the Bullet');
 }
 if(cl(a,'Warrior Sidekick')&&l>=2&&a.bonus&&a.hp<p.hp*.7&&spend(a,'sr/warriorWind',l>=20?2:1)){
   a.bonus=false;a.hp=Math.min(p.hp,a.hp+day.rd[i].die(10)+l);note(a,'Warrior Second Wind');
 }
}
export function eye(a,e,n){return a&&swornSpell(a,n)&&feature(a).eye===e&&ownerTurns(a)<=feature(a).eyeUntil;}
export function crit(a,e,near){
 return cl(a,'Monster Hunter')&&a.p.level>=6&&foeType(a,e)?(a.p.level>=20?18:19):20;
}
export function attackEdge(a,e,currentRound){
 return cl(a,'Ranger (Revised)')&&currentRound===1&&e.parityHasActed===false?1:0;
}
export function weaponRider(day,i,e,near,crit,first){
 const a=day.party[i],st=feature(a),stamp=turn(day,i),d=day.rd[i],l=a.p.level;
 const result=[];
 if(cl(a,'Magus')&&l>=11&&st.Enspell)result.push([d.sum(crit,6),st.Enspell.type]);
 if(cl(a,'Mystic')&&l>=8&&e.m.type!=='object'&&day.parityActor===i&&st.potent!==stamp){
   result.push([d.sum(crit*(l>=14?2:1),8),'psychic']);st.potent=stamp;
 }
 if(cl(a,'Ranger (Revised)')&&foeType(a,e))result.push([l>=6?4:2,'weapon']);
 if(cl(a,'Warden')&&foeType(a,e))result.push([a.p.stat[4],'weapon']);
 if(near){
   const captain=day.party.find((b,j)=>cl(b,'Captain')&&b.p.level>=6&&alive(b)&&!b.frightened&&allyGap(day,i,j)<=10);
   if(captain)result.push([Math.max(0,captain.p.stat[5]),'weapon']);
 }
 if(cl(a,'Gunslinger')&&!near&&crit===2&&e.m.type!=='object'){
   if(l>=15)recover(a,'risk',1);
   if(l>=5&&['T','S','M','L'].includes(size(e)))e.parityGutShot={by:a,until:(e.parityStarts||0)+10};
   if(l>=20&&!a.used.has('parity/headshot')&&e.hp>=12){
     a.used.add('parity/headshot');
     if(e.hp<100)e.parityHeadshotKill=a;
     else result.push([d.sum(10,10),'weapon']);
   }
 }
 return result;
}
export function finishHit(day,i,e,critical,damage,h){
 const a=day.party[i];if(e.hp<=0)return;
 if(e.parityHeadshotKill===a){delete e.parityHeadshotKill;const before=e.hp;e.hp=0;if(e.lossLedger)e.lossLedger.self+=before;note(a,'Headshot');}
 if(cl(a,'Monster Hunter')&&a.p.level>=20&&critical&&foeType(a,e)&&damage>0&&
    e.hp>20&&spend(a,'lr/graveStrike',Math.max(1,a.p.stat[3]))&&!h.save(e,Math.min(30,damage),2,false,i,{hard:true})){
    const before=e.hp;e.hp=0;if(e.lossLedger)e.lossLedger.self+=before;note(a,'Grave Strike');
 }
}
export function missGraze(day,i,e,near,h){
 const a=day.party[i],st=feature(a),stamp=turn(day,i);
 if(cl(a,'Gunslinger')&&!near&&a.p.level>=2&&e.hp>0&&st.lastGraze!==stamp&&spend(a,'risk',body(a).risk?.[0]||0)){
   st.lastGraze=stamp;h.damage(e,Math.max(1,day.rd[i].die(body(a).risk[1])+a.p.stat[1]),'piercing');note(a,'Grazing Shot');
 }
}
export function incoming(a,amount,type,ctx){
 if(!amount)return 0;
 if(cl(a,'Mystic')&&a.p.level>=20){if(type==='poison')return 0;if(['bludgeoning','slashing','piercing','mundane'].includes(type))return Math.floor(amount/2);}
 if(cl(a,'Magus')&&a.p.level>=15&&type===plan(a).shielding)return Math.floor(amount/2);
 if(cl(a,'Magus')&&feature(a).Aegis?.type===type)return Math.floor(amount/2);
 if(['Messenger','Treasure Hunter'].includes(a.p.cls)&&a.p.level>=5&&a.react&&ctx.attack&&ctx.visible!==false){
   a.react=false;return Math.floor(amount/2);
 }
 return amount;
}
export function afterInjury(a,was){
 if(cl(a,'Gunslinger')&&a.p.level>=13&&was>0&&a.hp<=0&&!a.dead&&spend(a,'sr/cheatDeath',1)){
   a.hp=Math.min(a.p.hp,a.p.level+1);note(a,'Cheat Death');
 }
}
export function saveEdge(a,attr,ctx){
 if(cl(a,'Magus')&&a.p.level>=15&&ctx.spell)return 1;
 if(cl(a,'Pugilist')&&a.p.level>=14&&attr<=2)return 1;
 if(cl(a,'Monster Hunter')&&a.p.level>=14&&(ctx.lair||ctx.regional||ctx.legendary&&ctx.enemy&&foeType(a,ctx.enemy)))return 1;
 if(cl(a,'Blood Hunter')&&a.p.level>=14&&['charmed','frightened'].includes(ctx.condition))return 1;
 return 0;
}
export function failedSave(day,i,face,mod,dc,ctx={}){
 const a=day.party[i],p=a.p,st=feature(a),index=ctx.attribute,stamp=turn(day,i);
 let tot=face+mod;
 if(cl(a,'Monster Hunter')&&p.level>=9&&ctx.enemy&&foeType(a,ctx.enemy)&&Number.isInteger(index))tot+=Math.max(0,p.save[3]-p.save[index]);
 if(cl(a,'Warden')&&ctx.enemy&&foeType(a,ctx.enemy))tot+=p.stat[4];
 if(cl(a,'Captain')&&p.level>=3&&Number.isInteger(index)&&p.save[index]-p.stat[index]<p.pb)tot+=Math.floor(p.pb/2);
 if(tot>=dc)return tot;
 if(cl(a,'Gunslinger')&&p.level>=2&&index>=3&&dc-tot<=(body(a).risk?.[1]||0)&&st.gambit!==stamp&&spend(a,'risk',body(a).risk[0])){
   st.gambit=stamp;tot+=day.rd[i].die(body(a).risk[1]);
 }
 if(cl(a,'Warrior Sidekick')&&p.level>=11&&spend(a,'lr/sidekickIndomitable',p.level>=18?2:1))tot=day.rd[i].die(20)+mod;
 return tot;
}

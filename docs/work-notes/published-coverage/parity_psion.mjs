import {plan,body,alive,spent,left,spend,recover,feature,ownerTurns,turn,gap,allyGap,note,size,resist} from './parity_pool.mjs';
const psi=a=>plan(a)?.family==='psion'&&!(a.special.parity?.form&&a.con==='Shapechange');
const sub=(a,n)=>psi(a)&&a.p.level>=3&&a.p.publication.form===n;
export const has=(a,n)=>psi(a)&&plan(a).disciplines.includes(n);
const capacity=a=>body(a).energy?.[0]||0;
const die=a=>body(a).energy?.[1]||6;
export const energy=a=>left(a,'psionicEnergy',capacity(a));
const pay=(a,n=1)=>spend(a,'psionicEnergy',capacity(a),n);
function canDiscipline(a,day,i,label){
 return has(a,label)&&alive(a)&&energy(a)>0&&feature(a).disciplineTurn!==turn(day,i);
}
function use(a,day,i,name,exception=false){
 if(!exception)feature(a).disciplineTurn=turn(day,i);
 note(a,name);
}
function belongs(a,n){return !!plan(a)?.psionSpells?.[n]&&a.prepared.has(n);}
function school(a,n){return plan(a)?.psionSpells?.[n]?.school;}
export function psionicDice(a,day,i,n,options={}){
 const d=day.rd[i],s=die(a),r=Array.from({length:n},()=>d.die(s));
 const target=options.need??Infinity,st=feature(a),stamp=turn(day,i);
 let total=r.reduce((u,v)=>u+v,0);
 if(a.p.level>=7&&a.hd>0&&r.some(v=>v<=3)&&total<target&&options.valuable){
   a.hd--;total=r.reduce((v,x)=>v+Math.max(4,x),0);note(a,'Psionic Surge');
 }
 if(a.p.level>=20&&a.hd>0&&st.enkindled!==stamp&&total<target&&options.valuable){
   const extra=Math.min(a.hd,2,Math.max(1,Math.ceil((target-total)/((s+1)/2))));
   a.hd-=extra;st.enkindled=stamp;total+=d.sum(extra,s);note(a,'Enkindled Life Force');
 }
 return total;
}
export function restoration(a,{minutes=0,available=true}={}){
 if(!psi(a)||a.p.level<5||!alive(a)||minutes<1||!available||a.used.has('parity/meditation')||!spent(a,'psionicEnergy'))return false;
 a.used.add('parity/meditation');recover(a,'psionicEnergy');note(a,'Psionic Restoration');return true;
}
export function rest(a){
 if(!psi(a))return;
 recover(a,'psionicEnergy',1);
 if(spent(a,'psionicEnergy')>=Math.ceil(capacity(a)/2))restoration(a,{minutes:1});
}
export function initiative(a){if(psi(a)&&a.p.level>=18&&energy(a)<4){recover(a,'psionicEnergy',4-energy(a));note(a,'Psionic Reserves');}}
const clock=day=>Math.max((day.hours||0)*3600,day.sccTime||0);
export function hasForesight(a,day){
 if(!a||!day)return false;
 const now=clock(day),grants=a.special?.foresightSources;
 if(grants)for(const expiry of grants.values())if(expiry>now)return true;
 return Number(a.special?.foresightUntil??0)*3600>now;
}
export function brief(day,i,minutes,recipient=i,opt={}){
 const a=day.party[i],target=day.party[recipient];
 if(!alive(a)||!alive(target)||minutes<1||opt.willing===false||opt.canTouch===false||
    i!==recipient&&!opt.gather&&allyGap(day,i,recipient)>5||hasForesight(target,day)&&!opt.recast)return false;
 const price=a.can('Foresight');if(!price||!a.pay('Foresight',price))return false;
 const old=a.special.foresightRecipient;
 if(old?.special?.foresightSources)old.special.foresightSources.delete(a);
 const grants=target.special.foresightSources??=new Map();grants.set(a,clock(day)+8*3600);
 a.special.foresightRecipient=target;
 note(a,'Foresight on actual recipient');return true;
}
export function prepareForesight(day,minutes,opt={}){
 if(minutes<1)return [];
 const ids=opt.ids||day.party.map((_,i)=>i),done=[];
 for(const i of ids){
   const a=day.party[i];
   if(!alive(a)||!a.can('Foresight'))continue;
   const alt=[...a.prepared].some(n=>n!=='Foresight'&&a.w.spells[n]?.level===9);
   // A genuine competing ninth-level spell gives the conservative, pre-screened
   // approaches a way to reserve the last slot; the feature is never free.
   if(alt&&opt.force!==true&&(day.policy!==1||opt.reserveNinth))continue;
   const target=opt.recipient??i;
   if(brief(day,i,minutes,target,{gather:!!opt.gather,willing:opt.willing,canTouch:opt.canTouch}))done.push([i,target]);
 }
 return done;
}
export function prepareTurn(day,i,foes,opt={}){
 const a=day.party[i];if(!psi(a)||!alive(a))return;
 const st=feature(a),stamp=turn(day,i);
 st.pendingSpell=null;
 const needs=[...(opt.conditions||[]),...(a.charmed||a.special.charmed?['charmed']:[]),...(a.frightened||a.special.frightened?['frightened']:[])];
 if(has(a,'Psionic Guards')&&(needs.includes('charmed')||needs.includes('frightened')||opt.intelligenceDanger)&&
      st.guardStart!==stamp&&pay(a)){
   st.guardStart=stamp;st.guardUntil=ownerTurns(a)+1;
   if(needs.includes('charmed')){a.charmed=false;a.special.charmed=false;}
   if(needs.includes('frightened')){a.frightened=false;a.special.frightened=false;}
   use(a,day,i,'Psionic Guards',true);
 }
 if(has(a,'Sharpened Mind')&&(st.sharpenedUntil??0)<=ownerTurns(a)&&energy(a)>0&&
    (foes.some(e=>e.hp>0&&e.m.resist?.includes('psychic'))||opt.urgent&&a.policy!==2)&&pay(a)){
   st.record=psionicDice(a,day,i,1,{valuable:false});st.sharpenedUntil=ownerTurns(a)+10;
   use(a,day,i,'Sharpened Mind',true);
 }
 if(sub(a,'Telepath')&&a.p.level>=6&&(opt.mentalDanger||foes.some(e=>e.m.printedType==='psychic'))&&
     (st.bulwarkUntil??0)<=ownerTurns(a)&&pay(a)){
   st.bulwarkUntil=ownerTurns(a)+100;note(a,'Bulwark Mind');
 }
}
export const sharpened=a=>psi(a)&&alive(a)&&(feature(a).sharpenedUntil??0)>ownerTurns(a);
export function psychicRoll(day,i,n,faces,target,type){
 const a=day.party[i],d=day.rd[i];if(!sharpened(a)||type!=='psychic'||!n)return d.sum(n,faces);
 const st=feature(a),stamp=turn(day,i);if(st.replaced===stamp)return d.sum(n,faces);
 const rolls=Array.from({length:n},()=>d.die(faces)),lo=Math.min(...rolls);
 let total=rolls.reduce((x,v)=>x+v,0);
 if(st.record>lo){total+=st.record-lo;st.replaced=stamp;note(a,'Sharpened Mind replaces one real die');}
 return total;
}
export function beginCast(day,i,n){
 const a=day.party[i];if(!psi(a)||!belongs(a,n)||!alive(a))return;
 const st=feature(a),s=school(a,n);st.pendingSpell={n,school:s,used:false};
 if(['N','T'].includes(s)&&canDiscipline(a,day,i,'Biofeedback')&&a.temp<a.p.prime&&a.hp<a.p.hp*.8){
   const dice=Math.min(energy(a),Math.max(1,a.p.prime),a.hp<a.p.hp*.5?3:1);
   if(pay(a,dice)){a.temp=Math.max(a.temp,psionicDice(a,day,i,dice,{valuable:a.hp<a.p.hp*.4})+a.p.prime);use(a,day,i,'Biofeedback');}
 }else if(['A','D'].includes(s)&&canDiscipline(a,day,i,'Bolstering Precognition')){
   const allies=day.party.map((v,j)=>({v,j})).filter(q=>alive(q.v)&&allyGap(day,i,q.j)<=60&&!q.v.special.precognition);
   const target=allies.find(q=>q.j===i)?.v||allies[0]?.v;
   if(target&&pay(a)){
     target.special.precognition={bonus:psionicDice(a,day,i,1),owner:a,until:ownerTurns(a)+1};use(a,day,i,'Bolstering Precognition');
   }
 }
}
export function precognition(a){
 const b=a?.special?.precognition;if(!b)return 0;
 delete a.special.precognition;
 return ownerTurns(b.owner)<=b.until?b.bonus:0;
}
export function savingCast(day,i,e,n){
 const a=day.party[i],st=a&&feature(a),r=st?.pendingSpell;
 if(!psi(a)||r?.n!==n||r.used||e.sight===false||e.m.type==='object')return 0;
 if(['E','I'].includes(r.school)&&canDiscipline(a,day,i,'Id Insinuation')&&pay(a)){
   r.used=true;use(a,day,i,'Id Insinuation');
   return Math.ceil(psionicDice(a,day,i,1,{valuable:e.m.cr>=a.p.level*.85})/2);
 }
 if(['C','V'].includes(r.school)&&canDiscipline(a,day,i,'Destructive Thoughts')&&resist(e.m,'psychic')>0){
   let q=Math.min(energy(a),Math.max(1,a.p.prime));
   if(a.policy===2)q=Math.min(q,Math.max(1,Math.floor(energy(a)/3)));
   if(pay(a,q)){
     r.used=true;r.rider={e,value:psionicDice(a,day,i,q,{valuable:e.m.cr>=a.p.level})+a.p.prime};use(a,day,i,'Destructive Thoughts');
   }
 }
 return 0;
}
export function spellRider(day,i,e,n,h){
 const a=day.party[i];if(!psi(a))return;
 const s=feature(a).pendingSpell;
 if(s?.n!==n||s.rider?.e!==e)return;
 h.damage(e,Math.max(1,s.rider.value),'psychic','self',{owner:i,ignoreResistance:sharpened(a)});delete s.rider;
}
function skillDiscipline(skill,opt){
 const action=opt.action||opt.skillAction||
   (['Perception','Insight','Medicine','Survival'].includes(skill)?'Search':
   ['Investigation','Arcana','History','Nature','Religion'].includes(skill)?'Study':
   ['Persuasion','Deception','Intimidation','Performance','Animal Handling'].includes(skill)?'Influence':'');
 return {Search:'Expanded Awareness',Study:'Observant Mind',Influence:'Devilish Tongue'}[action];
}
export function declareSkill(day,i,skill,opt={}){
 const a=day.party[i],label=skillDiscipline(skill,opt);
 if(!psi(a)||!label||!canDiscipline(a,day,i,label))return;
 const x=psionicDice(a,day,i,1,{valuable:false});
 feature(a).skillDie={label,x,stamp:turn(day,i),skill};use(a,day,i,label);
}
export function skill(day,i,skill,total,dc,opt={}){
 const a=day.party[i];if(!psi(a))return total;
 const st=feature(a),pending=st.skillDie;delete st.skillDie;
 if(!pending||pending.stamp!==turn(day,i)||pending.skill!==skill||total>=dc)return total;
 const x=pending.x;
 if(total+x>=dc){pay(a);return total+x;}
 return total;
}
export function missed(day,i,e,face,mod,ac){
 const a=day.party[i];if(!psi(a)||!canDiscipline(a,day,i,'Inerrant Aim')||face===1||face===20||face+mod>=ac||e?.m?.type==='object')return false;
 const added=psionicDice(a,day,i,1,{need:ac-mod-face,valuable:!!day.parityUrgent});
 use(a,day,i,'Inerrant Aim');
 if(face+mod+added<ac)return false;
 pay(a);return true;
}
export function afterAllyMiss(day,j,face,mod,dc,kind='attack'){
 if(kind==='attack'&&face===1)return 0;
 for(const [i,a] of day.party.entries()){
   if(!sub(a,'Telepath')||a.p.level<10||!alive(a)||!a.react||!energy(a)||allyGap(day,i,j)>telepathy(a))continue;
   a.react=false;const up=psionicDice(a,day,i,1,{need:dc-face-mod,valuable:false});note(a,'Telepathic Bolstering');
   if(face+mod+up>=dc){pay(a);return up;}
 }
 return 0;
}
export function onIncoming(day,i,e,amount,h){
 const a=day.party[i];
 if(!psi(a)||!alive(a)||!a.react||!canDiscipline(a,day,i,'Psionic Backlash')||!e||e.sight===false||amount<3)return amount;
 if(!pay(a))return amount;a.react=false;use(a,day,i,'Psionic Backlash');
 const n=psionicDice(a,day,i,1,{need:Math.ceil((amount-a.p.prime)/2),valuable:amount>=a.hp})*2+a.p.prime;
 const reduction=Math.max(0,Math.min(amount,Math.max(2,n)));
 if(h?.save&&!h.save(e,a.p.dc,4,false,i))h.damage(e,reduction,'psychic','self',{owner:i,ignoreResistance:sharpened(a)});
 return amount-reduction;
}
export function distract(day,e,face,mod,ac){
 if(face===1||face===20||face+mod<ac||e.sight===false)return 0;
 for(const [i,a] of day.party.entries()){
   if(!sub(a,'Telepath')||!alive(a)||!a.react||!energy(a)||gap(day,i,e,false)>telepathy(a))continue;
   a.react=false;const amount=psionicDice(a,day,i,1,{need:face+mod-ac+1,valuable:false});note(a,'Telepathic Distraction');
   if(face+mod-amount<ac)pay(a);
   return amount;
 }
 return 0;
}
export function telepathy(a){
 if(!psi(a))return 0;
 const n=sub(a,'Telepath')&&a.p.level>=6?60:30;
 const extra=feature(a).link;
 return n+(extra&&ownerTurns(a)<extra.until?extra.feet:0);
}
export function connect(day,i){
 const a=day.party[i];if(!psi(a)||!alive(a)||!a.bonus||!energy(a))return 0;
 if(a.used.has('parity/telepathicLink'))pay(a);else a.used.add('parity/telepathicLink');
 a.bonus=false;feature(a).link={feet:10*psionicDice(a,day,i,1),until:ownerTurns(a)+600};
 note(a,'Telepathic Connection');return telepathy(a);
}
export function propel(day,i,e,h,{big=false,willing=false}={}){
 const a=day.party[i];if(!psi(a)||!alive(a)||!a.bonus||!e||e===a||e.sight===false||!['T','S','M','L'].includes(size(e))||gap(day,i,e,false)>30||big&&!energy(a))return 0;
 a.bonus=false;
 const dist=big?5*psionicDice(a,day,i,1):5;
 if(!willing&&h.save(e,a.p.dc,0,false,i))return 0;
 if(big)pay(a);note(a,'Telekinetic Propel');return dist;
}
export function organic(a,w,near,ally=false){
 if(!sub(a,'Metamorph'))return w;
 const intel=a.p.stat[3],change=near?(ally?'Bone Blade':'Flesh Maul'):'Viscera Launcher';
 return {name:change,organic:true,hit:intel+a.p.pb,flat:intel,dice:1,die:near?(ally?8:10):6,
   range:near?5:30,longRange:near?5:90,type:near?(ally?'piercing':'bludgeoning'):'acid',edge:near&&ally?1:0,crit:20,primary:false};
}
export function organicRiders(day,i,e,w,h){
 const a=day.party[i],st=feature(a),stamp=turn(day,i),d=day.rd[i];
 if(!w?.organic)return [];
 const out=[];
 if(w.name==='Viscera Launcher'&&day.parityActor===i&&st.acidStamp!==stamp){
   st.acidStamp=stamp;out.push([d.sum(h,6),'acid']);
 }
 if(w.name==='Flesh Maul')e.parityFleshMaulExpiry=(e.parityStarts||0)+1;
 if(a.p.level>=14&&st.lifeBending!==ownerTurns(a)&&energy(a)){
   const recipients=day.party.filter((t,j)=>!t.dead&&!t.away&&allyGap(day,i,j)<=30&&t.hp<t.p.hp);
   const healing=recipients.some(t=>t.hp<t.p.hp*.75)&&pay(a);
   const rolled=psionicDice(a,day,i,1,{valuable:healing,need:healing?9:Infinity});
   st.lifeBending=ownerTurns(a);out.push([rolled,'necrotic']);
   if(healing)for(const t of recipients){t.hp=Math.min(t.p.hp,t.hp+rolled+a.p.stat[3]);if(t.hp){t.stable=false;t.failures=0;t.successes=0;}}
   note(a,'Life-Bending Weapons');
 }
 return out;
}
export function prepareBattle(day,i,e,near,h,opt={}){
 const a=day.party[i];if(!psi(a)||!a.bonus||!alive(a)||!e||e.hp<=0)return;
 const st=feature(a),l=a.p.level;
 if(sub(a,'Psykinetic')&&gap(day,i,e,near)<=30&&e.sight!==false&&['T','S','M','L'].includes(size(e))){
   a.bonus=false;const n=day.rd[i].die(4);
   if(!h.save(e,a.p.dc,0,false,i)){h.damage(e,n,'force');e.parityPushed=(e.parityPushed||0)+5*n;}
   note(a,'Telekinetic Bolt with d4');return;
 }
 if(sub(a,'Metamorph')&&(st.mutableUntil??0)<=ownerTurns(a)&&energy(a)&&
    (a.hp<a.p.hp*.7||opt.urgent&&e.m.cr>=l*.5)&&pay(a)){
   a.bonus=false;st.mutableUntil=ownerTurns(a)+(l>=10?100:10);
   a.temp=Math.max(a.temp,psionicDice(a,day,i,1)+a.p.stat[3]);
   if(l>=6&&a.hp<a.p.hp*.7&&pay(a))st.fleshDefenseUntil=st.mutableUntil;
   note(a,'Mutable Form');
 }
}

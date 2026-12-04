/* Mutually exclusive activations and separately paid Psi Dice printed in the October UA. */
import {feature,ownerTurns,spend,alive} from './parity_pool.mjs';
import {energy,psionicDice} from './parity_psion.mjs';
const form=(a,key,lv)=>alive(a)&&a.p.cls==='Psion'&&a.p.publication?.form===key&&a.p.level>=lv;
const pay=(a,n)=>spend(a,'psionicEnergy',a.p.publication?.chassis.energy?.[0]||0,n);
const note=(d,a,n)=>globalThis.residualEvent?.(d,a,n);
const physical=new Set(['acid','bludgeoning','cold','fire','lightning','piercing','poison','slashing','thunder']);
function decide(a,ctx){
 const mode=a.p.mode;
 if(ctx.gap||ctx.grappled||mode==='调研'&&!ctx.swim&&!ctx.climb)return {name:'Unnatural Flexibility'};
 if((mode==='救援'||mode==='变形')&&(ctx.swim||ctx.climb||ctx.dash))return {name:'Superior Stride'};
 const dtype=ctx.type==='mundane'?'bludgeoning':ctx.type;
 return {name:'Stony Epidermis',resistance:physical.has(dtype)?dtype:'bludgeoning'};
}
export function mutable(d,i,ctx={}){
 const a=d.party[i];if(!form(a,'Metamorph',10))return null;
 const st=feature(a);
 if((st.mutableUntil||0)<=ownerTurns(a)){
   if(!ctx.activate||!a.bonus||!pay(a,1))return null;
   a.bonus=false;st.mutableUntil=ownerTurns(a)+100;
   a.temp=Math.max(a.temp,psionicDice(a,d,i,1)+a.p.stat[3]);
 }
 if(st.mutableChoice?.until!==st.mutableUntil){
   st.mutableChoice={...decide(a,ctx),until:st.mutableUntil};note(d,a,st.mutableChoice.name);
 }
 return st.mutableChoice;
}
export function choice(a){return form(a,'Metamorph',10)&&(feature(a).mutableUntil||0)>ownerTurns(a)?feature(a).mutableChoice:null;}
export function resist(a,type){return choice(a)?.name==='Stony Epidermis'&&choice(a).resistance===type;}
export function concentrationEdge(a){return choice(a)?.name==='Stony Epidermis'?1:0;}
export function ac(a){return choice(a)?.name==='Unnatural Flexibility'?2:0;}
export function offer(a,n){
 if(form(a,'Psi Warper',3)&&n==='Misty Step'&&a.prepared.has(n)&&a.used.has(n)&&energy(a)>0)return ['psiMisty',2];
 if(form(a,'Psykinetic',14)&&n==='Telekinesis'&&a.prepared.has(n)&&energy(a)>=4)return ['psiTelekinesis',5];
 return null;
}
export function payment(a,n,q){
 if(q[0]!=='psiMisty'&&q[0]!=='psiTelekinesis')return false;
 if(!offer(a,n)||!pay(a,q[0]==='psiMisty'?1:4))return false;
 if(q[0]==='psiTelekinesis')feature(a).detachedTelekinesisUntil=ownerTurns(a)+10;
 return true;
}
export function subtleThought(a,n,prior){
 if(n!=='Detect Thoughts'||!form(a,'Telepath',3)||!a.prepared.has(n)||!prior&&!a.sccDay?.publicSite?.watched||!pay(a,1))return false;
 a.con=prior;feature(a).infiltratingUntil=ownerTurns(a)+10;
 note(a.sccDay,a,'Mind Infiltrator');return true;
}
export function teleportStrike(d,i,foes,near,h,opt){
 const a=d.party[i],e=foes[0];if(!form(a,'Psi Warper',6)||!a.bonus||!e||!alive(a)||a.slotTurn||!a.prepared.has('Misty Step'))return false;
 // A visible safe square and an actual positional gain are needed; do not
 // burn a spell merely to label an otherwise identical action as teleportation.
 const dist=a.windowTargetGap??d.combatReach??30;
 if(e.sight===false||e.barrier||e.sealed||dist<=30||dist>90||opt.rod)return false;
 if(e.board&&!e.board.pos)return false;
 const q=a.can('Misty Step');if(!q||!['psiMisty','free','slot'].includes(q[0]))return false;
 const n=h.cantrip(d,i,foes,false);if(!n||!a.prepared.has(n[0])||!a.p.publication.parity.psionSpells?.[n[0]])return false;
 a.bonus=false;a.pay('Misty Step',q);const moved=Math.min(30,Math.max(0,dist-30));
 if(e.board?.pos)e.board.pos[i]+=Math.sign(e.board.x-e.board.pos[i])*moved;
 if(d.residualPositions&&Number.isFinite(e.windowX))d.residualPositions[i]+=Math.sign(e.windowX-d.residualPositions[i])*moved;
 a.windowTargetGap=dist-moved;d.combatReach=dist-moved;
 h.castCantrip(d,i,foes,false,n,opt.round??1);note(d,a,'Teleporter Combat');return true;
}
export function rebound(d,i,e,face,hit,baseAC,h){
 const a=d.party[i];if(!form(a,'Psykinetic',6)||!e||e.hp<=0||face===20||face+hit<baseAC||face+hit>=baseAC+5||
    e.sight===false||!pay(a,1))return false;
 const total=psionicDice(a,d,i,2)+a.p.stat[3],saved=h.save(e,a.p.dc,1,false,i,{expected:total});
 const dmg=h.damage(e,saved?Math.floor(total/2):total,'force','self',{owner:i});a.temp=Math.max(a.temp,dmg);
 note(d,a,'Rebounding Field');return true;
}
export function crush(d,i,name,foes){
 const a=d.party[i];if(name!=='Telekinetic Crush'||!form(a,'Psykinetic',10)||!a.prepared.has(name)||
     !foes.some(e=>e.hp>0&&!e.sealed&&!e.barrier)||!pay(a,1))return 0;
 for(const e of foes)if(e.hp>0)e.residualHalfSpeed={a,until:ownerTurns(a)+1};
 note(d,a,'Enhanced Telekinetic Crush');return psionicDice(a,d,i,1);
}
export function shatter(d,i,e,foes){
 const a=d.party[i];if(!form(a,'Psi Warper',6)||!a.prepared.has('Shatter')||!energy(a))return null;
 const pos=x=>Number.isFinite(x.windowX)?[x.windowX,x.windowY||0]:Number.isFinite(x.x)?[x.x,x.y||0]:null;
 const first=pos(e),dist=q=>{const p=pos(q);if(first&&p)return Math.hypot(first[0]-p[0],first[1]-p[1]);
   return Number.isFinite(d.residualSite?.spacing)?Math.abs(foes.indexOf(q)-foes.indexOf(e))*d.residualSite.spacing:Infinity;};
 const group=foes.filter(q=>q.hp>0&&!q.sealed&&!q.barrier&&dist(q)<=20);
 if(!group.some(q=>dist(q)>10)||!pay(a,1))return null;
 note(d,a,'Warp Space');return group;
}
export function swap(d,i,e,within){
 const a=d.party[i];if(!form(a,'Psi Warper',10)||!a.react||!e||e.sight===false||a.hp>a.p.hp*.45||!energy(a))return i;
 const other=(d.battleIds||[]).filter(j=>j!==i&&alive(d.party[j])&&!d.party[j].incapacitated&&
   within(i,j)!==null&&within(i,j)<=30&&d.party[j].hp/d.party[j].p.hp>.6&&d.party[j].p.ac>=a.p.ac+2)
   .sort((j,k)=>d.party[k].p.ac-d.party[j].p.ac)[0];
 if(other===undefined||!pay(a,1))return i;
 a.react=false;
 for(const grid of new Set([e.board?.pos,d.residualPositions,d.residualStand].filter(Boolean)))
   [grid[i],grid[other]]=[grid[other],grid[i]];
 note(d,a,'Duplicitous Target');return other;
}

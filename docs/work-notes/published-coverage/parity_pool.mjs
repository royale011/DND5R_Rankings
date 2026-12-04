/* Actual actor-owned resources and target facts used by the expansion rules. */
import fs from 'node:fs';
const details=JSON.parse(fs.readFileSync(new URL('./source-effects-target-sizes.json',import.meta.url),'utf8'));
const printed=JSON.parse(fs.readFileSync(new URL('./parity-targets.json',import.meta.url),'utf8'));
const facts=Object.fromEntries([...new Set([...Object.keys(details),...Object.keys(printed)])]
  .map(name=>[name,{...details[name],...printed[name]}]));
export const plan=a=>a?.p?.publication?.parity;
export const body=a=>a?.p?.publication?.chassis||{};
export const alive=a=>!!a&&a.hp>0&&!a.dead&&!a.away;
export const ledger=a=>a.special.pubUsed??={};
export function spent(a,k){return ledger(a)[k]||0;}
export function left(a,k,max){return Math.max(0,(max||0)-spent(a,k));}
export function spend(a,k,max,n=1){
  if(n<=0||left(a,k,max)<n)return false;
  ledger(a)[k]=spent(a,k)+n;a.spent=(a.spent||0)+1;return true;
}
export function recover(a,k,n=Infinity){ledger(a)[k]=Math.max(0,spent(a,k)-n);}
export const feature=a=>a.special.parity??={};
export const turn=(day,i)=>day.battleIds?.length?(day.parityTurn??((day.at??0)+':'+i)):('task/'+(day.at??0)+':'+i);
export const ownerTurns=a=>a.special?.ownerTurns??0;
export const sourceData=e=>facts[e?.m?.name]||facts[e?.m?.printed]||{};
export function size(e){
  const n=e?.m?.size??sourceData(e).size;
  return Array.isArray(n)?n[0]:n;
}
export function resist(m,ty){return m?.immune?.includes(ty)?0:m?.resist?.includes(ty)?.5:1;}
export const caster=e=>e?.m?.spellcaster??sourceData(e).spellcaster??false;
export function gap(day,i,e,near){
  if(typeof near==='number')return near;
  if(e?.board?.pos)return Math.abs(e.board.pos[i]-e.board.x);
  if(typeof e?.distanceTo==='function')return e.distanceTo(i);
  if(Number.isFinite(day.party?.[i]?.windowTargetGap))return day.party[i].windowTargetGap;
  if(near)return 5;
  return day.combatReach??60;
}
export function allyGap(day,i,j){
  if(i===j)return 0;
  if(typeof day.partyGap==='function')return day.partyGap(i,j);
  return (day.combatReach??60)<=30?15:Math.abs(i-j)<=1?25:45;
}
export function note(a,name){if(a?.special?.collectParityReceipts){const x=a.special.parityReceipts??={};x[name]=(x[name]||0)+1;}}
export function rollDamage(d,n,faces,max=false){return max?n*faces:d.sum(n,faces);}
export function perish(e){return !e||e.hp<=0||e.barrier||e.sealed;}
export function subset(day,e,feet){
 const foes=day.parityFoes||[e];
 return foes.filter(other=>{
   if(perish(other))return false;
   if(other===e)return true;
   if(typeof e.distanceFromEnemy==='function')return e.distanceFromEnemy(other)<=feet;
   if(Number.isFinite(e.x)&&Number.isFinite(other.x))
     return Math.hypot(other.x-e.x,(other.y||0)-(e.y||0))<=feet;
   const known=day.parityGroupSpacing;
   if(!Number.isFinite(known))return false;
   return known*Math.abs(foes.indexOf(e)-foes.indexOf(other))<=feet;
 });
}

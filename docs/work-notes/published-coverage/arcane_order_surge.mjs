/* One printed resource shared by every class-prepared Magus spell. */
export const token='lesserSpellSurge';
export const mark='long/Lesser Spell Surge';
export function payment(a,n,min=0,options={}){
  const rule=a.p.publication?.magusSurge;
  if(!rule||a.p.level<7||a.hp<=0||a.dead||a.rageOn||a.used.has(mark)||!a.prepared.has(n))return null;
  const sp=rule.spells[n];
  if(!sp||sp.level<=0||Math.max(min,sp.level)>rule.rank)return null;
  if(sp.v&&options.canSpeak===false||sp.s&&options.canGesture===false)return null;
  if(sp.m&&(sp.needReal?!options.material:options.hasFocus===false&&!options.material))return null;
  if(sp.unit==='reaction'&&(!a.react||options.reactionAvailable===false))return null;
  if(sp.unit==='bonus'&&(!a.bonus||options.bonusAvailable===false))return null;
  if(sp.unit==='action'&&options.mainAvailable===false)return null;
  return [token,rule.rank,{material:!!options.material,hasFocus:options.hasFocus,canSpeak:options.canSpeak,
    canGesture:options.canGesture,mainAvailable:options.mainAvailable,offTurn:!!options.offTurn}];
}
export function select(a,n,min,options){
  const gift=payment(a,n,min,options);
  if(options.surgeOnly)return gift;
  if(!gift)return null;
  const rank=Math.max(min,a.p.publication.magusSurge.spells[n].level);
  const native=a.slotTurn&&!options.offTurn?-1:a.slots.findIndex((v,i)=>v>0&&i+1>=rank);
  // A cheap slot leaves the shared daily cast available for an expensive
  // action or a later reaction. A top-rank native slot has broader uses.
  return native<0||native+1>=gift[1]?gift:null;
}
export function pay(a,n,offer,options=offer?.[2]||{}){
  if(offer?.[0]!==token)return false;
  const real=payment(a,n,0,options);
  if(!real||real[1]!==offer[1])return false;
  a.used.add(mark);
  const unit=a.p.publication.magusSurge.spells[n].unit;
  if(unit==='reaction')a.react=false;
  if(unit==='bonus')a.bonus=false;
  if(globalThis.magusSurgeObserved)globalThis.magusSurgeObserved(n,real[1],unit);
  return true;
}

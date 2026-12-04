/* State and event hooks for the four printed rods. An inventory entry alone
   does not activate a held object. Only actual owner turns replenish dice. */
const items=new WeakMap();
const condition=(a,name)=>!!(a?.[name]||a?.special?.[name]||a?.conditions?.has?.(name)||a?.conditions?.includes?.(name));
export function held(a,name){
  return !!a&&a.p?.cls==='Warlord'&&a.p.publication?.bannerChoice?.flags?.includes(name)&&
    !a.dead&&!a.away&&a.hp>0&&!condition(a,'unconscious')&&!a.special?.droppedBanners;
}
function record(a,event){a.w?.vectorEvent?.(event);}
function ledger(a){
  if(!items.has(a))items.set(a,{charges:4,lastDawn:0,lastStart:null});
  return items.get(a);
}
export function range(a,activation,feet){
  return Number.isFinite(feet)&&feet>5&&['action','bonus','reaction'].includes(activation)&&held(a,'command')?2*feet:feet;
}
export function fearEdge(a,recipient,feet,{allied=true,frightened=false}={}){
  return Boolean(frightened&&allied&&feet<=30&&held(a,'dauntless')&&!condition(a,'frightened')&&!condition(a,'incapacitated')&&recipient&&!recipient.dead);
}
export function turn(a,dice,ctx,remaining,recover){
  if(!held(a,'everlasting')||ctx.turnId===ledger(a).lastStart)return 0;
  ledger(a).lastStart=ctx.turnId;
  if(remaining!==0)return 0;
  const amount=dice.die(4);
  recover(amount);
  record(a,{type:'outcome',action:'Everlasting Banner',actor:a.p.vectorActor??'candidate',target:a.p.vectorActor??'candidate',
    at:ctx.turnId,unit:'leadership_dice',before:0,cost:{},after:amount,actual:amount});
  return amount;
}
export function dawn(a,n,dice){
  if(!a?.p?.publication?.bannerChoice?.flags?.includes('life'))return;
  const v=ledger(a);
  while(v.lastDawn<n){v.lastDawn++;if(v.charges<4)v.charges=Math.min(4,v.charges+dice.die(4));}
}
export function offer(a,feet,missing,bonus,dice,{available,spend,faces},context={}){
  if(!held(a,'life')||condition(a,'incapacitated')||!bonus||!a.bonus||feet>60||!(missing>0)||!ledger(a).charges)return null;
  const left=available();
  if(left<1||faces<=0)return null;
  const n=Math.min(left,Math.max(1,Math.ceil((missing-10)/((faces+1)/2))));
  const size=Math.min(n,context.conserve?1:n);
  return {name:'Banner of Life',value:Math.min(missing,10+size*(faces+1)/2),run(){
    if(!a.bonus||ledger(a).charges<1||!spend(size))return 0;
    a.bonus=false;
    const charges=ledger(a).charges--;const roll=10+dice.sum(size,faces);const actual=Math.max(0,Math.min(missing,roll));
    record(a,{type:'outcome',action:'Banner of Life',actor:a.p.vectorActor??'candidate',target:context.target??'one field patient',
      at:context.turnId??null,unit:'HP',before:{charges,missing},cost:{bonus:1,charge:1,leadership:size},
      rolled:roll,actual,after:{charges:charges-1,missing:missing-actual}});
    return actual;
  }};
}
export function combatAid(day,i,ids,ctx,distance,api){
  const a=day.party[i];if(!held(a,'life')||!a.bonus)return false;
  const candidates=ids.filter(j=>{
    const p=day.party[j];return p&&!p.dead&&!p.away&&!p.healingBlocked&&p.hp<p.p.hp&&distance(day,i,j,ctx)<=60;
  }).sort((j,k)=>{
    const v=b=>b.hp===0?1000+b.p.hp:(b.p.hp-b.hp)/b.p.hp;
    return v(day.party[k])-v(day.party[j])||j-k;
  });
  if(!candidates.length)return false;
  const j=candidates[0],t=day.party[j],missing=t.p.hp-t.hp;
  // Choose from current injuries, before rolling. A slight injury may retain
  // the bonus action, charge and dice for one of the class's other commands.
  if(t.hp>0&&t.hp/t.p.hp>(a.policy===2?.35:.55))return false;
  const move=offer(a,distance(day,i,j,ctx),missing,true,day.rd[i],api,
                   {turnId:ctx.turnId,target:t.p.vectorActor??String(j),conserve:a.policy===2&&t.hp>0});
  if(!move)return false;
  const gain=move.run();
  if(!gain)return false;
  t.hp+=gain;t.failures=0;t.successes=0;t.stable=false;
  return true;
}
export function state(a){const p=ledger(a);return {lifeCharges:p.charges,lastDawn:p.lastDawn,lastStart:p.lastStart};}

import {chooseCommand} from './command_effects.mjs';
// Pure player policy. Inputs are immutable observations, own resources and an
// explicit safety preference. No Actor, private NPC record, RNG or result API.
export const distance=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
const close=(a,b,n=5)=>distance(a,b)<=n+1e-8;
const step=(a,b,n)=>{const d=distance(a,b);return d<=n?[...b]:a.map((x,i)=>x+(b[i]-x)*n/d);};
const byId=(a,b)=>a.id.localeCompare(b.id);
const segmentDistance=(a,b,p)=>{
  const dx=b[0]-a[0],dy=b[1]-a[1],n=dx*dx+dy*dy;
  const t=n?Math.max(0,Math.min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/n)):0;
  return distance([a[0]+t*dx,a[1]+t*dy],p);
};
function throughSpace(a,b,p){
  const length=distance(a,b);if(!length)return 0;
  const ux=(b[0]-a[0])/length,uy=(b[1]-a[1])/length,x=p[0]-a[0],y=p[1]-a[1];
  const along=x*ux+y*uy,off=x*uy-y*ux,r2=2.5**2-off**2;
  if(r2<=0)return 0;
  const span=Math.sqrt(r2);return Math.max(0,Math.min(length,along+span)-Math.max(0,along-span));
}
// Existing continuous-feet surface: 5-ft creature footprints, allied space
// costs extra movement. Leaving a visible hostile reach is not implemented.
export function movementCost(view,to){
  return distance(view.point,to)+view.allies.filter(a=>a.id!==view.actorId)
    .reduce((n,a)=>n+throughSpace(view.point,to,a.point),0);
}
export function moveOffer(view,to){
  if(view.movement<1e-6||distance(view.point,to)<1e-6)return null;
  let lo=0,hi=distance(view.point,to);
  for(let n=0;n<30;n++){const mid=(lo+hi)/2;
    if(movementCost(view,step(view.point,to,mid))<=view.movement)lo=mid;else hi=mid;}
  let end=step(view.point,to,lo);
  if(distance(end,to)<1e-6&&movementCost(view,to)<=view.movement)end=[...to];
  if(distance(view.point,end)<1e-6)return null;
  const occupied=view.foes.find(f=>segmentDistance(view.point,end,f.point)<5-1e-7);
  if(occupied)return {kind:'move',to:end,status:'unbound',reason:'hostile-space traversal is not bound',target:occupied.id};
  const leaving=view.foes.find(f=>segmentDistance(view.point,end,f.point)<=5+1e-8&&distance(end,f.point)>5+1e-8);
  if(leaving)return {kind:'move',to:end,status:'unbound',reason:'leaving hostile reach requires an opportunity-attack binding',target:leaving.id};
  if(view.allies.some(a=>a.id!==view.actorId&&distance(end,a.point)<5-1e-7))
    return {kind:'move',to:end,status:'unbound',reason:'ending in another creature space'};
  return {kind:'move',to:end,cost:movementCost(view,end),status:'ready'};
}
const workPoints=vent=>[[vent[0]-5,0],[vent[0]-3,-4],[vent[0]-3,4],[vent[0],-5],[vent[0],5]];
function goalPoint(view,actor){
  return workPoints(view.vent.point).filter(p=>!view.allies.some(a=>a.id!==actor.id&&distance(a.point,p)<5-1e-7))
    .sort((a,b)=>distance(actor.point,a)-distance(actor.point,b))[0]??null;
}
export function workAssignment(view){
  if(view.vent.condition!=='intact')return null;
  const choices=[];
  for(const actor of view.allies.filter(a=>a.canAct))for(const item of view.items.filter(x=>x.strongWhack)){
    if(item.placement==='held'&&item.holder!==actor.id)continue;
    const goal=goalPoint(view,actor);if(!goal)continue;
    const acquire=item.holder===actor.id?0:Math.max(0,distance(actor.point,item.point)-5);
    const after=acquire?step(actor.point,item.point,acquire):actor.point;
    const interactions=item.placement==='held'&&item.holder===actor.id?0:1;
    choices.push({actorId:actor.id,item:item.id,goal,feet:acquire+distance(after,goal),interactions,
      tool:item.type==='tool'?0:1});
  }
  return choices.sort((a,b)=>a.feet-b.feet||a.interactions-b.interactions||a.tool-b.tool||a.actorId.localeCompare(b.actorId)||a.item.localeCompare(b.item))[0]??null;
}
function interaction(view,kind,item,extra={}){
  const channel=!view.objectUsed?'object':view.main?'main':null;
  return channel?{kind,item,channel,status:'ready',...extra}:null;
}
function freeHand(view,keep=[]){
  const item=view.hands.find(id=>!keep.includes(id));
  return item?interaction(view,'stow',item):null;
}
export function fungiCandidates(view){
  const out=[];
  if(!view.canAct)return out;
  if(view.prone&&view.movement>=Math.floor(view.speed/2)&&view.speed>0)
    out.push({kind:'stand',status:'ready'});
  const heal=view.spells.find(s=>s.name==='Healing Word'&&s.ready);
  if(heal&&view.bonus){
    const patient=view.allies.filter(a=>a.down&&!a.dead&&close(view.point,a.point,60)).sort(byId)[0];
    if(patient)out.push({kind:'cast',spell:heal.name,target:patient.id,channel:'bonus',status:'ready'});
  }
  const work=workAssignment(view);
  if(work&&work.actorId===view.actorId&&(view.preference==='rush'||!view.foes.length)){
    const item=view.items.find(x=>x.id===work.item);
    if(item.holder!==view.actorId||item.placement!=='held'){
      if(!close(view.point,item.point))out.push(moveOffer(view,step(view.point,item.point,Math.max(0,distance(view.point,item.point)-5))));
      else if(!view.freeHands)out.push(freeHand(view));
      else out.push(interaction(view,item.holder===view.actorId?'draw':'take',item.id));
    }else if(!close(view.point,view.vent.point))out.push(moveOffer(view,work.goal));
    else if(view.main)out.push({kind:'whack',item:item.id,status:'ready'});
  }
  if(view.main){
    const spell=view.spells.find(s=>s.name==='Command');
    const c=chooseCommand({word:view.commandPreference,available:spell?.ready===true,
      targets:view.foes.map(t=>({id:t.id,creature:true,visible:true,distance:distance(view.point,t.point)}))});
    if(c)out.push({kind:'cast',spell:'Command',word:c.word,target:c.targetIds[0],channel:'main',status:'ready'});
  }
  if(view.main&&view.foes.length){
    const target=[...view.foes].sort((a,b)=>distance(view.point,a.point)-distance(view.point,b.point)||byId(a,b))[0];
    for(const name of ['Magic Missile','Ray of Frost','Sacred Flame','Eldritch Blast']){
      const spell=view.spells.find(s=>s.name===name);
      if(!spell||!spell.eligible||!close(view.point,target.point,spell.range))continue;
      if(spell.ready){out.push({kind:'cast',spell:name,target:target.id,channel:'main',status:'ready'});break;}
      if(spell.handsBlocked){out.push(freeHand(view));break;}
    }
    const weapon=view.weapons.find(w=>w.ready!==false&&w.name===(close(view.point,target.point)?'Rapier':'Shortbow'));
    if(weapon&&close(view.point,target.point,weapon.range)){
      const item=view.items.find(x=>x.id===weapon.id),held=item?.holder===view.actorId&&item.placement==='held';
      const accessible=item&&(item.holder===view.actorId||item.placement!=='held'&&close(view.point,item.point));
      const need=held?weapon.hands-1:weapon.hands;
      if(accessible&&view.freeHands<need)out.push(freeHand(view,[weapon.id]));
      else if(accessible)out.push({kind:'attack',item:weapon.id,target:target.id,draw:!held,status:'ready'});
    }
  }
  return out.filter(Boolean);
}
export function chooseFungiAction(view){return fungiCandidates(view).find(a=>a.status==='ready')??{kind:'wait',status:'ready'};}

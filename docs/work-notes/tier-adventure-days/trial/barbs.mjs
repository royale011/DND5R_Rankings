/* SCC p.38. The UA Silverquill subclass feature is a different source. */
import {SCC,barbsMode} from './barbs-profiles.mjs';
import {hasForesight} from '../../published-coverage/parity_psion.mjs';
import {beastAdvantage} from '../../published-coverage/parity_kindred.mjs';

export function barbsAvailable(a){
  const p=a.p;
  return a.prepared.has(SCC)||p.free?.has(SCC)||p.mastery?.has(SCC)||p.arcanum?.has(SCC)||p.gear?.has('sccEnspelledStaff')||
    !!p.publication?.equipment?.spell?.includes(SCC)||!!p.publication?.chassis?.originalSpells?.some(x=>x.name===SCC);
}
function trace(day,type,details){
  if(day.w?.barbsTrace)day.w.barbsTrace(type,details);
}
function extraDie(day,fallback){
  // Extra reaction/advantage dice have their own stream. Unchanged future rolls retain their paired seed.
  if(day.sccRandom===undefined)day.sccRandom=((day.envSeed??713)^0xe39142a1)>>>0||1;
  let x=day.sccRandom;x^=x<<13;x^=x>>>17;x^=x<<5;day.sccRandom=x>>>0;
  return day.sccTestDie?day.sccTestDie():1+Math.floor(day.sccRandom/4294967296*20);
}
export function advanceBarbs(day,seconds){
  day.sccTime=(day.sccTime??0)+seconds;
}
export function barbsTurn(day,owner){
  day.sccTurn=owner;
}
export function attachBarbs(day){
  for(let i=0;i<day.party.length;i++){
    const a=day.party[i];a.sccDay=day;a.sccIndex=i;
  }
}
function inert(a){return !a||a.hp<=0||a.dead||a.away||a.incapacitated||a.special?.incapacitated;}
function blind(a){return a.blinded||a.special?.blinded||a.blind;}
function pending(day,a){return a?.special?.sccAdvUntil>(day.sccTime??0);}
export function barbsEdge(a,edge=0,hasDisadvantage=false){
  const day=a?.sccDay;if(!day||!pending(day,a))return edge;
  delete a.special.sccAdvUntil;
  trace(day,'spent-advantage',{who:a.sccIndex});
  return hasDisadvantage||edge<0?0:Math.max(1,edge);
}
export function barbsFace(a,d,edge=0,hasDisadvantage=false){
  const day=a?.sccDay;
  const negative=hasDisadvantage||edge<0;
  if(day&&(hasForesight(a,day)||beastAdvantage(a)))edge=negative?0:Math.max(edge,1);
  let face=d.die(20);
  if(!day||!pending(day,a))return edge>0?Math.max(face,d.die(20)):edge<0?Math.min(face,d.die(20)):face;
  const effective=barbsEdge(a,edge,negative);
  if(effective>0)return Math.max(face,edge>0?d.die(20):extraDie(day,d));
  return face;
}
export function barbsTest(a,d,dc,mod,edge=0){
  if(!edge&&(!a?.sccDay||!pending(a.sccDay,a)&&!hasForesight(a,a.sccDay)&&!beastAdvantage(a))&&typeof d.test==='function')return d.test(dc,mod);
  return barbsFace(a,d,edge)+mod>=dc;
}
function observable(day,e,i){
  const caster=day.party[i],target=e.target;
  if(inert(caster)||blind(caster)||
     e.visible===false||e.totalCover||target?.dead||target?.sealed||target?.m?.type==='object'||
     target?.barrier&&['Wall of Force','Wall of Stone'].includes(target.spell))return false;
  if((target?.invisible||target?.hidden)&&!caster.special?.seeInvisible&&caster.con!=='See Invisibility'&&caster.con!=='True Seeing')return false;
  if(e.canSee&&!e.canSee(i))return false;
  if(e.board){if(!e.board.inRoom[i])return false;return Math.abs(e.board.pos[i]-e.board.x)<=60;}
  const distance=e.distanceOf?e.distanceOf(i):e.distance??day.sccDistances?.get(i)??day.combatReach;
  return Number.isFinite(distance)&&distance<=60;
}
function allyDistance(day,e,from,to){
  if(from===to)return 0;
  if(e.allyDistance)return e.allyDistance(from,to);
  if(e.board)return e.board.inRoom[from]&&e.board.inRoom[to]?Math.abs(e.board.pos[from]-e.board.pos[to]):Infinity;
  const a=day.sccDistances?.get(from),b=day.sccDistances?.get(to);
  return Number.isFinite(a)&&Number.isFinite(b)?Math.abs(a-b):e.alliesTogether?0:Infinity;
}
function gift(day,e,from,ids){
  for(const q of e.otherRecipients??[]){
    if(q.target===e.target||q.target?.dead||q.visible===false||q.distance>60||!q.nextTest||pending(day,q.target))continue;
    q.target.special??={};q.target.sccDay=day;q.target.special.sccAdvUntil=(day.sccTime??0)+60;
    trace(day,'granted-advantage',{who:'protected creature',caster:from});return 'protected creature';
  }
  const order=e.recipientOrder??day.sccNext??ids;
  for(const n of [...new Set([...order,from,...ids])]){
    if(!ids.includes(n)||n===e.triggerActor)continue;
    const a=day.party[n];
    const caster=day.party[from],hidden=a?.special?.invisible&&n!==from&&!caster.special?.seeInvisible&&caster.con!=='True Seeing';
    if(!a||a.dead||a.away||pending(day,a)||hidden||e.canSeeAlly&&!e.canSeeAlly(from,n)||allyDistance(day,e,from,n)>60)continue;
    a.special.sccAdvUntil=(day.sccTime??0)+60;
    trace(day,'granted-advantage',{who:n,caster:from});
    return n;
  }
  return -1;
}
function willing(day,e,payment){
  if(e.choose===false||e.legendarySuccess&&!e.giftOnly||e.automatic||!e.hostile&&e.choose!==true)return false;
  if(day.policy===2&&!e.critical&&!e.urgent)return false;
  if(payment[0]==='slot'&&payment[1]>=4&&!e.urgent&&!e.critical)return false;
  return true;
}
export function sccSuccess(day,e){
  const face=e.face;
  if(day.sccRollEligible&&!day.sccRollEligible(e.target,e))return face;
  if(barbsMode(day.w)!=='on'||e.success!==true||!Number.isInteger(face)||face<1||face>20||
    !['attack','check','save'].includes(e.kind)||e.legendarySuccess&&!e.giftOnly||e.automatic)return face;
  const ids=e.ids??day.battleIds??day.party.map((_,i)=>i);
  const current=e.turnOwner??day.sccTurn;
  let chosen,price=Infinity;
  for(const i of ids){
    const a=day.party[i];
    if(!a?.react||!barbsAvailable(a)||!observable(day,e,i))continue;
    const own=current===i;
    const pay=a.can(SCC,0,{offTurn:!own});
    if(!pay||!willing(day,e,pay)||e.preferShield===i)continue;
    if(e.shieldCost!==undefined&&pay[0]==='slot'&&pay[1]>=e.shieldCost)continue;
    const noComponents=pay[0]==='bookItem'||pay[0]==='sccStaff'||pay[0]==='mastery'&&a.p.barbsRote===true;
    if(!noComponents&&(a.silenced||a.special?.silenced||e.silenced?.(i)))continue;
    const cost=pay[0]==='slot'?pay[1]:.1;
    if(cost<price){chosen=[i,a,pay,own];price=cost;}
  }
  if(!chosen)return face;
  const [i,a,pay,own]=chosen,prior=a.slotTurn;
  a.pay(SCC,pay);
  if(!own)a.slotTurn=prior;
  a.react=false;
  const visibleCast=!['bookItem','sccStaff'].includes(pay[0])&&!(pay[0]==='mastery'&&a.p.barbsRote);
  const foe=e.target;
  if(visibleCast&&foe?.m?.name==='Vecna the Archlich'&&foe.sight&&foe.reactions>0&&!foe.reacted){
    foe.reactions--;foe.reacted=true;
    if(pay[1]<=4||hostileCheck(day,foe,day.r,6,10+pay[1],{ids,turnOwner:current,distanceOf:e.distanceOf,distance:e.distance})){
      a.hit(day.r.sum(3,6),day.r);
      trace(day,'cast',{kind:e.kind,caster:i,receiver:-1,payment:pay[0],rank:pay[1],before:face,after:face,changed:false,countered:true,ownTurn:own});
      return face;
    }
  }
  const original=e.unresolvedAdvantage?Math.max(face,extraDie(day,e.dice)):face;
  const second=extraDie(day,e.dice),lower=Math.min(original,second);
  const receiver=gift(day,e,i,ids);
  const reversed=!e.legendarySuccess&&!!e.test&&!e.test(lower);
  if(reversed&&e.kind==='save')day.sccReversedSave=e.target??true;
  trace(day,'cast',{kind:e.kind,caster:i,receiver,payment:pay[0],rank:pay[1],before:original,after:lower,
                    changed:e.test?reversed:null,ownTurn:own});
  return e.legendarySuccess?face:lower;
}
export function usedLegendary(day,target){
  if(day.sccReversedSave===(target??true))trace(day,'legendary-spent',{});
  day.sccReversedSave=null;
}
export function hostileCheck(day,target,d,mod,dc,options={}){
  const face=d.die(20),ok=face+mod>=dc;
  if(!ok||!day.canBarb)return ok;
  return sccSuccess(day,{kind:'check',target,board:target?.board,face,success:true,hostile:true,urgent:true,
    test:n=>n+mod>=dc,...options})+mod>=dc;
}
export function simpleEnemySave(day,target,dc,stat,owner=-1,magic=false,options={}){
  day.sccReversedSave=null;
  const bonus=target.m.save[stat],d=day.r;
  let face=d.die(20);const unrolled=magic&&target.m.mr&&face+bonus>=dc;
  if(magic&&target.m.mr&&face+bonus<dc)face=Math.max(face,d.die(20));
  if(face+bonus>=dc&&(day.canBarb||options.ids)&&barbsMode(day.w)==='on')face=sccSuccess(day,{kind:'save',target,board:target.board,
    face,success:true,hostile:true,urgent:!!options.urgent,turnOwner:day.sccTurn??owner,unresolvedAdvantage:unrolled,
    test:n=>n+bonus>=dc,...options});
  return face+bonus>=dc;
}
export function barbsFieldSave(day,bonus,dc,options={}){
  day.sccReversedSave=null;
  const first=day.r.die(20);
  const f=options.edge<0?Math.min(first,day.r.die(20)):options.edge>0?Math.max(first,day.r.die(20)):first;
  const final=f+bonus>=dc&&day.canBarb?sccSuccess(day,{kind:'save',face:f,success:true,hostile:true,ids:[0],distance:day.sccFieldDistance,
    turnOwner:0,test:n=>n+bonus>=dc,...options}):f;
  options.onResolved?.(final,bonus,dc);
  return final+bonus>=dc;
}

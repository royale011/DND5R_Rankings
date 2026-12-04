/* Actual field events for the KCLL Warlord. Each helper changes the existing
   requested actor's roll or legal position, never adds a separate score. */
import {isWarlord,pool,available,spendLeadership,prepareForBattle} from './warlord_runtime.mjs';
const set=new WeakMap();
function feature(a,n){
  if(!isWarlord(a))return false;
  if(!set.has(a.p))set.set(a.p,new Set(a.p.publication.rules.filter(e=>e.warlordBook==='KT-CLL').map(e=>e.name)));
  return set.get(a.p).has(n);
}
function mark(a,id={}){return {turnId:id.turnId??'field/'+(a.special.ownerTurns??0),seconds:id.seconds??0};}
const active=a=>a&&a.hp>0&&!a.dead;
export function fieldInitiative(a,totals,distances,rival,d,{hidden=[],willing=[],ownerTotal,ownerSurprised=false}={}){
  const result=totals.slice();if(!isWarlord(a)||!active(a))return result;
  if(feature(a,'Concealed Approach'))for(let j=0;j<result.length;j++){
    if(distances[j]<=30&&hidden[j]===true)result[j]+=a.p.stat[4];
  }
  if(!feature(a,'Battle Plans'))return result;
  // The Warlord's own roll is not one of the three designated crew rolls.
  const first=ownerTotal??((ownerSurprised?Math.min(d.die(20),d.die(20)):d.die(20))+a.p.stat[1]+a.p.stat[3]);
  const reducible=result.map((n,i)=>[n,i]).filter(([n,i])=>distances[i]<=60&&willing[i]!==false&&n<=rival&&n<first).sort((a,b)=>a[0]-b[0]);
  if(reducible.length){const j=reducible[0][1];a.special.ktFieldOwnInit=result[j];result[j]=first;}
  return result;
}
export function fieldSavingEdges(a,distances,q,d,{
  id=4,ownerAlsoAffected=false,sameEffect=[],ownerBaseTotal,ownerBonus=0,ownerAdvantage=false
}={}){
  const off=distances.map(()=>false);
  if(id!==4||!active(a)||!feature(a,'Bulwark')||!ownerAlsoAffected||sameEffect.every(x=>!x))return off;
  const j={str:0,dex:1,con:2,int:3,wis:4,cha:5}[q.attr];if(j===undefined)return off;
  const die=()=>d.die(20),face=ownerBaseTotal===undefined?(ownerAdvantage?Math.max(die(),die()):die()):0;
  const actual=ownerBaseTotal??(face+a.p.save[j]+ownerBonus-2*(a.exhaust??0));
  if(actual<q.dc)return off;
  return distances.map((r,i)=>r<=30&&sameEffect[i]===true);
}
// ID9 first subcase names one recipient's weapon attack. Declare Help before the
// d20. Supply an available bonus action, target distance and ally communication.
// If the same ally has generic Help already, the edge cannot be doubled;
// the Noble's attack modifier and the optional paid die remain separate.
export function fieldHelpAttack(a,d,{
  eligibleAttack=true,bonus=true,recipientHears=true,enemyDist=30,allyDist=30,alreadyAdvantage=false,
  initiateFirstAttack=false,commanderFree=true,spendOnLaterRoll=true,ctx={}
}={}){
  const result={advantage:alreadyAdvantage,flat:0,afterVisibleRoll:()=>0,via:''};
  if(!active(a)||!isWarlord(a)||!eligibleAttack)return result;
  const c=mark(a,ctx),faces=pool(a).faces;
  const canHelp=feature(a,'Leadership Dice')&&bonus&&a.bonus&&recipientHears&&enemyDist<=30;
  const free=feature(a,'Tireless Leader')||commanderFree&&feature(a,'Keen Pointer')&&enemyDist<=5;
  const noble=feature(a,'Charismatic Leadership');
  if(canHelp&&(free||available(a,c)>=1)&&(!alreadyAdvantage||noble||feature(a,'Press the Attack'))){
    if(!spendLeadership(a,1,c,{free}))return result;
    a.bonus=false;result.advantage=true;result.flat=noble?a.p.stat[5]:0;result.via='Helpful Word';
    let used=false;
    result.afterVisibleRoll=(margin,face)=>{
      if(used||!spendOnLaterRoll||face===1||face===20||margin<1||margin>faces||!feature(a,'Press the Attack')||!a.react||!spendLeadership(a,1,c))return 0;
      used=true;a.react=false;return d.die(faces);
    };
  }else if(initiateFirstAttack&&feature(a,'Call to Arms')&&allyDist<=60&&recipientHears){
    result.advantage=true;result.via='Call to Arms';
  }
  return result;
}
// ID0/2 protected patients are plain objects in the field engine. Borrow only
// their real HP/THP and their specified Hit Dice. A missing HD inventory means 0.
export function fieldPreparation(a,patients,d,{
  minutes=0,mainAvailable=true,timeBeforeThreat=true,ctx={},dice=1,freeD4=false
}={}){
  if(!active(a)||!isWarlord(a)||!timeBeforeThreat||minutes<1||!mainAvailable)return [];
  const eligible=patients.filter(x=>x&&!x.dead);
  for(const pt of eligible){pt.special??={};}
  return prepareForBattle(a,eligible,d,minutes,mark(a,ctx),{n:dice,useSubstitute:freeD4});
}
export function fieldZero(a,patient,distance,{
  killedOutright=false,seesOrHears=true,alreadyBenefited=false,justDropped=false
}={}){
  if(!active(a)||!feature(a,'Invincible Legion')||!justDropped||distance>60||!seesOrHears||killedOutright||
     patient.dead||patient.hp!==0||alreadyBenefited||patient.ktInvincibleLong)return false;
  patient.hp=1;patient.ktInvincibleLong=true;patient.stable=false;patient.failures=0;return true;
}
export function fieldProtectAttack(a,{
  distance,firstHostileFirstAttack=false,targetIsOther=true,alreadyDisadvantage=false,
  enemyCanAttackDancer=false,distractActive=false,rolledD20=0,currentBonus=0,roll=null,ctx={}
}={}){
  const outcome={disadvantage:alreadyDisadvantage,subtract:0};
  if(!active(a)||!isWarlord(a)||!targetIsOther)return outcome;
  const firstTag=ctx.encounterId??'field';
  if(firstHostileFirstAttack&&distance<=30&&feature(a,'Unapproachable')&&a.special.ktFieldOpening!==firstTag){
    a.special.ktFieldOpening=firstTag;outcome.disadvantage=true;
  }
  if(distractActive&&enemyCanAttackDancer&&feature(a,'Bewildering Steps')&&roll)outcome.subtract=roll.die(pool(a).faces);
  return outcome;
}
// ID10: a purely physical grant only adds actual traversable distance to actual
// recipients. It cannot cross a gate, supply a swim/fly speed or bring luggage
// beyond capacity. Lost reactions and the giver's foregone main action are explicit.
export function fieldTravel(a,travellers,{ctx={},d,kind='urgent',routeAllowsWalking=false,mainAvailable=false,
   bonusAvailable=true,maxReach,mustKeepGiverAction=false}={}){
  if(!active(a)||!isWarlord(a)||!routeAllowsWalking)return [];
  const c=mark(a,ctx),legal=travellers.filter(t=>t&&t.willing!==false&&!t.incapacitated&&!t.dead&&t.seesOrHears);
  if(kind==='shift'){
    if(!mainAvailable||mustKeepGiverAction||!feature(a,'Shift the Field')||!legal.length||!spendLeadership(a,1,c))return [];
    return legal.slice(0,5).map(t=>({target:t,feet:Math.floor(t.speed/2),reaction:false,mainUsed:true,bonusUsed:false}));
  }
  if(!feature(a,'Leadership Dice')||!bonusAvailable||!a.bonus)return [];
  const reach=maxReach??(feature(a,'Booming Shout')?120:60);
  const inRange=legal.filter(t=>t.distance<=reach&&t.reaction);
  const free=feature(a,'Tireless Leader'),limit=free?pool(a).limit:available(a,c);
  const initial=feature(a,'Press the Attack')?Math.min(inRange.length,limit):Math.min(inRange.length,1,limit);
  if(!initial||!spendLeadership(a,initial,c,{free}))return [];
  a.bonus=false;
  return inRange.slice(0,initial).map(t=>{
    const rolled=d?d.die(free?4:pool(a).faces):0;
    t.reaction=false;if(rolled)t.temp=Math.max(t.temp??0,rolled+(feature(a,'Charismatic Leadership')?a.p.stat[5]:0));
    return {target:t,feet:Math.min(30,t.speed),reaction:true,mainUsed:false,bonusUsed:true};
  });
}
export function fieldRedirectToBody(a,distance,{willing=false,singleTarget=false,area=false,beforeRoll=false}={}){
  if(!active(a)||!feature(a,'Elegant Exchange')||!willing||!singleTarget||area||!beforeRoll||!a.react||distance>15)return false;
  a.react=false;return true;
}
export function fieldSkill(a,skill,actualModifier,{prepMinutes=0,ally=false,allyOrdinal=1,trained=false}={}){
  const out={modifier:actualModifier,floor:1};
  if(!active(a)||!isWarlord(a)||prepMinutes<1)return out;
  if(feature(a,'Concealed Approach')&&skill==='Stealth'&&(!ally||allyOrdinal<=5))out.modifier+=a.p.stat[4];
  if(!ally&&trained&&feature(a,"Tactician's Cunning"))out.floor=5;
  return out;
}


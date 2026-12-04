/* Fixed-seed dice evaluation. Exact integration for isolated save/automatic
   effects; common random numbers for the remaining comparable attack plans. */
import { readFileSync } from "node:fs";
import { createInterface } from "node:readline";
import {saveProbability, chanceRoll, extraAttackDie, prepareRiders, attackRiders} from "./subclasses/martial_events.mjs";
import {castOrb} from "./subclasses/orb.mjs";
import {dunamancy} from "./subclasses/dunamancy_events.mjs";
let input,trials;
let seed;
function random() {
  seed ^= seed << 13; seed ^= seed >>> 17; seed ^= seed << 5;
  return (seed >>> 0) / 4294967296;
}
const d20 = () => 1 + Math.floor(random()*20);
const pools = new Map();
function distribution(dice, multiplier=1) {
  const id = JSON.stringify([dice,multiplier]);
  if (pools.has(id)) return pools.get(id);
  let pmf = [1];
  for (const [count, sides, minimum=1] of dice || []) {
    for(let n=0; n<count*multiplier; n++) {
      const next = new Float64Array(pmf.length+sides);
      for(let j=1; j<=sides; j++) for(let k=0;k<pmf.length;k++)
        next[k+Math.max(j,minimum)] += pmf[k]/sides;
      pmf=next;
    }
  }
  // Walker's alias table samples a whole dice pool with one random draw.
  const len=pmf.length, threshold=new Float64Array(len), alias=new Int32Array(len);
  const small=[],big=[];
  for(let i=0;i<len;i++){threshold[i]=pmf[i]*len;(threshold[i]<1?small:big).push(i);}
  while(small.length && big.length){
    const a=small.pop(), b=big.pop(); alias[a]=b;
    threshold[b]+=threshold[a]-1; (threshold[b]<1?small:big).push(b);
  }
  for(const i of [...small,...big]) threshold[i]=1;
  const roll=len===1?()=>0:()=>{const u=random()*len,i=Math.floor(u);return u-i<threshold[i]?i:alias[i];};
  const out={pmf,roll};pools.set(id,out);return out;
}
// Record the source of actual HP removal in action order. The benchmark
// reserves any excluded weapon damage ("prior") before allocating the HP cap.
function isDeployed(e) {
  return Boolean(!e.selfForm && !e.ownerForm && (e.deployedActor || e.simulacrumActor || e.pet || e.classCompanion));
}
class DamageShares {
  constructor(count) {
    this.count=count;
    this.last=[0,0,0];
    this.segments=Array.from({length:count},()=>[]);
    this.unit=false;
  }
  flush(dmg) {
    for(let i=0;i<this.count;i++){
      const amount=dmg[i]-this.last[i];
      if(amount)this.segments[i].push([this.unit,amount]);
      this.last[i]=dmg[i];
    }
  }
  actor(unit,dmg) {
    if(unit!==this.unit){this.flush(dmg);this.unit=unit;}
  }
  finish(dmg,prior,hp) {
    this.flush(dmg);
    let raw=0,effective=0;
    for(let i=0;i<this.count;i++){
      let remaining=Math.max(0,hp-prior[i]);
      for(const [unit,amount] of this.segments[i]){
        const used=Math.min(remaining,amount);
        if(unit){raw+=amount;effective+=used;}
        remaining-=used;
      }
    }
    return [raw,effective];
  }
}
function prepare(e) {
  if(e.furyClean){
    const clean=p=>(p||[]).map(([n,s,m=1])=>[n,s,Math.max(2,m)]);
    e={...e,dice:clean(e.dice),first:e.first?clean(e.first):e.first,
       oneRollRider:e.oneRollRider?clean(e.oneRollRider):e.oneRollRider};
  }
  const ev={...e, normal:distribution(e.dice), critical:distribution(e.dice,2),
    hew:e.hewDice?distribution(e.hewDice):null, chew:e.hewDice?distribution(e.hewDice,2):null,
    burnDice:e.burn?distribution([[e.burn,6]]):null, burnCrit:e.burn?distribution([[e.burn*2,6]]):null,
    rider:distribution(e.first), crider:distribution(e.first,2)};
  if(e.link)ev.link=prepare(e.link);
  if(e.shiningDice){ev.shiningHit=distribution(e.shiningDice);ev.shiningCrit=distribution(e.shiningDice,2);}
  if(e.failExtra)ev.failRider=distribution(e.failExtra);
  if(e.firstFailExtra)ev.firstFailRider=distribution([...(e.failExtra||[]),...e.firstFailExtra]);
  if(e.insightDice){ev.insightPool=distribution(e.insightDice);ev.insightCrit=distribution(e.insightDice,2);}
  if(e.onceBonus){ev.bonuses=prepareRiders(e,distribution);ev.hasAfterAttack=ev.bonuses.some(r=>r.afterAttack);}
  if(e.oneRollRider){ev.spellRider=distribution(e.oneRollRider);ev.spellCrit=distribution(e.oneRollRider,e.oneRollRiderCrit===false?1:2);}
  return ev;
}
function failProb(dc, bonus) {
  return Math.min(1,Math.max(0,(dc-bonus-1)/20));
}
function exact(job,e,rounds){
  const {hp,count,saves}=job.target;
  const chance=e.triggerChance??1;
  const probs=Array.from({length:count},(_,t)=>e.kind==="auto"?1:saveProbability(e,saves[e.stat],t));
  const dice=e.oneRollRider?distribution([...(e.dice||[]),...e.oneRollRider]):e.normal;
  const start=e.target||0,covered=Math.max(0,Math.min(count-start,e.targets||1));
  let raw=0,cap=0,kill=0;
  for(let val=0;val<dice.pmf.length;val++){
    const multiplier=e.damageMultiplier||1;
    const prob=dice.pmf[val]*chance, rolled=val+(e.flat||0), full=rolled*multiplier;
    const part=e.half?Math.floor(rolled/2)*multiplier:0;
    let failRaw=full,failCap=Math.min(full,hp),failKill=Number(full>=hp);
    const extraExpectation=(pool)=>{
      let rr=0,cc=0,kk=0;
      for(let j=0;j<pool.pmf.length;j++){
        const pr=pool.pmf[j];rr+=pr*(full+j*multiplier);cc+=pr*Math.min(hp,full+j*multiplier);kk+=pr*Number(full+j*multiplier>=hp);
      }
      return [rr,cc,kk];
    };
    const firstExtra=e.firstFailRider?extraExpectation(e.firstFailRider):null;
    if(e.failRider){
      failRaw=0;failCap=0;failKill=0;
      for(let j=0;j<e.failRider.pmf.length;j++){
        const pr=e.failRider.pmf[j];failRaw+=pr*(full+j*multiplier);failCap+=pr*Math.min(hp,full+j*multiplier);failKill+=pr*Number(full+j*multiplier>=hp);
      }
    }
    let clear=1;
    for(let t=start;t<start+covered;t++){
      const p=probs[t];
      const rr=t===0 && firstExtra?firstExtra[0]:failRaw;
      const cc=t===0 && firstExtra?firstExtra[1]:failCap;
      const kk=t===0 && firstExtra?firstExtra[2]:failKill;
      raw+=prob*(p*rr+(1-p)*part);
      cap+=prob*(p*cc+(1-p)*Math.min(part,hp));
      clear*=p*kk+(1-p)*(part>=hp);
    }
    if(covered===count)kill+=prob*clear;
  }
  return [raw/rounds,cap/rounds,kill,0,...(job.actorReport?[isDeployed(e)?raw/rounds:0,isDeployed(e)?cap/rounds:0]:[])];
}
function sim(job) {
  const planned=job.turns.map(turn=>turn.map(prepare));
  let turns=planned;
  const {hp,ac,saves,count}=job.target;
  if(turns.length===1 && turns[0].length===1){
    const e=turns[0][0];
    if((e.kind==="save" || e.kind==="auto") && !e.dunamancy && !e.ifHit && !e.ifSneak && !e.ifBloodied && !e.ifWounded && !e.ifAnyHit && !e.ifRolled && !e.ifChanceFlag && !e.ifShining && !e.ifNotShining && !e.tableFace && !e.choiceFace && !e.npcCold)return exact(job,e,1);
  }
  const plan=turns.flat();
  if(!plan.length)return job.actorReport?[0,0,0,0,0,0]:[0,0,0,0];
  const npc=plan.find(e=>e.npcInitiative!==undefined);
  const identity=e=>e.npcId??("initiative"+e.npcInitiative);
  const independent=new Map();
  for(const e of plan)if(e.npcInitiative!==undefined)independent.set(identity(e),e);
  const schedules=new Map();
  const npcFirst=npc?planned.map(t=>[...t.filter(e=>e.npcInitiative!==undefined),...t.filter(e=>e.npcInitiative===undefined)]):null;
  const npcLast=npc?planned.map(t=>[...t.filter(e=>e.npcInitiative===undefined),...t.filter(e=>e.npcInitiative!==undefined)]):null;
  seed=(input.seed ^ Math.imul(job.salt,2654435761))>>>0 || 17;
  let unitRaw=0,unitCap=0,rawSum=0,capSum=0,killSum=0,square=0;const byTurn=new Float64Array(turns.length),capByTurn=new Float64Array(turns.length),killByTurn=new Float64Array(turns.length);
  for(let s=0;s<trials;s++){
    const dmg=[0,0,0], prior=[0,0,0],marked=[false,false,false];let token=false,tokenTarget=0,charges=10,luck=job.luck?1:0,burning=null;
    let lr=job.lr||0;
    const shares=job.actorReport?new DamageShares(count):null;
    let fightResources, fightFlags, shiningTarget=-1, teamWindow, earlyNpc=false,earlyActors;
    if(npc){
      const active=[];
      for(const [id,entry] of independent){
        if(entry.tableFace){
          fightFlags??={};const key=entry.tableKey||"randomTable";
          if(fightFlags[key]===undefined)fightFlags[key]=1+Math.floor(random()*(entry.tableSides||25));
          if(fightFlags[key]!==entry.tableFace)continue;
        }
        active.push([id,entry]);
      }
      if(active.length<=1){
        const e=active[0]?.[1]||npc;
        const lead=d20()+e.npcInitiative-d20()-(e.ownerInitiative||0);
        earlyNpc=lead>0 || (lead===0&&random()<.5);
        turns=earlyNpc?npcFirst:npcLast;
      }else{
        const scores=active.map(([id,e])=>[id,d20()+e.npcInitiative,random()]);
        scores.push(["$owner",d20()+(npc.ownerInitiative||0),random()]);
        scores.sort((a,b)=>b[1]-a[1]||b[2]-a[2]);
        const ids=scores.map(v=>v[0]),idx=ids.indexOf("$owner"),key=JSON.stringify(ids);
        earlyActors=new Set(ids.slice(0,idx));
        if(!schedules.has(key))schedules.set(key,planned.map(t=>ids.flatMap(id=>
            t.filter(e=>id==="$owner"?e.npcInitiative===undefined:e.npcInitiative!==undefined&&identity(e)===id))));
        turns=schedules.get(key);
      }
    }
    let turnIndex=0,previousTotal=0,clockRound=-1,warpExpiry;
    for(const turn of turns){
      clockRound++;
      let boon=job.boon,first=true,stunUsed=false,stunned=false,onceAdv=false;
      let linked=false,turnCrit=false, lastCrit=false, breathed=false;
      let used, peakRoll=0, anyHit=false, lastHit=false, anySneak=false, spellRiderUsed=false;
      let prone=false, triggered={},meleeHits,markedTurn,blindedVictim=-1,cleaveActors;
      for(const e of turn){
        if(e.npcCold && (earlyActors?earlyActors.has(identity(e)):earlyNpc) && turn===turns[0])continue;
        if(shares)shares.actor(isDeployed(e),dmg);
        if(e.swarmGrowthRound){
          // The ranger's own terrain persists across turns. A creature which left
          // the patch does not take another push through where the patch used to be.
          const info=e.swarmGrowthRound;
          const inventory=(fightResources??={});
          const field=(inventory.swarmField??={inside:true,endpoint:0});
          if(info.elapsed && field.inside && info.retreat){
            // Only an expressly walking enemy pays its actual hazardous distance.
            // A target capable of flying away or teleporting takes no exit damage.
            if(info.walkCells) dmg[e.target||0]+=distribution([[2*info.walkCells,4,1]]).roll();
            field.inside=false;
          }
          continue;
        }
        if(e.swarmGrowth){
          if(triggered.swarmMeleeLost) continue;
        }
        if(e.newOwnerTurn){first=true;used=undefined;boon=job.boon;turnCrit=false;spellRiderUsed=false;anySneak=false;peakRoll=0;meleeHits=undefined;}
        if(e.newOwnerTurn && cleaveActors)cleaveActors.delete(e.cleaveActor??(e.simulacrumActor?"copy":e.npcId??(isDeployed(e)?"unit":"self")));
        if(e.ifHit && !lastHit || e.ifMiss && lastHit || e.ifAnyHit && !anyHit || e.ifRolled && peakRoll<e.ifRolled || e.ifSneak && !anySneak)continue;
        const checkTarget=e.shiningCheckTarget??e.target??0;
        if(e.ifShining && shiningTarget!==checkTarget || e.ifNotShining && shiningTarget===checkTarget)continue;
        const cur=dmg[e.target||0]+prior[e.target||0];
        if(e.ifWounded && cur<=0 || e.ifBloodied && (cur<hp/2 || cur>=hp))continue;
        if(e.spiritGate){
          const eligible=e.spiritGate==="main"?triggered.spiritMain18:(triggered.spiritOff18&&!triggered.spiritMain18);
          if(!eligible||triggered.spiritExtraUsed)continue;
          triggered.spiritExtraUsed=true;
        }
        if(e.ifChanceFlag && !triggered[e.ifChanceFlag])continue;
        if(e.onAttempt)triggered[e.onAttempt]=true;
        if(e.triggerChance!==undefined){
          const ok=chanceRoll(e.triggerChance,random);
          if(e.chanceFlag)triggered[e.chanceFlag]=ok;
          if(!ok)continue;
        }
        if(e.whenCrit&&!turnCrit)continue;
        if(e.recharge){breathed=random()<1/3;if(!breathed)continue;}
        if(e.whenNoBreath&&breathed)continue;
        if(e.tableFace){
          fightFlags??={};const key=e.tableKey||"randomTable";
          if(fightFlags[key]===undefined){
            const sides=e.tableSides||25;
            const one=1+Math.floor(random()*sides);
            let chosen=one;
            if(e.tableOrder?.length){
              const two=1+Math.floor(random()*sides);
              chosen=e.tableOrder.find(n=>n===one||n===two)??one;
            }
            fightFlags[key]=chosen;
          }
          if(fightFlags[key]!==e.tableFace)continue;
        }
        if(e.choiceFace){
          if(!fightFlags)fightFlags={};
          if(!fightFlags.surge){
            const one=1+Math.floor(random()*8);
            let chosen=one;
            if(e.choiceOrder?.length){
              const two=1+Math.floor(random()*8);
              chosen=one===two?e.choiceOrder[0]:(e.choiceOrder.find(n=>n===one||n===two)??one);
            }
            fightFlags.surge=chosen;
          }
          if(fightFlags.surge!==e.choiceFace)continue;
        }
        if(e.pactWarpStart){
          warpExpiry??={};
          for(let t=0;t<Math.min(count,e.targets||1);t++){
            if(random()<saveProbability(e,saves.wis,t))warpExpiry[t]=clockRound+1;
          }
          continue;
        }
        if(e.dunamancy){
          const state=fightFlags??={};
          dunamancy(e,state,{random,pool:distribution,saveProbability,saves,hp,count,dmg,marked,markedTurn});
          continue;
        }
        if(e.orbDice && count>1){
          if(e.teamNextAdvMask)teamWindow??={};
          boon=castOrb(e,{ac,count,boon,random,dmg,shiningTarget,teamWindow});continue;
        }
        if(e.kind==="attack"){
          let cleave;
          if(e.cleaveOpening||e.cleaveSecond){
            if(count<2||dmg[1]+prior[1]>=hp||e.cleaveOpening&&dmg[0]+prior[0]>=hp)continue;
            const who=e.cleaveActor??(e.simulacrumActor?"copy":e.npcId??(isDeployed(e)?"unit":"self"));
            cleaveActors??=new Map();
            if(!cleaveActors.has(who))cleaveActors.set(who,{landed:false,spent:false});
            cleave=cleaveActors.get(who);
            if(e.cleaveOpening&&cleave.landed)continue;
            if(e.cleaveSecond){
              if(!cleave.landed||cleave.spent)continue;
              cleave.spent=true;
            }
          }
          const beforeDarts=e.jimDarts?dmg.slice():null;
          let misfired=false;
          for(let j=0;j<(e.count||1);j++){
            let granted=false;
            if(e.conditionalEdge!==undefined){
              fightFlags??={};const key=e.edgeKey||"conditionalEdge";
              if(fightFlags[key]===undefined)fightFlags[key]=chanceRoll(e.conditionalEdge,random);
              granted=fightFlags[key];
            }
            const victim=e.target||0;
            const flash=Boolean((e.teamNextAdvMask & (1<<victim)) && !teamWindow?.guidingSpent);
            if(flash){(teamWindow??={}).guidingSpent=true;}
            const supplied=!e.noAdv && Boolean(flash || e.teamAttackAdvantage || (e.teamAttackAdvMask & (1<<victim)) || shiningTarget===victim);
            // For the conditional supported route, any number of advantage
            // sources cancel one disadvantage. Baseline jobs use their old path.
            const intrinsic=!e.noAdv && Boolean(job.paralyzed||e.edge||granted||(!e.pet&&token&&tokenTarget===victim)||stunned||onceAdv||(prone&&e.proneAdv)||blindedVictim===victim);
            const hasAdvantage=supplied||intrinsic;
            const farProne=Boolean(e.teamProneDisadvMask & (1<<victim));
            const newDisadv=e.longThrowDisadv||farProne;
            const edge=newDisadv?1:e.noAdv?1:supplied?(e.disadv?1:(e.elf?3:2)):intrinsic?(e.elf?3:2):1;
            const rollWithDisadv=newDisadv?!hasAdvantage:e.disadv && edge===1 && !supplied;
            let roll=d20();
            for(let k=1;k<edge;k++)roll=Math.max(roll,d20());
            if(rollWithDisadv)roll=Math.min(roll,d20());
            if(e.jimDarts && roll===1)misfired=true;
            // Fractional synthetic AC is a 50:50 mix of its bounding integers.
            const armor=(Number.isInteger(ac)?ac:Math.floor(ac)+(random()<ac%1?1:0))-
              (warpExpiry?.[victim]>=clockRound?2:0);
            if(e.rollFloor)roll=Math.max(e.rollFloor,roll);
            let addRoll=extraAttackDie(e.attackRollDie,random);
            let crit=roll>=(e.crit||20),hit=crit||(roll!==1&&roll+e.bonus+addRoll>=armor);
            if(!hit && e.rerollFirstMiss && !used?.has("reroll")){
              (used??=new Set()).add("reroll");
              roll=d20();
              if(!e.rerollOne)for(let k=1;k<edge;k++)roll=Math.max(roll,d20());
              if(rollWithDisadv)roll=Math.min(roll,d20());
              if(e.rollFloor)roll=Math.max(e.rollFloor,roll);
              crit=roll>=(e.crit||20);hit=crit||(roll!==1&&roll+e.bonus+addRoll>=armor);
            }
            if(!hit && roll!==1 && e.boostMissDie && (fightResources?.accuracy||0)<(e.boostMissUses??Infinity) && chanceRoll(e.boostMissChance,random)){
              hit=roll+e.bonus+addRoll+extraAttackDie(e.boostMissDie,random)>=armor;
              if(hit||e.boostMissPayOnMiss){fightResources??={};fightResources.accuracy=(fightResources.accuracy||0)+1;}
            }
            if(e.spiritTrack){
              if(roll>=18)triggered[e.spiritTrack==="main"?"spiritMain18":"spiritOff18"]=true;
            }
            if(!hit && luck && !e.pet){luck=0;hit=true;crit=true;roll=20;}
            if(!hit&&boon&&!e.pet){hit=true;boon=false;}
            if(hit && job.paralyzed && (e.withinFive!==false) && !e.pet)crit=true;
            if(hit && (e.teamAutoCritMask & (1<<victim)))crit=true;
            if(!e.pet){token=(e.mastery==="vex"&&hit)||(e.studied&&!hit);tokenTarget=e.target||0;}
            onceAdv=false;
            lastHit=hit;anyHit ||= hit;peakRoll=Math.max(peakRoll,roll);
            if(hit){
              const target=e.target||0;
              let dealtSneak=false;
              let amount=(lastCrit&&e.hew ? (crit?e.chew:e.hew) : (crit?e.critical:e.normal)).roll()+(e.flat||0);
              if(e.jimDarts && crit)amount+=distribution([[1,4,1]]).roll();
              if(e.swarmGrowth){
                const g=e.swarmGrowth,field=fightResources?.swarmField;
                // Cold preparation and source ownership are checked in Python.
                // Separate damage from the ground, not an extra weapon damage die.
                if(field && !triggered.swarmUsed && (!field.inside || g.eligible)){
                  triggered.swarmUsed=true;
                  if(!field.inside){
                    dmg[target]+=distribution([[1,g.face,1]]).roll();
                  }else{
                    const rule={dc:g.dc,stat:"str",teamAutoFailMask:e.teamAutoFailMask||0,
                                teamSaveDisadvMask:e.teamSaveDisadvMask||0,saveDisadv:Boolean(e.teamRiderSaveDisadv)};
                    let failed=Boolean(rule.teamAutoFailMask & (1<<target)) || random()<saveProbability(rule,saves.str,target);
                    if(failed && lr>0){lr--;failed=false;}
                    if(failed){
                      dmg[target]+=distribution([[2*g.cells,4,1]]).roll();
                      field.endpoint=1-field.endpoint;
                      if(g.outAfterPush)field.inside=false;
                      if(g.losesMelee)triggered.swarmMeleeLost=true;
                      if(g.knockProne)prone=true;
                    }
                  }
                }
              }
              if(e.shiningHit && !e.pet && shiningTarget===-1){
                amount+=(crit?e.shiningCrit:e.shiningHit).roll();
                shiningTarget=target;
              }
              if(e.burn&&!burning&&!linked){burning=e;linked=true;amount+=(crit?e.burnCrit:e.burnDice).roll();}
              if(e.insightChance!==undefined){
                fightFlags??={};
                if(fightFlags.insight===undefined)fightFlags.insight=chanceRoll(e.insightChance,random);
              }
              if((first||e.independentFirst) && e.first && (!e.sneakAdv || edge>1 || e.insightChance!==undefined&&fightFlags.insight)){
                amount+=(crit?e.crider:e.rider).roll();
                if(e.insightPool&&fightFlags.insight)amount+=(crit?e.insightCrit:e.insightPool).roll();
                first=false;dealtSneak=true;anySneak=true;
              }
              if(e.frightenedDamage){
                if(triggered.fear===undefined)triggered.fear=chanceRoll(e.frightenedChance,random);
                if(triggered.fear)amount+=e.frightenedDamage;
              }
              let riderContext;
              if(e.bonuses){
                riderContext={used:used??=new Set(),charges:fightResources??={},crit,advantage:edge>1,sneak:dealtSneak,wounded:dmg[target]>0,saves,random,target};
                if(e.sorrowSight!==undefined){
                  fightFlags??={};
                  fightFlags.sorrowSight??=chanceRoll(e.sorrowSight,random);
                  riderContext.sight=fightFlags.sorrowSight;
                  riderContext.blinded=blindedVictim===target;
                }
                amount+=attackRiders(e,riderContext);
                if(riderContext.blinded)blindedVictim=target;
              }
              if(e.spellRider && !spellRiderUsed){amount+=(crit?e.spellCrit:e.spellRider).roll();spellRiderUsed=true;}
              if(dealtSneak && e.deathStrike){
                const p=failProb(e.deathStrike,saves.con);
                if(random()<(e.teamRiderSaveDisadv?1-(1-p)**2:p))amount*=2;
              }
              if(e.hasAfterAttack){
                riderContext.afterAttack=true;amount+=attackRiders(e,riderContext);
              }
              if(e.topple && !prone){
                const chance=failProb(e.topple,saves[e.toppleStat||"con"]);
                prone=e.teamToppleAutoFail || e.topple===true || random()<(e.teamToppleDisadv?1-(1-chance)**2:chance);
              }
              if(e.furyCombo)amount+=meleeHits?.[target]||0;
              if(e.furyMelee){meleeHits??=[0,0,0];meleeHits[target]++;}
              if(e.tattoo&&charges>0){amount+=(crit?e.tattooCrit:e.tattoo).roll();charges--;}
              if(roll===20){
                if(e.vorpal && job.head && lr===0)amount=Math.max(amount,hp-dmg[0]);
                else {amount+=e.nat||0;if(e.vorpal && lr>0)lr--;}
              }
              if(e.mark)marked[target]=true;
              if(e.markSpellTurn){markedTurn??=[false,false,false];markedTurn[target]=true;}
              amount*=e.damageMultiplier||1;
              if(e.markOnly&&!job.countWeapons)prior[target]+=amount;
              else if(shares && !isDeployed(e) && riderContext?.unitRider){
                const rider=riderContext.unitRider*(e.damageMultiplier||1);
                dmg[target]+=amount-rider;shares.actor(true,dmg);dmg[target]+=rider;shares.actor(false,dmg);
              }else dmg[target]+=amount;
              if(e.link&&!linked&&(!e.link.requiresSneak||dealtSneak)){
                linked=true; const l=e.link,v=l.normal.roll()+(l.flat||0);
                if(l.kind==="splash")dmg[1]+=v;
                else for(let t=0;t<Math.min(count,l.targets||1);t++)
                  dmg[t]+=l.kind==="auto" || (l.teamAutoFailMask & (1<<t)) || random()<saveProbability(l,saves[l.stat],t)?v:(l.half?Math.floor(v/2):0);
              }
              if(e.cleaveOpening){cleave.landed=true;lastCrit=crit;turnCrit ||= crit;break;}
              if(e.triggerOnly && linked)break;
              if(e.stun&&!stunUsed){
                stunUsed=true;const p=failProb(e.stun,saves.con);
                stunned=random()<(e.teamRiderSaveDisadv?1-(1-p)**2:p);onceAdv=!stunned;
              }
            } else if(e.halfOnMiss){
              let full=e.normal.roll()+(e.flat||0);
              if(e.spellRider&&!spellRiderUsed){full+=e.spellRider.roll();spellRiderUsed=true;}
              dmg[e.target||0]+=Math.floor(full/2)*(e.damageMultiplier||1);
            } else if(e.markOnly&&!job.countWeapons)prior[e.target||0]+=(e.graze||0)*(e.damageMultiplier||1);else dmg[e.target||0]+=(e.graze||0)*(e.damageMultiplier||1);
            lastCrit=crit; turnCrit ||= crit;
          }
          if(misfired)for(let i=0;i<count;i++)dmg[i]=beforeDarts[i];
        }else{
          let v=(e.followHitCrit&&lastCrit?e.critical:e.normal).roll()+(e.flat||0);
          if(e.spellRider && !spellRiderUsed){v+=e.spellRider.roll();spellRiderUsed=true;}
          const start=e.target||0;
          for(let t=start;t<Math.min(count,start+(e.targets||1));t++){
            const adv=Boolean(e.spell&&(marked[t]||markedTurn?.[t]));
            let chance=e.kind==="auto"?1:(adv||e.saveDisadv||e.teamDexDisadvMask||e.teamSaveDisadvMask||e.teamAutoFailMask||e.savePenaltyDie||e.saveReroll||e.firstSaveFailProbability!==undefined)?saveProbability(e,saves[e.stat],t,adv):failProb(e.dc,saves[e.stat]);
            if(adv)marked[t]=false;
            const fail=e.kind==="auto"||Boolean(e.teamAutoFailMask & (1<<t))||random()<chance;
            const extra=t===0 && e.firstFailRider?e.firstFailRider:e.failRider;
            dmg[t]+=(fail?v+(extra?extra.roll():0):(e.half?Math.floor(v/2):0))*(e.damageMultiplier||1);
          }
        }
      }
      if(burning){
        if(shares)shares.actor(isDeployed(burning),dmg);
        dmg[0]+=burning.burnDice.roll();const p=failProb(burning.burnDC,saves.con);
        const covered=turn.some(e=>e.teamBurnSaveDisadvMask&1);
        if(random()>=(covered?1-(1-p)**2:p))burning=null;
      }
      if(job.report){const total=dmg[0]+dmg[1]+dmg[2];byTurn[turnIndex]+=total-previousTotal;previousTotal=total;
        if(job.trajectory){let capped=0, dead=0;for(let j=0;j<count;j++){capped+=Math.min(hp,dmg[j]);dead+=dmg[j]>=hp;}
          capByTurn[turnIndex]+=capped;killByTurn[turnIndex]+=dead===count;}
        turnIndex++;}
    }
    let raw=0,cap=0,killed=0;
    for(let t=0;t<count;t++){raw+=dmg[t];cap+=Math.min(Math.max(0,hp-prior[t]),dmg[t]);killed+=dmg[t]+prior[t]>=hp;}
    if(shares){const [rr,cc]=shares.finish(dmg,prior,hp);unitRaw+=rr;unitCap+=cc;}
    rawSum+=raw;capSum+=cap;square+=cap*cap;killSum+=killed===count;
  }
  const rounds=turns.length,mean=capSum/trials;
  return [rawSum/trials/rounds,mean/rounds,killSum/trials,
    Math.sqrt(Math.max(0,square/trials-mean*mean)/trials)/rounds,...(job.report?Array.from(byTurn,v=>v/trials):[]),
    ...(job.trajectory?Array.from(capByTurn,v=>v/trials):[]),...(job.trajectory?Array.from(killByTurn,v=>v/trials):[]),
    ...(job.actorReport?[unitRaw/trials/rounds,unitCap/trials/rounds]:[])];
}
function evaluate(payload){
  input=payload;
  trials=input.trials;
  const output=[];
  for(const j of input.jobs){
  // Prepare only once per attack shape. The tattoo is an on-hit weapon rider.
  for(const turn of j.turns)for(const e of turn)if(e.tattoo){
    e.tattoo=distribution([[4,6,e.furyClean?2:1]]); e.tattooCrit=distribution([[8,6,e.furyClean?2:1]]);
  }
    output.push(sim(j));
  }
  return output;
}
if(process.argv.includes("--stream")){
  const lines=createInterface({input:process.stdin,crlfDelay:Infinity});
  for await (const line of lines){
    try{process.stdout.write(JSON.stringify({values:evaluate(JSON.parse(line))})+"\n");}
    catch(error){process.stdout.write(JSON.stringify({error:String(error.stack||error)})+"\n");}
  }
}else{
  process.stdout.write(JSON.stringify(evaluate(JSON.parse(readFileSync(0,"utf8")))));
}

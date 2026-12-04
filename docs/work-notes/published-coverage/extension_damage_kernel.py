"""The official numeric engine, with small, named state machines for printed extension features."""
import atexit
import hashlib
import json
import re
import sqlite3
import subprocess
from pathlib import Path
from tempfile import NamedTemporaryFile
from extension_damage_sources import ROOT,HERE
from official_damage_atomic import replace
from dpr.resource_matrix.subclasses import measure

WORK=ROOT/"tmp/extension-damage"
MATRIX=ROOT/"dpr/resource_matrix"
NUMERIC_VERSION="0cd4cb57a7bde991"


def program():
    from dpr.resource_matrix.subclasses.__main__ import fingerprint
    if fingerprint(MATRIX.rglob("*.mjs"))!=NUMERIC_VERSION:raise ValueError("官方物理规则已更新，请重做成对验收")
    source=(MATRIX/"simulate.mjs").read_text("utf8")
    source=re.sub(r'from "(\./[^"]+)"',lambda m:'from "'+(MATRIX/m[1]).resolve().as_uri()+'"',source)
    def at(needle,after):
        nonlocal source
        if source.count(needle)!=1:raise ValueError(needle)
        source=source.replace(needle,after)
    at("let seed;","let seed; let extensionMaximum=false,extensionTriple=false,extensionDouble=false,extensionAlternate=0;")
    at("import {saveProbability, chanceRoll","import {saveProbability as officialSaveProbability, chanceRoll")
    at("function prepare(e) {","""function saveProbability(e,bonus,target,marked=false){
  if(e.extHalfPenaltyDie && target===0){let sum=0;for(let i=1;i<=e.extHalfPenaltyDie;i++)sum+=officialSaveProbability(e,bonus-Math.ceil(i/2),target,marked);return sum/e.extHalfPenaltyDie;}
  return officialSaveProbability(e,bonus,target,marked);
}
function prepare(e) {
  if(e.extFirstDisadv)e={...e,teamSaveDisadvMask:(e.teamSaveDisadvMask||0)|1};""")
    at("if(e.link)ev.link=prepare(e.link);","""if(e.extRerollLow){
      const pool=(mult)=>({roll:()=>{let val=0;for(const [n,face,floor=1] of e.dice||[])for(let i=0;i<n*mult;i++){
        let f=Math.max(floor,1+Math.floor(random()*face));if(f<(face+1)/2)f=Math.max(floor,1+Math.floor(random()*face));val+=f;}return val;}});
      ev.normal=pool(1);ev.critical=pool(2);
    }
    if(e.link)ev.link=prepare(e.link);""")
    at("const roll=len===1?()=>0:()=>{const u=random()*len,i=Math.floor(u);return u-i<threshold[i]?i:alias[i];};",
       """const natural=len===1?()=>0:()=>{const u=random()*len,i=Math.floor(u);return u-i<threshold[i]?i:alias[i];};
  const roll=()=>{const a=extensionMaximum?len-1:natural();if(extensionDouble&&!extensionMaximum)extensionAlternate+=natural()-a;
    return a+(extensionTriple&&multiplier===2?distribution(dice,1).roll():0);};""")
    at("let lr=job.lr||0;","""let lr=job.lr||0;
    let extensionMoxie=-1,extensionFlurry=false,extensionFavored,extensionGrave=-1,extensionHead=-1;
    let extensionHemoTurn=-1,extensionMoxieRefill=false,extensionCreature,extensionCritUsed=0,extensionLanded=-1,extensionAttacked=-1,extensionBranded=false;
    let extensionGrappled=false,extensionDown=false,extensionGrappleEligible,extensionPreviousIncap=false;
    const extensionMaxLoss=[0,0,0];
    const extensionFire=[false,false,false],extensionTypes=[undefined,undefined,undefined];""")
    at("if(e.dunamancy){","""if(e.extGrappleStart||e.extGrappleTest){
          if(extensionGrappleEligible===undefined)extensionGrappleEligible=random()<(e.extEligible??1);
          if(extensionGrappleEligible && random()<saveProbability(e,saves[e.stat],0))extensionGrappled=true;
          continue;
        }
        if(e.extEscape && extensionGrappled){
          if(random()<e.extEscape && random()>=saveProbability(e,saves[e.stat],0)){extensionGrappled=false;extensionPreviousIncap=false;}
          continue;
        }
        if(e.extRequireGrapple && !extensionGrappled)continue;
        if(e.extChainTarget && triggered.extChainMiss)continue;
        if(e.extFeed){
          const amount=e.normal.roll()+(e.flat||0),t=e.target||0;
          extensionMaxLoss[t]+=amount;dmg[t]=Math.max(dmg[t],Math.min(hp,extensionMaxLoss[t]));continue;
        }
        if(e.extCleanFinish && extensionGrappled){
          if(extensionPreviousIncap && dmg[0]>=hp/2){dmg[0]=Math.max(hp,dmg[0]);continue;}
          extensionPreviousIncap=random()<saveProbability(e,saves.con,0);continue;
        }
        if(e.extHellTick){
          for(let t=0;t<Math.min(count,e.targets||1);t++)if(extensionFire[t]){
            if(random()<saveProbability(e,saves.dex,t))dmg[t]+=e.normal.roll();
            else extensionFire[t]=false;
          }
          continue;
        }
        if(e.extRefill && !extensionMoxieRefill){
          extensionMoxie=e.extRefill;extensionMoxieRefill=true;continue;
        }
        if(e.dunamancy){""")
    at("const beforeDarts=e.jimDarts?dmg.slice():null;","""if(e.extMoxie!==undefined && extensionMoxie<0)extensionMoxie=e.extMoxie;
          if(e.extFlurryStart){extensionFlurry=extensionMoxie>0;if(extensionFlurry)extensionMoxie--;}
          if(e.extFlurrySecond && !extensionFlurry)continue;
          if(e.extFavored!==undefined && extensionFavored===undefined)extensionFavored=random()<e.extFavored;
          if(e.extCreatureChance!==undefined && extensionCreature===undefined)extensionCreature=random()<e.extCreatureChance;
          const beforeDarts=e.jimDarts?dmg.slice():null;""")
    at("let granted=false;","""const paidHay=Boolean(e.extHay && extensionMoxie>0);
            if(paidHay)extensionMoxie--;
            let granted=false;""")
    at("const hasAdvantage=supplied||intrinsic;","const hasAdvantage=supplied||intrinsic||Boolean(e.extCombo && extensionLanded===clockRound)||Boolean(e.extAdvFirst && extensionAttacked!==clockRound);if(e.extAdvFirst)extensionAttacked=clockRound;")
    at("supplied?(e.disadv?1:(e.elf?3:2)):intrinsic?", "supplied?(e.disadv?1:(e.elf?3:2)):hasAdvantage?")
    at('let crit=roll>=(e.crit||20),hit=crit||', 'const extCrit=(e.extFavored!==undefined && extensionFavored)?(e.extFavoredCrit||20):(e.crit||20);let crit=roll>=extCrit,hit=crit||')
    at('crit=roll>=(e.crit||20);hit=crit||','crit=roll>=extCrit;hit=crit||')
    at("lastHit=hit;anyHit ||= hit;","if(e.extChainTarget && !hit)triggered.extChainMiss=true;lastHit=hit;anyHit ||= hit;")
    at("const armor=(Number.isInteger(ac)?ac:Math.floor(ac)+(random()<ac%1?1:0))-",
       "const baseAC=e.extTargetAC??ac;const armor=(Number.isInteger(baseAC)?baseAC:Math.floor(baseAC)+(random()<baseAC%1?1:0))-")
    at("let dealtSneak=false;","""if(paidHay)extensionMoxie++;
              extensionMaximum=paidHay;
              if(e.extForceCrit && extensionCritUsed<e.extForceCrit && (!crit||e.extTripleCrit)){crit=true;extensionCritUsed++;extensionTriple=!!e.extTripleCrit;}
              extensionDouble=!!e.extRollDamageTwice;extensionAlternate=0;
              if(e.extCombo && !e.pet)extensionLanded=clockRound;
              if(e.extGrappleHit && !extensionGrappled){
                if(extensionGrappleEligible===undefined)extensionGrappleEligible=random()<(e.extEligible??1);
                if(extensionGrappleEligible && random()<failProb(e.extGrappleHit,Math.max(saves.str,saves.dex)))extensionGrappled=true;
              }
              let dealtSneak=false;""")
    at("if(e.jimDarts && crit)","""if(e.extHemo){
                const count=(crit?2:1)*((e.extDoubleHemo?2:1)+(e.extBrandRite?1:0));
                for(let n=0;n<count;n++){
                  let face=1+Math.floor(random()*e.extHemo);
                  if(e.extFiendRite && face<=2)face=Math.max(face,1+Math.floor(random()*e.extHemo));
                  if(e.extHemoMaster && extensionHemoTurn!==clockRound && face<(e.extHemo+1)/2){
                    extensionHemoTurn=clockRound;face=Math.max(face,1+Math.floor(random()*e.extHemo));
                  }
                  amount+=face;
                }
              }
              if(e.extBrandRite)extensionBranded=true;
              if(e.extCreatureChance!==undefined && extensionCreature){
                amount+=e.extCreatureFlat||0;
                if(e.extCreatureDice)amount+=distribution(e.extCreatureDice,crit?2:1).roll();
              }
              if(crit && e.extCritDice)amount+=distribution(e.extCritDice).roll();
              if(e.extHead && crit){
                if(extensionHead<0)extensionHead=e.extHead;
                if(extensionHead>0){extensionHead--;amount+=hp-dmg[target]<100?Math.max(0,hp-dmg[target]-amount):distribution([[10,10,1]]).roll();}
              }
              if(e.jimDarts && crit)""")
    at("amount*=e.damageMultiplier||1;","""if(e.extGrave && crit && extensionFavored){
                if(extensionGrave<0)extensionGrave=e.extGrave;
                if(extensionGrave>0){extensionGrave--;
                  if(random()<failProb(Math.min(30,amount),saves.con)){
                    if(lr>0)lr--;else amount=Math.max(amount,hp-dmg[target]);
                  }
                }
              }
              if(extensionDouble)amount+=Math.max(0,extensionAlternate);
              extensionMaximum=false;extensionTriple=false;extensionDouble=false;
              if(e.extVulnerableFirst && target===0)amount*=2;
              amount*=e.damageMultiplier||1;""")
    at('&& !e.dunamancy && !e.ifHit','&& !e.dunamancy && !e.extPowerWord && !e.extFeed && !e.extGrappleStart && !e.extRequireGrapple && !e.extCleanFinish && !e.extVulnerableFirst && !e.extRerollLow && e.extTargetTypeChance===undefined && !e.ifHit')
    at("||e.savePenaltyDie||e.saveReroll||","||e.savePenaltyDie||e.extHalfPenaltyDie||e.saveReroll||")
    at('*(e.damageMultiplier||1);\n          }','*(e.damageMultiplier||1)*(e.extVulnerableFirst && t===0?2:1);\n          }')
    at("if(adv)marked[t]=false;","if(e.extTargetTypeChance!==undefined){if(extensionTypes[t]===undefined)extensionTypes[t]=random()<e.extTargetTypeChance;if(!extensionTypes[t])continue;}if(e.extPowerWord && hp-dmg[t]<=100){dmg[t]=Math.max(dmg[t],hp);continue;}if(adv)marked[t]=false;")
    at("let addRoll=extraAttackDie(e.attackRollDie,random);","let addRoll=extraAttackDie(e.attackRollDie,random)-(e.extAimPenalty?1+Math.floor(random()*e.extAimPenalty):0);")
    at("roll=d20();\n              if(!e.rerollOne)", "roll=d20();if(e.extRerollAdvantage)roll=Math.max(roll,d20());if(e.extRicochet)addRoll+=1+Math.floor(random()*e.extRicochet);\n              if(!e.rerollOne)")
    at("if(e.extHead && crit){","""if(e.extRisk){
                const key="extension-risk";fightResources??={};
                const left=(e.extRiskBudget||0)-(fightResources[key]||0),paid=Math.min(2,Math.max(0,left));
                fightResources[key]=(fightResources[key]||0)+paid;
                let rolls=0;for(let n=0;n<paid;n++){let face;do{face=1+Math.floor(random()*e.extRisk);amount+=face;rolls++;}while(face===e.extRisk&&rolls<e.extRiskLimit);}
              }
              if(e.extHead && crit){""")
    at("const extra=t===0 && e.firstFailRider?e.firstFailRider:e.failRider;",
       "if(e.extHellStart&&fail)extensionFire[t]=true;const extra=t===0 && e.firstFailRider?e.firstFailRider:e.failRider;")
    at("const extensionMaxLoss=[0,0,0];","""const extensionMaxLoss=[0,0,0];
    let hallowedType,hallowedRound=-1,knockRound=-1,knockHits=0;
    let overexposure=-2;""")
    at("if(e.extRequireGrapple && !extensionGrappled)continue;", """if(e.extGates){
          for(let t=0;t<Math.min(count,e.targets||1);t++){
            const p=e.extGates===2?3:(dmg[t]>=hp/2?3:1);
            dmg[t]+=distribution([[p,6,1]]).roll();
          }
          continue;
        }
        if(e.extRequireGrapple && !extensionGrappled)continue;""")
    at("const extCrit=(e.extFavored", "const extCrit=e.extJade && overexposure>=clockRound?19:(e.extFavored")
    at("if(paidHay)extensionMoxie++;","""if(paidHay)extensionMoxie++;
              if(e.extJade){if(crit)overexposure=-2;else if(!triggered.eJade){triggered.eJade=true;overexposure=clockRound;}}""")
    at("if(e.extHemo){","""if(e.extHallowed && hallowedRound!==clockRound){
                hallowedRound=clockRound;hallowedType??=random()<e.extHallowedChance;
                if(hallowedType)amount+=e.extHallowed;
              }
              if(e.extHardKnocks){
                if(knockRound!==clockRound){knockRound=clockRound;knockHits=0;}
                if(++knockHits===2)amount+=distribution([[1,12,1]],crit?2:1).roll();
              }
              if(e.extHemo){""")
    at("&& !e.extFeed && !e.extGrappleStart","&& !e.extFeed && !e.extGates && !e.extGrappleStart")
    at("&& !e.extGates && !e.extGrappleStart","&& !e.extGates && !e.extCaustic && !e.extCriticalCondition && !e.extGrappleStart")
    at("if(e.extHellStart&&fail)extensionFire[t]=true;", """if(e.extCriticalCondition && e.kind==="save" && !(e.teamAutoFailMask & (1<<t))){
              const basic=failProb(e.dc,saves[e.stat]);
              const disadvantaged=Boolean(e.saveDisadv||((e.teamSaveDisadvMask||0)&(1<<t))||adv);
              const natural=disadvantaged?.0975:.05;
              const given=basic>0?(fail?natural/Math.max(chance,natural):0):(!fail?natural:0);
              if(given && random()<given){const extra=e.normal.roll();dmg[t]+=fail?extra:(e.half?Math.floor((v+extra)/2)-Math.floor(v/2):0);}
            }
            if(e.extCaustic && t===0 && (fail?v>0:e.half&&v>=2))dmg[t]+=distribution([[e.extCaustic,4,1]]).roll();
            if(e.extExorcismAugment && fail && random()<e.extExorcismAugment)dmg[t]+=distribution([[4,8,1]]).roll();
            if(e.extHellStart&&fail)extensionFire[t]=true;""")
    at("let hallowedType,hallowedRound=-1","let extendingFlame=0;let hallowedType,hallowedRound=-1")
    at("if(e.extGates){","""if(e.extFlameTick){
          if(extendingFlame)dmg[e.target||0]+=1+Math.floor(random()*extendingFlame);
          continue;
        }
        if(e.extGates){""")
    at("if(e.extHallowed && hallowedRound", """if(e.extFlameCharm)extendingFlame=Math.min(12,extendingFlame?extendingFlame+2:4);
              if(e.extHallowed && hallowedRound""")
    at("let extensionMaximum=false", "let extensionCharm=-1;let extensionMaximum=false")
    at("const roll=()=>{const a=extensionMaximum?", """const roll=()=>{
    if(extensionCharm>=0 && !extensionMaximum){
      let total=0;for(const [n,face,floor=1] of dice)for(let j=0;j<n*multiplier;j++){
        let f;do{f=Math.max(floor,1+Math.floor(random()*face));total+=f;
          if(f!==face||extensionCharm>=5)break;extensionCharm++;
        }while(true);
      }return total;
    }
    const a=extensionMaximum?""")
    at("extensionMaximum=paidHay;","extensionMaximum=paidHay;extensionCharm=crit&&e.extCharmDie?0:-1;")
    at("extensionMaximum=false;extensionTriple=false;", "extensionCharm=-1;extensionMaximum=false;extensionTriple=false;")
    at("&& !e.extGates && !e.extCaustic","&& !e.extFlameTick && !e.extGates && !e.extCaustic")
    at("let extendingFlame=0;", "let extensionSwarmNumber;let extendingFlame=0;")
    at("if(e.extFlameTick){","""if(e.extSwarmOrdinal!==undefined){
          extensionSwarmNumber??=2+Math.floor(random()*4);
          if(e.extSwarmOrdinal>=extensionSwarmNumber)continue;
        }
        if(e.extFlameTick){""")
    at("let extensionCharm=-1;","let sealReroll=false;let extensionCharm=-1;")
    at("if(extensionCharm>=0 && !extensionMaximum){","""if(sealReroll && !extensionMaximum){
      let total=0;for(const [n,face,floor=1] of dice)for(let j=0;j<n*multiplier;j++){
        let v=1+Math.floor(random()*face);if(v<=2)v=1+Math.floor(random()*face);total+=Math.max(floor,v);
      }return total;
    }
    if(extensionCharm>=0 && !extensionMaximum){""")
    at("const extCrit=e.extJade", "const extCrit=e.extSealCrit18 && !triggered.sealBurned?18:e.extJade")
    at("extensionMaximum=paidHay;", "sealReroll=Boolean(e.extSealReroll && !triggered.sealBurned);extensionMaximum=paidHay;")
    at("if(e.extForceCrit && extensionCritUsed<e.extForceCrit && (!crit||e.extTripleCrit)){","""const deathSeal=e.extSealCritical&&!triggered.extDeathstrike&&extensionCritUsed<e.extForceCrit;
              if(e.extForceCrit && (!e.extSealCritical || deathSeal) && extensionCritUsed<e.extForceCrit && (!crit||e.extTripleCrit)){
                if(deathSeal)triggered.extDeathstrike=true;""")
    at("if(riderContext.blinded)blindedVictim=target;", """if(e.bonuses.some(r=>r.key==="Baleful Interdict") && riderContext.used.has("Baleful Interdict") && !triggered.sealBurned){
                  triggered.sealBurned=true;
                  if(e.extSealCritical && deathSeal){const burned=e.bonuses.find(r=>r.key==="Baleful Interdict");amount+=burned.value.roll();}
                }
                if(riderContext.blinded)blindedVictim=target;""")
    at("extensionCharm=-1;extensionMaximum=false;", "sealReroll=false;extensionCharm=-1;extensionMaximum=false;")
    at("let extensionSwarmNumber;", "let beastTurn=-1,beastRemaining;const web=[false,false,false];let extensionSwarmNumber;")
    at("if(e.extSwarmOrdinal!==undefined){","""if(e.extPoisonTick){
          for(let t=0;t<Math.min(count,e.targets||1);t++)if(web[t]){
            if(random()<.5&&random()>=failProb(e.dc,saves.str)){web[t]=false;continue;}
            dmg[t]+=e.normal.roll();
          }
          continue;
        }
        if(e.extSwarmOrdinal!==undefined){""")
    at("if(e.extExorcismAugment && fail","if(e.extPoisonWeb && fail)web[t]=true;if(e.extExorcismAugment && fail")
    at("&& !e.extFlameTick && !e.extGates", "&& !e.extPoisonWeb && !e.extPoisonTick && !e.extFlameTick && !e.extGates")
    at("let amount=(lastCrit&&e.hew ? (crit?e.chew:e.hew) : (crit?e.critical:e.normal)).roll()+(e.flat||0);",
       """let amount;
              if(e.extBeastChoice && beastTurn!==clockRound && (beastRemaining??=e.extBeastChoice)>0 && e.dice?.length && !(lastCrit&&e.hew)){
                beastTurn=clockRound;beastRemaining--;
                const mult=crit?2:1,weapon=distribution([e.dice[0]],mult),rest=distribution(e.dice.slice(1),mult);
                amount=Math.max(weapon.roll(),weapon.roll())+rest.roll()+(e.flat||0);
              }else amount=(lastCrit&&e.hew ? (crit?e.chew:e.hew) : (crit?e.critical:e.normal)).roll()+(e.flat||0);""")
    at("amount*=e.damageMultiplier||1;", "amount*=e.damageMultiplier||1;amount+=e.extSeparatePoison||0;")
    at("let beastTurn=-1,beastRemaining;", "let hungerStock,hungerControl,hungerFrom=-1,hungerAct=-1,hungerTarget,hungerGrip=false;let beastTurn=-1,beastRemaining;")
    at("if(e.extPoisonTick){","""if(e.extHunger && hungerAct===clockRound)continue;
        if(e.extHunger && hungerFrom>=0 && clockRound>=hungerFrom){
          const h=e.extHunger;
          if(hungerAct!==clockRound && h.near){
            hungerAct=clockRound;hungerTarget??=random()<h.eligible;
            if(hungerTarget){
              if(hungerGrip){extensionMaxLoss[0]+=distribution(h.pool).roll()+h.flat;dmg[0]=Math.max(dmg[0],Math.min(hp,extensionMaxLoss[0]));hungerFrom=-1;}
              else hungerGrip=random()<failProb(h.dc,Math.max(saves.str,saves.dex));
            }
          }
          continue;
        }
        if(e.extPoisonTick){""")
    at("if(e.extChainTarget && !hit)triggered.extChainMiss=true;", """if(e.extHunger && !hit && hungerFrom<0){
              const h=e.extHunger;hungerStock??=h.stock;hungerControl??=h.control;
              if(hungerStock>=h.cost)hungerStock-=h.cost;
              else if(hungerControl>0)hungerControl--;
              else hungerFrom=clockRound+1;
            }
            if(e.extChainTarget && !hit)triggered.extChainMiss=true;""")
    at("let hungerStock,hungerControl,","let formulaFight=0,wormAlive=true;const wormTurns=[-1,-1],pestSuccess=[0,0,0],pestExhaust=[0,0,0];let hungerStock,hungerControl,")
    at("if(e.extHunger && hungerAct===clockRound)continue;","""if(e.extFormulaFight){
          if(!formulaFight)formulaFight=random()<.5?1:2;
          if(formulaFight!==e.extFormulaFight)continue;
        }
        if(e.extPestilence){
          for(let t=0;t<Math.min(count,e.targets||1);t++)if(pestSuccess[t]<3){
            if(random()<saveProbability(e,saves.con-2*pestExhaust[t],t)){dmg[t]+=e.normal.roll();pestExhaust[t]++;}
            else pestSuccess[t]++;
          }
          continue;
        }
        if(e.extHunger && hungerAct===clockRound)continue;""")
    at("if(e.extVulnerableFirst && target===0)amount*=2;", """if(e.extBloodWorm){
                const actor=e.extWormBorrowed?1:0;
                if(e.extWormBorrowed)amount=wormAlive && e.extDystrophy?amount:0;
                else if(wormAlive && e.extDystrophy)amount*=2;
                if(wormAlive && wormTurns[actor]!==clockRound){
                  wormTurns[actor]=clockRound;amount+=distribution([[e.extBloodWorm,6,1]],crit?2:1).roll();
                  if(random()>=failProb(e.extWormDC,saves.con))wormAlive=false;
                }
              }
              if(e.extVulnerableFirst && target===0)amount*=2;""")
    at("&& !e.extPoisonWeb && !e.extPoisonTick", "&& !e.extFormulaFight && !e.extPestilence && !e.extPoisonWeb && !e.extPoisonTick")
    at("if(e.extFormulaFight){","""if(e.extHelpDelta){
          if(e.edge||e.teamAdvantage||e.disadv)continue;
          const first=d20(),second=d20(),best=Math.max(first,second),bonus=e.extHelpDelta;
          const defense=Number.isInteger(ac)?ac:Math.floor(ac)+(random()<ac%1?1:0);
          const landed=r=>r===20||(r!==1&&r+bonus>=defense);
          if(!landed(first)&&landed(best)){
            dmg[e.target||0]+=e.normal.roll()+e.extHelpMod+(best===20?distribution([[1,e.extHelpDie,1]]).roll():0);
          }else if(landed(first)&&first!==20&&best===20)dmg[e.target||0]+=distribution([[1,e.extHelpDie,1]]).roll();
          continue;
        }
        if(e.extFormulaFight){""")
    at("&& !e.extFormulaFight && !e.extPestilence","&& !e.extHelpDelta && !e.extFormulaFight && !e.extPestilence")
    at("let formulaFight=0,wormAlive=true;", "let grazingTurn=-1,grazingLeft;let formulaFight=0,wormAlive=true;")
    at("if(e.extHunger && !hit && hungerFrom<0){", """if(!hit && e.extGrazingBudget && grazingTurn!==clockRound && (grazingLeft??=e.extGrazingBudget)>0){
              grazingTurn=clockRound;grazingLeft--;
              dmg[e.target||0]+=Math.max(1,1+Math.floor(random()*e.extGrazingDie)+e.extGrazingMod);
            }
            if(e.extHunger && !hit && hungerFrom<0){""")
    # The certified fast path rejects unknown event fields; custom actions always
    # use the audited general engine. Its vanilla control stream remains exact.
    fast=(HERE/"official_damage_weapon.inc").read_text("utf8")
    at("function evaluate(payload){",fast+"\nfunction evaluate(payload){")
    at("output.push(sim(j));","output.push(pureWeapon(j)??sim(j));")
    stamp=hashlib.sha256(source.encode()).hexdigest()
    WORK.mkdir(exist_ok=True,parents=True);directory=WORK/("kernel-"+stamp[:16]);directory.mkdir(exist_ok=True)
    p=directory/"simulate.mjs"
    if not p.is_file():
        with NamedTemporaryFile(dir=directory,delete=False,mode="w",encoding="utf8") as fp:
            fp.write(source);tmp=Path(fp.name)
        replace(tmp,p)
    return p,stamp


class Stream:
    def __init__(self,path):
        self.proc=subprocess.Popen(["node",str(path),"--stream"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                   text=True,encoding="utf8",bufsize=1)
        atexit.register(self.close)
    def __call__(self,jobs,n,seed):
        if not jobs:return []
        self.proc.stdin.write(json.dumps(dict(jobs=jobs,trials=n,seed=seed),separators=(",",":"))+"\n");self.proc.stdin.flush()
        data=json.loads(self.proc.stdout.readline())
        if "error" in data:raise RuntimeError(data["error"])
        return data["values"]
    def close(self):
        if self.proc is None:return
        p,self.proc=self.proc,None
        p.stdin.close()
        try:p.wait(timeout=3)
        except subprocess.TimeoutExpired:p.terminate();p.wait()


class Cache(measure.JobCache):
    def __init__(self,path,donors,runner):
        path.parent.mkdir(parents=True,exist_ok=True)
        self.db=sqlite3.connect(path,timeout=120)
        self.db.execute("CREATE TABLE IF NOT EXISTS dice(h BLOB PRIMARY KEY,v TEXT NOT NULL) WITHOUT ROWID")
        self.values={};self.priors=[self.db]
        for p in donors:
            if p.exists():self.priors.append(sqlite3.connect(p.as_uri()+"?mode=ro",uri=True,timeout=60))
        from extension_damage_compat import HISTORY
        self.edition=next((k for k,_ in HISTORY if k.startswith(path.parent.name[5:])),path.parent.name[5:])
        self.clean_history=[];self.checked=[]
        for donor in WORK.glob("dice-*/"+path.name):
            if donor==path:continue
            connection=sqlite3.connect(donor.as_uri()+"?mode=ro",uri=True,timeout=60)
            self.clean_history.append(connection)
            version=next((k for k,_ in HISTORY if k.startswith(donor.parent.name[5:])),None)
            kernel=WORK/("kernel-"+donor.parent.name[5:])/"simulate.mjs"
            if version and kernel.is_file() and hashlib.sha256(kernel.read_text("utf8").encode()).hexdigest()==version:
                self.checked.append((version,connection))
        self.runner=runner
    def numeric(self,jobs,samples,seed):
        mark=measure.node;measure.node=self.runner
        try:
            if not self.clean_history:result=super().numeric(jobs,samples,seed)
            else:
                from extension_damage_compat import flags,licensed
                groups={};merged=[None]*len(jobs)
                for i,j in enumerate(jobs):
                    uses=flags(j["turns"])
                    proofs=tuple(s for s,_ in self.checked if s in licensed(self.edition,uses)) if uses else None
                    groups.setdefault(proofs,[]).append((i,j))
                normal=self.priors
                for proofs,group in groups.items():
                    self.priors=normal+(self.clean_history if proofs is None else [db for k,db in self.checked if k in proofs])
                    try:value=super().numeric([j for _,j in group],samples,seed)
                    finally:self.priors=normal
                    for (i,_),v in zip(group,value):merged[i]=v
                result=merged
        finally:measure.node=mark
        if len(self.values)>125000:self.values.clear()
        return result
    def close(self):
        for db in self.priors+self.clean_history:db.close()

const fastJobKeys=new Set(["target","turns","salt","boon","luck","head","lr","countWeapons","actorReport","report","trajectory","paralyzed"]);
const fastEventKeys=new Set(("kind dice count flat bonus weapon edge elf disadv noAdv mastery studied tableFace tableKey tableSides "+
  "nat vorpal tattoo tattooCrit first shiningDice ifChanceFlag onAttempt ifShining ifNotShining oneRollRider oneRollRiderCrit "+
  "markOnly newOwnerTurn cantrip castSpell targets target graze crit hewDice whenCrit rollFloor withinFive damageMultiplier "+
  "longThrowDisadv teamAttackAdvantage teamAttackAdvMask teamProneDisadvMask teamNextAdvMask teamAutoCritMask "+
  "swarmGrowth swarmGrowthRound teamAutoFailMask teamSaveDisadvMask teamRiderSaveDisadv onceBonus topple proneAdv toppleStat teamToppleAutoFail teamToppleDisadv").split(" "));
function pureWeapon(job){
  if(job.target.count!==1||job.report||job.trajectory||!Object.keys(job).every(k=>fastJobKeys.has(k)))return null;
  let tableKey,flagKey,bonusKey;
  const turns=[];
  for(const row of job.turns){
    const tr=[];
    for(const e of row){
      if(e.kind!=="attack"&&e.kind!=="auto"||e.target>0||!Object.keys(e).every(k=>fastEventKeys.has(k)))return null;
      if(e.tableFace){
        const key=e.tableKey||"randomTable";
        if(tableKey!==undefined&&tableKey!==key)return null;
        tableKey=key;
      }
      for(const key of [e.ifChanceFlag,e.onAttempt]){
        if(key===undefined)continue;
        if(flagKey!==undefined&&flagKey!==key)return null;
        flagKey=key;
      }
      // Zero-effect automatically resolved stamps have no saving-throw RNG.
      // Other automatic payloads can use the generic fallthrough; the
      // frozen simulator integrates a single unguarded auto hit exactly.
      if(e.kind==="auto"&&((e.dice||[]).length||(e.flat||0)||e.oneRollRider))return null;
      const v=prepare(e);
      let simpleBonus;
      if(e.onceBonus){
        if(e.kind!=="attack"||v.bonuses.length!==1)return null;
        const r=v.bonuses[0],source=Array.isArray(e.onceBonus)?e.onceBonus[0]:e.onceBonus;
        if(Object.keys(source).some(k=>!["key","dice","flat","crit"].includes(k)))return null;
        const key=r.key||"first-bonus";if(bonusKey!==undefined&&bonusKey!==key)return null;
        bonusKey=key;simpleBonus=r;
      }
      const g=e.swarmGrowth,sw=e.swarmGrowthRound;
      const ground=g?distribution([[2*g.cells,4,1]]):null,apart=g?distribution([[1,g.face,1]]):null;
      const exit=sw?.walkCells?distribution([[2*sw.walkCells,4,1]]):null;
      const dc=g?saveProbability({dc:g.dc,stat:"str",teamAutoFailMask:e.teamAutoFailMask||0,teamSaveDisadvMask:e.teamSaveDisadvMask||0,saveDisadv:Boolean(e.teamRiderSaveDisadv)},job.target.saves.str,0):0;
      
      tr.push({g,sw,ground,apart,exit,dc,simpleBonus,autoFail:!!(e.teamAutoFailMask&1),auto:e.kind==="auto",reset:!!e.newOwnerTurn, face:e.tableFace||0,sides:e.tableSides||25,
        ifLight:!!e.ifShining,ifDark:!!e.ifNotShining,setFlag:!!e.onAttempt,needFlag:!!e.ifChanceFlag,
        needCrit:!!e.whenCrit,repeat:e.count||1,edge:!!e.edge,elf:!!e.elf,dis:!!e.disadv,noAdv:!!e.noAdv,
        supplied:!!(e.teamAttackAdvantage||(e.teamAttackAdvMask&1)),firstAdv:!!(e.teamNextAdvMask&1),
        far:!!(e.longThrowDisadv||(e.teamProneDisadvMask&1)),autoCrit:!!(e.teamAutoCritMask&1),
        crit:e.crit||20,bonus:e.bonus||0,floor:e.rollFloor||0,
        vex:e.mastery==="vex",studied:!!e.studied,graze:e.graze||0,only:!!e.markOnly,
        normal:v.normal.roll,critical:v.critical.roll,hew:v.hew,chew:v.chew,flat:e.flat||0,
        first:e.first?v.rider:null,cfirst:e.first?v.crider:null,shine:v.shiningHit,cshine:v.shiningCrit,
        rider:v.spellRider,crider:v.spellCrit, tattoo:e.tattoo,ctattoo:e.tattooCrit,
        vorpal:!!e.vorpal,nat:e.nat||0,mult:e.damageMultiplier||1,within:e.withinFive!==false,
        topple:e.topple,proneAdv:!!e.proneAdv,autoTopple:!!e.teamToppleAutoFail,disTopple:!!e.teamToppleDisadv,
        toppleChance:e.topple?failProb(e.topple,job.target.saves[e.toppleStat||"con"]):0});
    }
    turns.push(tr);
  }
  if(turns.length===1&&turns[0].length===1&&turns[0][0].auto)return null;
  const hp=job.target.hp,ac=job.target.ac,intAc=Number.isInteger(ac),floorAc=Math.floor(ac),acFrac=ac%1;
  const pz=!!job.paralyzed,head=!!job.head,countW=!!job.countWeapons;
  seed=(input.seed^Math.imul(job.salt,2654435761))>>>0||17;
  let rawSum=0,capSum=0,square=0,kills=0;
  for(let i=0;i<trials;i++){
    let field=false,inside=true,endpoint=0;let dmg=0,prior=0,table=0,light=false,token=false,luck=!!job.luck,lr=job.lr||0,charges=10,guiding=false;
    for(let t=0;t<turns.length;t++){
      let swarmUsed=false,swarmMeleeLost=false,bonusUsed=false;let first=true,boon=!!job.boon,usedRider=false,turnCrit=false,lastCrit=false,flag=false,prone=false;
      const row=turns[t];
      for(let k=0;k<row.length;k++){
        const e=row[k];
        if(e.sw){
          field=true;
          if(e.sw.elapsed&&inside&&e.sw.retreat){if(e.exit)dmg+=e.exit.roll();inside=false;}continue;
        }
        if(e.g&&swarmMeleeLost)continue;
        if(e.reset){bonusUsed=false;first=true;boon=!!job.boon;usedRider=false;turnCrit=false;}
        if((e.ifLight&&!light)||(e.ifDark&&light)||(e.needFlag&&!flag))continue;
        if(e.setFlag)flag=true;
        if(e.needCrit&&!turnCrit)continue;
        if(e.face){if(!table)table=1+Math.floor(random()*e.sides);if(table!==e.face)continue;}
        if(e.auto)continue;
        for(let j=0;j<e.repeat;j++){
          const flash=e.firstAdv&&!guiding;
          if(flash)guiding=true;
          const supplied=!e.noAdv&&(flash||e.supplied||light);
          const innate=!e.noAdv&&(pz||e.edge||token||(prone&&e.proneAdv));
          const edge=e.far||e.noAdv?1:supplied?(e.dis?1:(e.elf?3:2)):innate?(e.elf?3:2):1;
          const dis=e.far?!(supplied||innate):e.dis&&edge===1&&!supplied;
          let roll=d20();
          if(edge>=2)roll=Math.max(roll,d20());
          if(edge>=3)roll=Math.max(roll,d20());
          if(dis)roll=Math.min(roll,d20());
          const armor=intAc?ac:floorAc+(random()<acFrac?1:0);
          if(e.floor)roll=Math.max(e.floor,roll);
          let crit=roll>=e.crit,hit=crit||(roll!==1&&roll+e.bonus>=armor);
          if(!hit&&luck){luck=false;hit=true;crit=true;roll=20;}
          if(!hit&&boon){hit=true;boon=false;}
          if(hit&&((pz&&e.within)||e.autoCrit))crit=true;
          token=(e.vex&&hit)||(e.studied&&!hit);
          if(hit){
            let amount=(lastCrit&&e.hew?(crit?e.chew:e.hew).roll():(crit?e.critical():e.normal()))+e.flat;
            if(e.g&&field&&!swarmUsed&&(!inside||e.g.eligible)){
              swarmUsed=true;
              if(!inside)dmg+=e.apart.roll();
              else {
                let failed=e.autoFail||random()<e.dc;
                if(failed&&lr>0){lr--;failed=false;}
                if(failed){dmg+=e.ground.roll();endpoint=1-endpoint;if(e.g.outAfterPush)inside=false;
                  if(e.g.losesMelee)swarmMeleeLost=true;if(e.g.knockProne)prone=true;}
              }
            }
            if(e.shine&&!light){amount+=(crit?e.cshine:e.shine).roll();light=true;}
            if(first&&e.first){amount+=(crit?e.cfirst:e.first).roll();first=false;}
            if(e.simpleBonus&&!bonusUsed){bonusUsed=true;amount+=(crit?e.simpleBonus.critical:e.simpleBonus.value).roll()+(e.simpleBonus.flat||0);}
            if(e.rider&&!usedRider){amount+=(crit?e.crider:e.rider).roll();usedRider=true;}
            if(e.topple&&!prone)prone=e.autoTopple||e.topple===true||random()<(e.disTopple?1-(1-e.toppleChance)**2:e.toppleChance);
            if(e.tattoo&&charges>0){amount+=(crit?e.ctattoo:e.tattoo).roll();charges--;}
            if(roll===20){
              if(e.vorpal&&head&&lr===0)amount=Math.max(amount,hp-dmg);
              else {amount+=e.nat;if(e.vorpal&&lr>0)lr--;}
            }
            amount*=e.mult;
            if(e.only&&!countW)prior+=amount;else dmg+=amount;
          }else if(e.only&&!countW)prior+=e.graze*e.mult;else dmg+=e.graze*e.mult;
          lastCrit=crit;turnCrit||=crit;
        }
      }
    }
    const cap=Math.min(Math.max(0,hp-prior),dmg);rawSum+=dmg;capSum+=cap;square+=cap*cap;kills+=dmg+prior>=hp;
  }
  const rounds=turns.length,mean=capSum/trials;
  return [rawSum/trials/rounds,mean/rounds,kills/trials,Math.sqrt(Math.max(0,square/trials-mean*mean)/trials)/rounds,...(job.actorReport?[0,0]:[])];
}

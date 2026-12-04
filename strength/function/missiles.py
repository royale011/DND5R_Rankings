"""Pay darts, character features and refresh slots only on the Valda Missile Mage's own cast."""
from pathlib import Path
from .core import LINKED

MAGE="Wizard/Magic Missile Mage/ValdaPlayerPack2"
TARGETS=(MAGE,MAGE+LINKED)


def patch(files):
    combat="tier-adventure-days/trial/combat.mjs";jobs="tier-adventure-days/field-trial/jobs.mjs"
    files["tier-adventure-days/trial/missile-funding.mjs"]=Path(__file__).with_name("missiles.mjs").read_text("utf8")
    files[combat]="import * as fundedMM from './missile-funding.mjs';\n"+files[combat].replace("\r\n","\n")
    files[jobs]="import * as fundedMM from '../trial/missile-funding.mjs';\n"+files[jobs].replace("\r\n","\n")
    def edit(f,old,new):
        if files[f].count(old)!=1:raise ValueError(("changed printed missile hook",f,old))
        files[f]=files[f].replace(old,new)
    edit(combat,"  if(p.publication){\n    const existing=new Set(p.offense.map(row=>row[0]));",
         """  if(p.publication?.fundedMissileMage&&!p.offense.some(([n])=>n==='Magic Missile'))p.offense.push(['Magic Missile',ray['Magic Missile']]);
  if(p.publication){
    const existing=new Set(p.offense.map(row=>row[0]));""")
    edit(combat,"const faces=(dice+up*Math.floor((pay[1]-min)/(rule[10]||1)))*(sides+1)/2+flat;",
         """let faces=(dice+up*Math.floor((pay[1]-min)/(rule[10]||1)))*(sides+1)/2+flat;
      if(n==='Magic Missile')faces=fundedMM.value(a,pay,faces);""")
    edit(combat,"const extraDarts=n===","if(n==='Magic Missile'&&fundedMM.resolve(day,i,foes,pay,monsterSave,reduceHP,{legendary:usedLegendary}))return;\n  const extraDarts=n===")
    edit(combat,"let ac=a.p.ac+(a.shieldRound===day.at?5:0)","let ac=a.p.ac+fundedMM.orbitAc(a,day)+(a.shieldRound===day.at?5:0)")
    edit(combat,"if(mod<ac){wl.afterIncomingMiss(day,i,{round});continue;}","if(mod<ac){fundedMM.miss(a,e,day,reduceHP);wl.afterIncomingMiss(day,i,{round});continue;}")
    edit(combat,"if(!natHit(face,m.hit,ac)){if(day.warlordActive)","if(!natHit(face,m.hit,ac)){fundedMM.miss(a,e,day,reduceHP);if(day.warlordActive)")
    edit(combat,"if(!natHit(face,m.hit,ac))continue;","if(!natHit(face,m.hit,ac)){fundedMM.miss(a,e,day,reduceHP);continue;}")
    edit(combat,"a.pay('Shield',pay);a.shieldRound=day.at;a.react=false;continue;","a.pay('Shield',pay);a.shieldRound=day.at;a.react=false;fundedMM.miss(a,e,day,reduceHP);continue;")
    edit(combat,"if(day.warlordActive)wl.endEnemyTurn(e,o.reach);",
         "if(day.warlordActive)wl.endEnemyTurn(e,o.reach);for(const ally of day.party)fundedMM.enter(ally,e,day,reduceHP);")
    edit(combat,"if(e.stingSleep){denied++;continue;}",
         "if(e.stingSleep||fundedMM.stunned(e)){denied++;for(const ally of day.party)fundedMM.enter(ally,e,day,reduceHP);continue;}fundedMM.stand(e);")
    edit(combat,"if(e.stingSleep&&(attribute===0||attribute===1))return false;","if((e.stingSleep||fundedMM.stunned(e))&&(attribute===0||attribute===1))return false;")
    edit(combat,"const n=barbsFace(actor,d,adv);","const n=barbsFace(actor,d,fundedMM.stunned(target)?(adv<0?0:1):adv);")
    edit(combat,"          continue;}\n        activeEnemies++;","          for(const ally of day.party)fundedMM.enter(ally,e,day,reduceHP);continue;}\n        activeEnemies++;")
    edit(jobs,"const attempt=bestSpell(d,eligible);","""const stun=approach<=120&&!(q.condition??[]).includes('stunned')&&fundedMM.control(a,5);
        if(stun){
          a.pay('Magic Missile',stun);
          if(!barbsFieldSave(d,scales(t,[2,4,6,9]),p.dc,{urgent:true,distance:approach,turnOwner:0})&&!reserve())return turn?.5:1;
          continue;
        }
        const attempt=bestSpell(d,eligible);""")
    edit(jobs,"const rank=scales(t,[1,3,5,8]);const pay=cast(d,'Dispel Magic');",
         """const rank=scales(t,[1,3,5,8]);
    if(p.publication?.fundedMissileMage&&(d.sccFieldDistance??60)<=120){
      const q=a.can('Magic Missile'),remove=a.can('Dispel Magic'),con=scales(t,[2,4,6,8]);
      const estimate=q?Math.min(30,Math.max(10,Math.floor(fundedMM.value(a,q,0)/2))):0;
      if(q&&(!remove||remove[1]<rank&&(estimate-con-1)/20>(11-rank+p.prime)/20)){
        a.pay('Magic Missile',q);const damage=fundedMM.direct(a,q,d.r);
        return Number(!barbsFieldSave(d,con,Math.min(30,Math.max(10,Math.floor(damage/2))),{turnOwner:0,distance:d.sccFieldDistance??60}));
      }
    }
    const pay=cast(d,'Dispel Magic');""")
    edit(jobs,"if(d.window&&!a.con&&a.can('Tortoise Shell')","if(!fundedMM.prepareShield(a,d)&&d.window&&!a.con&&a.can('Tortoise Shell')")
    edit(jobs,"let amount=packet(d,q,external?'attack':'save',ac,p.save[attr[q.attr]]);","let amount=packet(d,q,external?'attack':'save',ac+fundedMM.orbitAc(a,d),p.save[attr[q.attr]]);")
    miss="if(b===1||b!==20&&b+q.hit<ac)return 0;"
    if files[jobs].count(miss)!=2:raise ValueError(("changed incoming actual hit/miss",jobs))
    files[jobs]=files[jobs].replace(miss,"if(b===1||b!==20&&b+q.hit<ac){fundedMM.fieldMiss(d);return 0;}")
    edit(jobs,"defender.pay('Shield',shield);defender.react=false;return 0;","defender.pay('Shield',shield);defender.react=false;fundedMM.fieldMiss(d);return 0;")
    return files

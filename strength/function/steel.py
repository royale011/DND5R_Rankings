"""Apply the EFA Steel Defender only to its measured class or manuscript portfolio."""
from pathlib import Path

KEY="Artificer/Battle Smith/EFA"
MANUSCRIPT="build:战士 ／ 奇械师：魔法装备武器平台"


def patch(files):
    trial="tier-adventure-days/trial/";combat=trial+"combat.mjs";actors=trial+"actors.mjs"
    jobs="tier-adventure-days/field-trial/jobs.mjs";companions="published-coverage/companions.mjs"
    files[trial+"steel-vector.mjs"]=Path(__file__).with_name("steel_runtime.mjs").read_text("utf8")
    for filename in (combat,actors,jobs):
        module="../trial/steel-vector.mjs" if filename==jobs else "./steel-vector.mjs"
        files[filename]="import * as steel from '"+module+"';\n"+files[filename].replace("\r\n","\n")
    def edit(filename,needle,replacement):
        if files[filename].count(needle)!=1:raise ValueError(("unmatched EFA program",filename,needle[:85],files[filename].count(needle)))
        files[filename]=files[filename].replace(needle,replacement)
    edit(actors,"p.mod={};p.floor={};p.adv={};","steel.prepare(p);p.mod={};p.floor={};p.adv={};")
    edit(actors,"this.shortCount++;this.rageOn=false;","steel.restore(this,dice,false);this.shortCount++;this.rageOn=false;")
    actions=trial+"actions.mjs";files[actions]="import * as steel from './steel-vector.mjs';\n"+files[actions]
    edit(actions,"this.rests++;this.hours++;","steel.reviveAtBreak(this);this.rests++;this.hours++;")
    edit(companions,"pet.hp=Math.max(0,pet.hp-dealt);","pet.hp=Math.max(0,pet.hp-dealt);if(pet.kind==='steel'&&oldHP>0&&!pet.hp)pet.diedAt=day.hours;")
    edit(companions,"if(!pet.hp&&owner.p.publication.chassis.ancient", "if(!pet.hp&&owner.p.publication?.chassis?.ancient")
    edit(combat,"const pets=day.publicParty?encounterPets(day,o,dice):[];","const pets=day.publicParty?encounterPets(day,o,dice):[];steel.encounter(day,o,foes,pets);")
    edit(combat,"day.battleIds=null;day.combatReach=null;","day.steelBattle=false;day.battleIds=null;day.combatReach=null;")
    edit(combat,"export function offense(day,i,foes,near,options={}){", """export function offense(day,i,foes,near,options={}){
  const manual=steel.single(day,i,foes,near);
  try{return originalOffense(day,i,foes,near,options);}
  finally{if(manual)steel.finish(day,i,foes,near,attackRoll,reduceHP,healAmount);}
}
function originalOffense(day,i,foes,near,options={}){""")
    edit(combat,"if(a.hp<=0){\n        if(p.publication?.chassis.pet)","if(a.hp<=0){\n        if(steel.level(p)&&!a.dead){steel.approach(a);steel.finish(day,index,foes,false,attackRoll,reduceHP,healAmount,true);}\n        if(p.publication?.chassis.pet)")
    edit(combat,"a.round();\n      if(day.parityActive)","a.round();if(steel.level(p))steel.approach(a);\n      if(day.parityActive)")
    edit(combat,"if(day.sccDistances&&near)day.sccDistances.set(index,", "if(day.steelPositions)day.steelPositions[index]=!!near;\n      if(day.sccDistances&&near)day.sccDistances.set(index,")
    edit(combat,"}finally{\n        if(p.publication?.chassis.pet)","}finally{\n        if(steel.level(p))steel.finish(day,index,foes,!!day.steelPositions?.[index],attackRoll,reduceHP,healAmount);\n        if(p.publication?.chassis.pet)")
    edit(combat,"if(s==='Battle Smith'||s==='Beast Master'||s==='Drakewarden'){","if(s==='Battle Smith')return;\n  if(s==='Beast Master'||s==='Drakewarden'){")
    edit(combat,"const roll=d.die(20);let face=warlordDisadvantage||", "const guard=steel.deflect(day,e,reduceHP);const roll=d.die(20);let face=guard||warlordDisadvantage||")
    edit(combat,"for(let j=0;j<m.swings&&a.hp>0;j++){", "for(let j=0;j<m.swings&&a.hp>0&&!e.steelDefeated;j++){")
    edit(combat,"let [mod,die]=weapon(p,near);","let [mod,die]=weapon(p,near);\n  if(steel.level(p)&&!rawAttack(p,near)&&!steel.paidWeapon(a,near,null,rod)&&extra!=='trueStrike')mod=near?Math.max(p.stat[0],p.stat[1]):p.stat[1];")
    edit(combat,"if(primaryEnchanted){flat++;acc++;}","""if(primaryEnchanted){flat++;acc++;}
  if(steel.level(p)>=5&&!extra&&!rod&&atts>=2&&(!a.bonus||steel.smite(a,e,near,printed))&&steel.canCommand(a)){
    const chance=b=>clip((21+b-m.ac)/20,.05,.95);
    if(chance(p.stat[3]+p.pb)*(6.5+p.stat[3])>=chance(acc)*((die+1)/2+flat)&&
       steel.command(day,i,e,near,'replace',attackRoll,reduceHP,healAmount))atts--;
  }""")
    edit(combat,"const magical=rod||a.sacred||p.magicWeapons||primaryEnchanted||", "const magical=rod||a.sacred||(steel.level(p)?steel.paidWeapon(a,near,printed,rod):p.magicWeapons)||primaryEnchanted||")
    edit(combat,"const hpBefore=e.hp;reduceHP(e,raw,type);", "const hpBefore=e.hp;reduceHP(e,raw,type);\n    if(steel.level(p)){if(steel.paidWeapon(a,near,printed,rod))steel.jolt(day,i,e,h,near,reduceHP,healAmount);steel.applySmite(day,i,e,near,printed,h,reduceHP,monsterSave,usedLegendary);}")
    edit(combat,"const n=barbsFace(actor,d,adv);", "const n=barbsFace(actor,d,steel.glow(target)?adv<0?0:1:adv);")
    edit(jobs,"const external=!!c;\n  function act(round,pre){", "const external=!!c;steel.fieldStart(d,q,dist,external);\n  function act(round,pre){")
    edit(jobs,"a.round();let main=pre||!locked;", "a.round();if(!pre&&d.steelField)steel.approach(a);let main=pre||!locked;")
    edit(jobs,"const before=a.bonus;\n      const nearby=patients.map(", "if(d.steelField)steel.fieldAid(d,patients[target],10*target);\n      const before=a.bonus;\n      const nearby=patients.map(")
    edit(jobs,"const a=d.r.die(20);let b=edge?", "if(d.steelField&&d.steelField.hp<=0)return 0;\n    if(d.steelField&&steel.deflect(d,d.steelField,(e,v)=>{e.hp=Math.max(0,e.hp-v);})){edge=true;}\n    const a=d.r.die(20);let b=edge?")
    return files

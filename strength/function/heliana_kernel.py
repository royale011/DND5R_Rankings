"""The shared selected Heliana choices are activated only in the two named portfolios."""
from pathlib import Path


def patch(files):
    base="tier-adventure-days/trial/";jobs="tier-adventure-days/field-trial/jobs.mjs"
    actors=base+"actors.mjs";act=base+"actions.mjs";combat=base+"combat.mjs";barbs=base+"barbs.mjs";healing=base+"healing.mjs"
    files[base+"heliana-vector.mjs"]=Path(__file__).with_name("heliana_runtime.mjs").read_text("utf8")
    for f in (actors,act,combat,barbs,healing,jobs):
        files[f]="import * as hv from '"+("../trial/" if f==jobs else "./")+"heliana-vector.mjs';\n"+files[f].replace("\r\n","\n")
    def edit(file,old,new):
        if files[file].count(old)!=1:raise ValueError(("different immutable Heliana hook",file,old))
        files[file]=files[file].replace(old,new)
    edit(actors,"this.bodies=[];this.gems=","hv.init(this);this.bodies=[];this.gems=")
    edit(actors,"if(n===SCC&&barbsMode(this.w)==='off')return null;","if(hv.lethargic(this))return null;if(n===SCC&&barbsMode(this.w)==='off')return null;")
    edit(actors,"round() {beginTurn(this);this.bonus=true;this.react=true;this.slotTurn=false;}",
         "round() {beginTurn(this);this.bonus=true;this.react=true;this.slotTurn=false;hv.start(this,this.sccDay);if(hv.lethargic(this)){this.react=false;this.bonus=false;}}")
    edit(actors,"export function uniformProfile","""const originalPaidHelianaSpell=Actor.prototype.pay;
Actor.prototype.pay=function(n,q){const used=originalPaidHelianaSpell.call(this,n,q);if(used)hv.cast(this,n,q);return used;};
const originalHelianaRest=Actor.prototype.rest;
Actor.prototype.rest=function(long,dice){
 const old=this.special?.heliana,tally=this.helStats,ret=originalHelianaRest.call(this,long,dice);
 if(old&&!this.dead){if(long){this.helStats=tally;this.special.heliana.base=old.base;this.special.heliana.exhaust=old.exhaust;}hv.rest(this,long,dice);}
 return ret;
};
export function uniformProfile""")
    edit(barbs,"day.sccTime=(day.sccTime??0)+seconds;","day.sccTime=(day.sccTime??0)+seconds;hv.elapsed(day);")
    edit(healing,"export function singleSpellHealing(a,patient,payment,raw,maximumRoll=raw){",
         "export function singleSpellHealing(a,patient,payment,raw,maximumRoll=raw){\n  hv.patient(a,patient);")
    edit(healing,"a.pay(plan.name,plan.pay);if(plan.ba)a.bonus=false;","a.pay(plan.name,plan.pay);hv.patient(a,plan.patients[0]?.target);if(plan.ba)a.bonus=false;")
    edit(healing,"caster.special.onTurn=false;","caster.special.onTurn=false;const h=caster.special?.heliana;if(h?.relapse&&caster.special.ownerTurns>=h.relapse)h.relapse=0;if(caster.special.foodUntil===caster.special.ownerTurns)delete caster.special.food;")
    edit(act,"choices(ids=all){return ids.filter(i=>this.party[i].hp>0);}",
         "choices(ids=all){return ids.filter(i=>this.party[i].hp>0&&!hv.lethargic(this.party[i]));}")
    edit(act,"if(a.special.barbsAdv&&spendBarbsAdv(a))edge++;",
         "edge=hv.merge(edge,hv.abilityEdge(a,SK[s]===0?0:['Stealth','Tools'].includes(s)?1:-1));if(a.special.barbsAdv&&spendBarbsAdv(a))edge++;")
    edit(act,"if(n<=2&&dist<=500&&this.cast(living,'Dimension Door',{job}))return true;",
         """if(n===2&&dist<=60&&living.length>=2){for(const i of living){const a=this.party[i],pay=a.can('Fly',3);
    if(pay&&hv.focus(a,'Fly')){a.pay('Fly',pay);this.assigned(i,job);return true;}}}
    if(n<=2&&dist<=500&&this.cast(living,'Dimension Door',{job}))return true;""")
    edit(combat,"initiatives.set(i,roll+p.stat[1]+alert+special+graceful+aura+gift+",
         "initiatives.set(i,roll+p.stat[1]+alert+special+graceful+aura+gift+hv.initiative(day.party[i],rng)+")
    edit(combat,"const a=day.party[index],p=a.p;a.deathSave(day.rd[index]);","const a=day.party[index];let p=a.p;a.deathSave(day.rd[index]);")
    edit(combat,"if(o.onTurn?.(day,index,r,foes))continue;",
         """if(hv.lethargic(a))continue;
      if(p.publication?.helianaFunded&&(a.policy===1||o.urgent||r>1)&&foes.some(e=>e.hp>0&&e.m.type!=='object'))hv.activate(a,day);
      p=a.p;
      if(o.onTurn?.(day,index,r,foes))continue;""")
    edit(combat,"const result=n>=crit?2:natHit(n,bonus,ac)?1:0;","const result=n>=crit?2:natHit(n,bonus-2*hv.fatigue(actor),ac)?1:0;")
    edit(combat,"if(a.storyHaste&&a.hasteStamp!==day.at&&alive[0].hp>(o.until??0))","if((a.storyHaste||hv.extraAttack(a))&&a.hasteStamp!==day.at&&alive[0].hp>(o.until??0))")
    edit(combat,"const e=foes[0], opt={round:1,ally:true,...options};",
         """const opt={round:1,ally:true,...options};
  if(p.publication?.helianaFunded){
    hv.feed(day,i,foes,near,opt,attackRoll,physical,reduceHP);
    foes=foes.filter(e=>e.hp>0);
    if(hv.swift(a)&&a.bonus&&foes.length){
      const can=attackCantrip(day,i,foes,near);
      if(can){a.bonus=false;doAttackCantrip(day,i,foes,near,can,opt.round);foes=foes.filter(e=>e.hp>0);}
    }
    if(!foes.length)return;
  }
  const e=foes[0];""")
    edit(combat,"const a=day.party[i];if(!day.parityActive)return barbsTest(a,d,dc,modifier);",
         "const a=day.party[i];const he=hv.abilityEdge(a,attribute)||ctx.condition==='prone'&&hv.proneEdge(a);if(!day.parityActive)return barbsTest(a,d,dc+2*hv.fatigue(a),modifier,he?1:0);")
    edit(combat,"const face=barbsFace(a,d,parity.saveEdge(a,attribute,ctx));","const face=barbsFace(a,d,hv.merge(parity.saveEdge(a,attribute,ctx),he));")
    edit(combat,"let ac=a.p.ac+(a.shieldRound===day.at?5:0)","let ac=a.p.ac+(hv.food(a,'Umami')?2:0)+(a.shieldRound===day.at?5:0)")
    edit(combat,"if(printed?.bonusDie&&!rod)","if(hv.food(a,'Sour')&&!rod)rider+=d.sum(h,a.special.foodDie)*effect(m,'acid');\n    if(printed?.bonusDie&&!rod)")
    edit(combat,"const pets=day.publicParty?encounterPets(day,o,dice):[];","hv.battle(day,o.ids);const pets=day.publicParty?encounterPets(day,o,dice):[];")
    edit(jobs,"const d=Object.create(Day.prototype),a=new Actor(p,world,0,win,policy);",
         "const d=Object.create(Day.prototype),a=new Actor(p,world,0,win,policy);hv.flavourAtRest(a,id);")
    edit(jobs,"const publishedCase=world.publishedSetting?settingDuty(d,id,c):null;",
         """if(id>=6&&id<=10&&win>=2){hv.activate(a,d);p=a.p;}
  const publishedCase=world.publishedSetting?settingDuty(d,id,c):null;""")
    edit(jobs,"let roll=barbsFace(a,d.r,d.parityActive?expansionSaveEdge(a,index):0);",
         "let roll=barbsFace(a,d.r,hv.merge(d.parityActive?expansionSaveEdge(a,index):0,hv.abilityEdge(a,index)));")
    return files

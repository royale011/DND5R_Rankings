"""Strict shared-channel hooks on the otherwise immutable joint scenario executable."""
from pathlib import Path

THEURGY="Wizard/Theurgy/Arcana Domain/AU"


def patch(files):
    base="tier-adventure-days/trial/"
    actors=base+"actors.mjs";combat=base+"combat.mjs";healing=base+"healing.mjs";barbs=base+"barbs.mjs"
    jobs="tier-adventure-days/field-trial/jobs.mjs"
    files[base+"arcana-vector.mjs"]=Path(__file__).with_suffix(".mjs").read_text("utf8")
    for file in (actors,combat,healing,barbs):
        files[file]="import * as arcanaVector from './arcana-vector.mjs';\n"+files[file]
    files[jobs]="import * as arcanaVector from '../trial/arcana-vector.mjs';\n"+files[jobs]
    def replace(file,src,dest):
        if files[file].count(src)!=1:raise ValueError(("frozen Arcana execution hook",file,src))
        files[file]=files[file].replace(src,dest)
    replace(actors,"this.channel=Math.min(this.tab['Channel Divinity']||0,this.channel+1);",
            "this.channel=arcanaVector.active(this)?this.p.publishedChannel:Math.min(this.tab['Channel Divinity']||0,this.channel+1);")
    replace(actors,"if(this.p.publication?.parity)parityAfterSpell(this,n,payment);",
            "arcanaVector.begin(this,n,payment);if(this.p.publication?.parity)parityAfterSpell(this,n,payment);")
    replace(healing,"export function singleSpellHealing(a,patient,payment,raw,maximumRoll=raw){",
            """export function singleSpellHealing(a,patient,payment,raw,maximumRoll=raw){
  const context=a.sccDay;if(context)arcanaVector.fortify(a,patient,context.rd?.[context.party.indexOf(a)]??context.r);""")
    replace(healing,"a.pay(plan.name,plan.pay);if(plan.ba)a.bonus=false;",
            "a.pay(plan.name,plan.pay);if(plan.ba)a.bonus=false;arcanaVector.fortify(a,plan.patients[0]?.target,dice);")
    replace(combat,"  a.pay(n,pay);const [min,k,die,up,flat,stat,ty,half,count]=s;",
            """  const modifyDC=s[5]!=='auto'?arcanaVector.divine(a,n,Math.min(s[8],foes.length),foes[0].m.cr>=p.level/2,s[5]==='attack'):0;
  a.pay(n,pay);const [min,k,die,up,flat,stat,ty,half,count]=s;""")
    replace(combat,"const currentDC=p.publication?spellDC(a,n,p.dc,","const currentDC=p.publication?spellDC(a,n,p.dc+modifyDC,")
    replace(combat,"const e=foes[z],h=attackRoll(d,p.prime+p.pb,","const e=foes[z],h=attackRoll(d,p.prime+p.pb+modifyDC,")
    replace(combat,"  if(n+e.m.save[attribute]>=dc&&day.canBarb){",
            """  const modCaster=day.party[owner],modify=magic&&spell?arcanaVector.saving(modCaster,e,spell):null;
  if(modify&&magic&&e.m.mr&&!dread&&!opposite&&initialPassed)n=Math.max(n,day.r.die(20));
  dc+=arcanaVector.penalty(modCaster,modify,n,e.m.save[attribute],dc,day.r);
  if(n+e.m.save[attribute]>=dc&&day.canBarb){""")
    replace(combat,"unresolvedAdvantage:!dread&&!opposite&&magic&&e.m.mr&&initialPassed,",
            "unresolvedAdvantage:!modify&&!dread&&!opposite&&magic&&e.m.mr&&initialPassed,")
    replace(combat,"if(!monsterSave(day,e,p.dc,4,true,i)){","if(!monsterSave(day,e,p.dc,4,true,i,'Fear')){")
    replace(barbs,"  const final=f+bonus>=dc&&day.canBarb?sccSuccess(day,",
            """  if(options.vectorSpell){
    const caster=day.party[0],key=options.vectorTarget??'field opponent';
    const state=arcanaVector.saving(caster,key,options.vectorSpell);
    dc+=arcanaVector.penalty(caster,state,f,bonus,dc,day.r);
  }
  const final=f+bonus>=dc&&day.canBarb?sccSuccess(day,""")
    replace(jobs,"p.dc,{urgent:true});","p.dc,{urgent:true,vectorSpell:a.vectorCast?.name});")
    s="barbsFieldSave(d,intSave?scales(t,[0,1,2,4]):scales(t,[1,2,4,7]),p.dc,context)"
    replace(jobs,s,s.replace(",context)",",{...context,vectorSpell:attempt[0]})"))
    replace(jobs,"p.dc,{turnOwner:-1}));}","p.dc,{turnOwner:-1,vectorSpell:'Counterspell'}));}")
    return files

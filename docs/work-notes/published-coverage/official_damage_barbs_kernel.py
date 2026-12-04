"""Audited, opt-in SCC state changes on the sealed official physical dice program."""
from functools import cache
from pathlib import Path
import hashlib
import re
from official_damage_barbs_inputs import ROOT,SCRATCH,OLD_DICE
from extension_damage_kernel import Stream
from dpr.resource_matrix.subclasses.__main__ import fingerprint

@cache
def program():
    matrix=ROOT/"dpr/resource_matrix"
    if fingerprint(matrix.rglob("*.mjs"))!=OLD_DICE:raise ValueError("原官方骰核发生变化")
    source=(matrix/"simulate.mjs").read_text("utf8")
    martial=(matrix/"subclasses/martial_events.mjs").read_text("utf8")
    duna=(matrix/"subclasses/dunamancy_events.mjs").read_text("utf8")
    def change(text,needle,to):
        if text.count(needle)!=1:raise ValueError(("SCC核源锚",needle,text.count(needle)))
        return text.replace(needle,to)
    def fix(a,b):
        nonlocal source
        source=change(source,a,b)
    fix("function sim(job) {","function sim(job) { let sccTrial=0;")
    martial=change(martial,
        "ctx.random()>=saveProbability(rider,ctx.saves[rider.stat],ctx.target??0)) continue;",
        "ctx.random()>=saveProbability(rider,ctx.saves[rider.stat],ctx.target??0) && !ctx.scc?.(rider,ctx.target??0)) continue;")
    martial=change(martial,'ctx.random()<saveProbability({...rider,dc:rider.blindingDC,stat:"cha"},ctx.saves.cha,ctx.target))',
        '(ctx.random()<saveProbability({...rider,dc:rider.blindingDC,stat:"cha"},ctx.saves.cha,ctx.target)||ctx.scc?.({...rider,dc:rider.blindingDC,stat:"cha"},ctx.target??0)))')
    duna=change(duna,"dmg,marked,markedTurn})","dmg,marked,markedTurn,scc})")
    duna=change(duna,"Boolean(event.spell && (marked[t]||markedTurn?.[t])));",
                   "Boolean(event.spell && (marked[t]||markedTurn?.[t])))||Boolean(scc?.(event,t));")
    duna=change(duna,"state.voidPosition[t]=check>=e.dc?1:0;",
                   'state.voidPosition[t]=check>=e.dc&&!scc?.({...e,stat:"str",sccBonus:e.escapeMod},t)?1:0;')
    fix("let turnIndex=0,previousTotal=0,clockRound=-1,warpExpiry;","""let turnIndex=0,previousTotal=0,clockRound=-1,warpExpiry;
    const sccStock=[-1,-1,-1,-1],sccUsed=[-1,-1,-1,-1];let sccGift=false,sccSeed=(input.seed^job.salt^Math.imul(++sccTrial,0x9e3779b1))>>>0;
    function sccRandom(){sccSeed=(sccSeed+0x9e3779b9)>>>0;let x=sccSeed;x=Math.imul(x^(x>>>16),0x21f0aaad);x=Math.imul(x^(x>>>15),0x735a2d97);return ((x^(x>>>15))>>>0)/4294967296;}
    function sccOnSuccess(profile,rule,t){
      if(!profile || !rule.stat || !Number.isFinite(rule.dc) || dmg[t]+prior[t]>=hp ||
         rule.teamAutoFailMask&(1<<t) || rule.sccAutomatic)return false;
      for(let j=0;j<4;j++){
        if(!(profile.mask&(1<<j)) || sccUsed[j]===clockRound)continue;
        if(sccStock[j]<0)sccStock[j]=profile.stock[j]||0;
        if(!sccStock[j])continue;
        sccUsed[j]=clockRound;sccStock[j]--;sccGift=true;
        const die=t===0?(rule.savePenaltyDie||0):0;
        let weighted=0,total=0;
        for(let q=1;q<=Math.max(1,die);q++){
          const modifier=rule.sccBonus??saves[rule.stat];
          const base=failProb(rule.dc,modifier-(die?q:0));
          const original=saveProbability({...rule,savePenaltyDie:0},modifier-(die?q:0),t);
          weighted+=(1-original)*base;total+=1-original;
        }
        const changed=sccRandom()<(total?weighted/total:0);
        if(changed && job.sccNamedLR && lr>0){lr--;return false;}
        return changed;
      }
      return false;
    }""")
    fix("if(e.newOwnerTurn){first=true;","if(e.newOwnerTurn){if(e.simulacrumActor)sccUsed[1]=-1;else if(!isDeployed(e))sccUsed[0]=-1;first=true;")
    fix("const supplied=!e.noAdv && Boolean(flash ||",
        "const sccNext=sccGift&&!isDeployed(e);if(sccNext)sccGift=false;const supplied=!e.noAdv && Boolean(sccNext || flash ||")
    fix('const fail=e.kind==="auto"||Boolean(e.teamAutoFailMask & (1<<t))||random()<chance;',
        'const baseFail=e.kind==="auto"||Boolean(e.teamAutoFailMask & (1<<t))||random()<chance;const fail=baseFail||sccOnSuccess(e.scc,e,t);')
    fix("                amount+=attackRiders(e,riderContext);\n","                if(e.scc)riderContext.scc=(rule,t)=>sccOnSuccess(e.scc,rule,t);amount+=attackRiders(e,riderContext);\n")
    fix('if(random()>=(covered?1-(1-p)**2:p))burning=null;',
        'if(random()>=(covered?1-(1-p)**2:p)&&!sccOnSuccess(burning.sccBurn,{dc:burning.burnDC,stat:"con",saveDisadv:covered},0))burning=null;')
    fix('random()<saveProbability(l,saves[l.stat],t)?v:', 'random()<saveProbability(l,saves[l.stat],t)||sccOnSuccess(e.scc,l,t)?v:')
    fix("prone=e.teamToppleAutoFail || e.topple===true || random()<(e.teamToppleDisadv?1-(1-chance)**2:chance);",
        'prone=e.teamToppleAutoFail || e.topple===true || random()<(e.teamToppleDisadv?1-(1-chance)**2:chance)||sccOnSuccess(e.scc,{dc:e.topple,stat:e.toppleStat||"con",saveDisadv:e.teamToppleDisadv},0);')
    fix('stunned=random()<(e.teamRiderSaveDisadv?1-(1-p)**2:p);',
        'stunned=random()<(e.teamRiderSaveDisadv?1-(1-p)**2:p)||sccOnSuccess(e.scc,{dc:e.stun,stat:"con",saveDisadv:e.teamRiderSaveDisadv},0);')
    fix("if(random()<saveProbability(e,saves.wis,t))warpExpiry[t]=clockRound+1;",
        "if(random()<saveProbability(e,saves.wis,t)||sccOnSuccess(e.scc,{...e,stat:'wis'},t))warpExpiry[t]=clockRound+1;")
    fix("dunamancy(e,state,{random,pool:distribution,saveProbability,saves,hp,count,dmg,marked,markedTurn});",
        "dunamancy(e,state,{random,pool:distribution,saveProbability,saves,hp,count,dmg,marked,markedTurn,scc:(rule,t)=>sccOnSuccess(e.scc,rule,t)});")
    fix("boon=castOrb(e,{ac,count,boon,random,dmg,shiningTarget,teamWindow});continue;",
        "const orbGift=sccGift&&!isDeployed(e);if(orbGift)sccGift=false;boon=castOrb(orbGift?{...e,teamAttackAdvMask:(e.teamAttackAdvMask||0)|1}:e,{ac,count,boon,random,dmg,shiningTarget,teamWindow});continue;")
    fix("&& !e.dunamancy && !e.ifHit","&& !e.dunamancy && !e.scc && !e.sccBurn && !e.ifHit")
    local={"./subclasses/martial_events.mjs":"./martial.mjs","./subclasses/dunamancy_events.mjs":"./dunamancy.mjs"}
    source=re.sub(r'from "(\./[^"]+)"',lambda m:'from "'+local.get(m[1],(matrix/m[1]).resolve().as_uri())+'"',source)
    code=hashlib.sha256((source+"\0"+martial+"\0"+duna).encode()).hexdigest()
    path=SCRATCH/("kernel-"+code[:16]);path.mkdir(parents=True,exist_ok=True)
    for name,body in (("simulate.mjs",source),("martial.mjs",martial),("dunamancy.mjs",duna)):
        f=path/name
        if not f.exists():f.write_text(body,"utf8")
    return path/"simulate.mjs",code

if __name__=="__main__":print(program(),flush=True)

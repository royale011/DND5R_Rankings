"""A sparse, exact controlled-panel overlay for legal joint advantage and skill dice."""
import argparse
from collections import defaultdict,Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
from pathlib import Path
from statistics import mean
import sys
from library import HERE,TMP,CORE,read,write
from prepare import readzip,writezip
from parity_inputs import GROUPS,subjects

WORK=TMP/"parity/joint-skill-coverage"
SOURCES=frozenset(("addToActionCheck","addToFailedCheck","oneAllyOrSelfD20Die"))

def enrolled(deck="abilities"):
    import legacy_checks as lc
    from parity_probe_cards import install
    from parity_probe_rules import rules
    from parity_joint_skills import advantage_sources
    install()
    from book_parents import register
    register()
    registry=subjects("shelves")
    # Verify each non-core chassis against the declared option categories.
    byclass=set()
    for s in registry.values():
        if s.cls in CORE or not s.base or s.group in ("同书本职配对对照","旧中文档案对照"):continue
        relevant=False
        for l in {min(3,s.limit),s.limit}:
            for _,a in lc.counterfactual(s.key,l,False):
                if any(x["task"] in SOURCES for x in rules(a)):relevant=True;break
        if relevant:byclass.add(s.cls)
    out={};rows=[]
    for lv in range(1,21):
        keys=defaultdict(list)
        for group in GROUPS:
            file=TMP/("final-"+group)/f"level-{lv}.json.gz"
            family=readzip(file)["families"]
            for k in family:
                who=k.removesuffix(" [关联出版物]")
                if who not in registry:continue
                cls=registry[who].cls
                if (deck=="captain" and cls=="Captain" and 3<=lv<=10 or
                    deck=="pugilist" and cls=="Pugilist" and lv>=14 or deck=="abilities" and cls in byclass):keys[k].append(group)
        trial={}
        for key,groups in sorted(keys.items()):
            ident=key.removesuffix(" [关联出版物]");related=key!=ident
            if deck in ("captain","pugilist"):
                trial[key]={"groups":groups,"axes":list(range(11))}
                cls,label=("Captain","Valiant 未熟练豁免常驻半熟练") if deck=="captain" else ("Pugilist","Unbreakable 力敏体优势失败后用1 Moxie重投一颗D20")
                rows.append((key,cls,lv," | ".join(groups),"",label))
                continue
            allowed=set();actions=set();valid=False
            for wt,base in lc.counterfactual(ident,lv,related):
                for stock in lc.PRIMARY:
                    card=replace(base,window=lc.WINDOWS[-1],stock=stock)
                    gifts=[r for r in rules(card) if r["task"] in SOURCES]
                    if not gifts:continue
                    spells=advantage_sources(card,True)
                    if not spells:continue
                    valid=True;allowed.update(r[0] for r in spells);actions.update(r["feature"] for r in gifts)
            if valid:
                cls=registry[ident].cls
                trial[key]={"groups":groups,"axes":[6,7] if cls=="Psion" else list(range(11))}
                rows.append((key,cls,lv," | ".join(groups)," | ".join(sorted(allowed))," | ".join(sorted(actions))))
        out[str(lv)]=trial
    directory=WORK if deck=="abilities" else WORK/deck
    directory.mkdir(exist_ok=True,parents=True);writezip(directory/"plan.json.gz",out)
    report="parity-joint-skill-scope.csv" if deck=="abilities" else f"parity-{deck}-save-scope.csv"
    write(report,["身份","本职","等级","实际来源组","可获得优势","独立加值途径"],rows)
    print("option-bearing classes",sorted(byclass),len(rows),"selected level rows",flush=True)

def runlevel(args):
    import legacy_checks as lc
    from parity_probe_cards import install
    import parity_joint_skills as joint
    from trial import PANEL,adjust
    from book_parents import register
    install();register();lc.cache_subclass()
    lv,regime=args[:2];deck=args[2] if len(args)>2 else "abilities"
    if regime=="old":
        joint.advantage_sources=lambda *args,**kwargs:()
        joint.passive_save_bonus=lambda *args,**kwargs:0
        if deck=="pugilist":
            joint.paid_save_reroll=lambda single,initial,limited:1-(1-initial)**2 if limited else initial
    directory=WORK if deck=="abilities" else WORK/deck
    plan=readzip(directory/"plan.json.gz")[str(lv)];results={}
    for k,request in plan.items():
        origin=k.removesuffix(" [关联出版物]");linked=origin!=k;axes=request["axes"]
        values={j:[0.,0.,0.,0.] for j in axes};cache={}
        for weight,base in lc.counterfactual(origin,lv,linked):
            for window in lc.WINDOWS:
                c=replace(base,window=window)
                for stock,freq in zip(lc.PRIMARY,lc.weights(c.t)):
                    gc=replace(c,stock=stock);mass=weight/len(lc.WINDOWS)*float(freq)
                    sig=lc.signature_panel(gc)
                    if sig not in cache:
                        cache[sig]={j:[float(r.p) for r in adjust(gc,j,PANEL[j](gc))] for j in axes}
                    for j in axes:
                        for x,v in enumerate(cache[sig][j]):values[j][x]+=mass*v
        results[k]=values
    writezip(directory/regime/f"level-{lv}.json.gz",results);return len(results)

def run(args):
    # Old/new use distinct processes because each card/method caches the checked
    # functional routes. This also leaves the running production workers intact.
    with ProcessPoolExecutor(max_workers=args.jobs,max_tasks_per_child=1) as pool:
        total=sum(pool.map(runlevel,[(lv,regime,deck) for deck in args.decks for lv in args.levels for regime in ("old","new")]))
    print(total,"old/new identity-level panels",flush=True)

def publish():
    import legacy_checks as lc
    from panels import AXES
    patch={g:{} for g in GROUPS};rows=[];baseline=Counter()
    sources=[(directory,level,plan) for directory in (WORK,WORK/"captain",WORK/"pugilist") for level,plan in readzip(directory/"plan.json.gz").items() if plan]
    for directory,level,plan in sources:
        lv=int(level);old=readzip(directory/"old"/f"level-{lv}.json.gz");new=readzip(directory/"new"/f"level-{lv}.json.gz")
        assert set(old)==set(plan)==set(new)
        for key,rec in plan.items():
            for group in rec["groups"]:
                patch[group].setdefault(level,{})
                for j in rec["axes"]:
                    for ix,(a,b) in enumerate(zip(old[key][str(j)],new[key][str(j)],strict=True)):
                        if b<a-1e-10 and directory.name!="pugilist":raise ValueError(("lost a legal alternative",key,lv,j,ix,a,b))
                        if b>a+1e-10 and directory.name=="pugilist":raise ValueError(("single reroll cannot outperform the upper bound",key,lv,j,ix,a,b))
                        if abs(a-b)<1e-10:continue
                        patch[group][level].setdefault(key,{}).setdefault(str(j),{})[str(ix)]=b
                        rows.append((group,key,lv,j,AXES[j],ix,a,b,b-a))
                baseline[group]+=1
    writezip(HERE/"parity-joint-skill-panel.json.gz",patch)
    write("parity-joint-skill-cells.csv.gz",["来源组","身份","等级","axis","分项","case","旧绝对达成率","新绝对达成率","增量"],rows)
    write("parity-joint-skill-adoption.csv.gz",["来源组","身份","等级","分项","题目","修正后本席完成率"],
          ((g,k,lv,label,"ABCD"[j],b) for g,k,lv,axis,label,j,a,b,delta in rows))
    print(len(rows),"affected groups/identities/levels/axis/cases",dict(baseline),flush=True)

def controls():
    import legacy_checks as lc
    from parity_probe_cards import install
    from parity_joint_skills import documents,advantage_sources,passive_save_bonus,paid_save_reroll
    from casting_book import base_subject
    from mechanics import skill,adv,check
    from panels import recon_panel
    from check_sequence import rescued_checks
    install();registry=base_subject("Psion")
    base=next(c for _,c in lc.counterfactual(registry.key,17,False) if c.mode=="控场")
    ready=replace(base,window=lc.WINDOWS[1]);rush=replace(base,window=lc.WINDOWS[0])
    mod=ready.mod("Perception","wis");dc=19;sides=12
    own=check(dc,mod)
    both=sum(adv(check(dc,mod+d)) for d in range(1,sides+1))/sides
    oracle=F(sum(max(a,b)+mod+c>=dc for a,b,c in product(range(1,21),range(1,21),range(1,sides+1))),400*sides)
    only_die=sum(check(dc,mod+n) for n in range(1,sides+1))/sides
    probes=[
      ("17级控场灵能者；冷启Search",recon_panel(rush)[0].p,only_die),
      ("足时Search，预见术与合法训法同判",recon_panel(ready)[0].p,both),
      ("联合分布与两颗D20和一颗d12穷举相符",both,oracle),
      ("只有优势，保留原优势分布",documents(dc,mod,1,sides,0,3),adv(own)),
      ("只有一枚能量骰且没有优势",documents(dc,mod,1,sides,1,0),rescued_checks(dc,mod,1,1,sides,1)),
      ("0能量与无优势，三份都普通",documents(dc,mod,1,sides,0,0),own),
      ("一次1小时强化只覆盖三份中的一份",documents(dc,mod,1,sides,0,1),(adv(own)+2*own)/3),
      ("已预付的8小时优势覆盖三份；三枚已备能量骰分别宣告",documents(dc,mod,1,sides,3,3),both),
      ("八小时优势但只剩一枚骰，不可套三次",documents(dc,mod,1,sides,1,3)<documents(dc,mod,1,sides,3,3),True),
      ("突发现场不提供配套优势咒",advantage_sources(rush,False),()),
      ("三份文书每份有准备，65分钟间隔超出一次强化",dict((s,n) for s,n,_ in advantage_sources(rush,True,documents=True)).get('Enhance Ability'),1),
    ]
    def captain(lv):return next(iter(lc.counterfactual(base_subject('Captain').key,lv,False)))[1]
    for lv,dc,p in ((1,12,F(9,20)),(3,12,F(1,2)),(9,15,F(2,5))):
        c=captain(lv)
        probes.append((f"Captain{lv}级未熟练敏捷豁免",check(dc,c.save_mod('dex')),p))
        probes.append((f"Captain{lv}级已熟练体质豁免不叠半熟练",passive_save_bonus(c,'con'),0))
    probes.extend([
        ("Unbreakable有优势失败再付一份Moxie滚一颗D20",paid_save_reroll(F(1,2),F(3,4),True),F(7,8)),
        ("宽读重投整次有优势豁免",1-(1-F(3,4))**2,F(15,16)),
        ("未付Moxie保留第一次两颗",paid_save_reroll(F(1,2),F(3,4),False),F(3,4)),
        ("无初始优势的心智豁免可付一份重投",paid_save_reroll(F(1,2),F(1,2),True),F(3,4))])
    for name,a,b in probes:
        if a!=b:raise ValueError((name,a,b))
    write("parity-joint-skill-checks.csv",["正反例","实际精确值","期望值"],[(n,str(a),str(b)) for n,a,b in probes]);print(len(probes),"exact controls",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("op",choices=("plan","run","export","check"));p.add_argument("--jobs",type=int,default=5)
    p.add_argument("--levels",type=int,nargs="+",default=list(range(1,21)))
    p.add_argument("--decks",nargs="+",choices=("abilities","captain","pugilist"),default=["abilities","captain","pugilist"]);a=p.parse_args()
    {"plan":lambda:[enrolled(d) for d in a.decks],"run":lambda:run(a),"export":publish,"check":controls}[a.op]()

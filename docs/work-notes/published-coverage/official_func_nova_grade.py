"""Re-score the Holy Nova counterfactual with native damage and all 13 replacement candidates."""
from collections import defaultdict
from functools import cache
from itertools import product
from statistics import mean
import json
from official_func_summary import (HERE,CACHE,FIELD,CLASSES,SUBJECTS,CASES,CARDS,AXES,LANES,DAMAGE,EXPEND,
                                 measured,levels,rank,read,rows,ref_damage,guard_margin,functions,project,damage_weights,export)
from official_func_nova_ablation import KEYS
from official_func_grave import apply
from official_paid_nova_values import endpoint,records as paid_records,guards as paid_guards
from official_paid_apply import share as paid_share
from official_paid_choices import SHARES
from official_paid_run import SUFFIX

def run(ready_only=False):
    rev=(CACHE/"revision.txt").read_text().strip();primary=CACHE/"revisions"/rev
    without=CACHE/"nova-ablation"/rev;peers=CACHE/"nova-peer-ablation"/rev
    trace=CACHE/json.loads((CACHE/"nova-usage.json").read_text("utf8"))["folder"]
    assert (peers/"run.json").is_file() and (trace/"run.json").is_file()
    supports=json.loads((peers/"eligibility.json").read_text("utf8"))
    focal=KEYS[1:];required=set(focal)|set(CLASSES)|{"Ref"}
    paidroot=endpoint()
    whole=HERE/("official-totals-ready.csv" if ready_only else "official-totals.csv")
    scores={(r["身份"],int(r["Tier"])):r for r in rows(whole) if r["身份"] in focal}
    tiers=tuple(t for t in range(1,5) if all((k,t) in scores for k in focal))
    if not ready_only:assert len(tiers)==4
    nv={(r["身份"],int(r["Tier"])):r for r in rows(HERE/"nova-impact.csv")}
    from official_func_damage_inputs import load as signed_damage
    exact_pct,signed=signed_damage(raw_percentages=True)
    baseline={k:tuple(float(x)/100 for x in v) for k,v in exact_pct.items() if k[0] in required}
    no_dmg=dict(baseline)
    exact=HERE/"dpr-nova-off-levels.csv.gz"
    if not ready_only and not exact.exists():raise FileNotFoundError("需要本职与点名子职 N/own 的逐级撤术实测，或经验证全等的同格式记录")
    compared=set()
    formal={}
    if exact.exists():
        for r in rows(exact):
            k=r["身份"],int(r["等级"]),r["分项"]
            if k in baseline:formal[k]=(float(r["N可归因%"])/100,float(r["own可归因%"])/100)
    from official_func_nova_terms import confirmed
    independent=confirmed(exact_pct,signed,formal)
    evidence={**formal,**independent} if ready_only else formal
    compared.update(evidence);no_dmg.update(evidence)
    if ready_only:
        tiers=tuple(t for t in tiers if all((k,l,n) in compared for k in focal for l in levels(t) for n in DAMAGE))
        if not tiers:return ()
    # Tier-1 characters have no fourth-level slot or free Holy Nova feature;
    # neither their normal attack nor the class-funded reference can change.
    from dpr.resource_matrix.model import knows
    from dpr.resource_matrix.subclasses.simulacrum_copy import known as copy_knows
    from dpr.resource_matrix.subclasses.measure import options as dpr_options
    for cls in CLASSES:
        for t in tiers:
            for lv in levels(t):
                # Base and copy, all actual fixed investment menus. A
                # prospective Wish/boon/item pick is not a registered N
                # candidate. Extra or teammate gear cannot enter normal N.
                legal=(lv>=7 and (knows(cls,lv,"Holy Nova") or
                       any(copy_knows(cls,None,lv,option,"Holy Nova") for option in dpr_options(cls,lv,None))))
                if not legal:compared.update((cls,lv,n) for n in DAMAGE)
    assert all((k,lv,n) in compared for k in focal for t in tiers for lv in levels(t) for n in DAMAGE)
    qual=defaultdict(set);ctl={}
    for r in rows(HERE/"official-gate-inputs.csv.gz"):
        k=r["身份"];l=int(r["等级"])
        if k in focal:qual[k,l].update(s for s in r["复测前具名见证"].split(" / ") if s)
    # The four operators' source and the second-best independent base class
    # can both change when the spell disappears.
    ward={}
    for p in (peers/"ward-levels.csv.gz",trace/"ward-levels.csv.gz"):
        for r in rows(p):
            if r["保留主动作和专注"]=="1":
                ward[r["身份"],int(r["等级"]),r["危险"],r["站位"],r["火力"]]=float(r["独立护持交付"])
    ward.update({("Bard@fixed",*k[1:]):v for k,v in list(ward.items()) if k[0]=="Bard"})
    if paidroot:
        for (k,l,locked,*scene),v in paid_guards(paidroot)[1].items():
            if k in SHARES and locked:
                w=paid_share(k,paidroot);ix=k,l,*scene
                ward[ix]=(1-w)*ward[ix]+w*v[1]
    fixed={int(r["Tier"]):tuple(float(r[c]) for c in ("净增中心pp","档序中心","每pp斜率")) for r in rows(FIELD/"conversion.csv")}
    data={};days={};fixed_bard={}
    for l in (v for t in tiers for v in levels(t)):
        actual=measured(primary,"field",l,with_purchases=False)
        def fill_field(doc,keys):
            for k,_,i,c,lock,p,x,y in doc["data"]:
                if k in keys:data[k,l,i,c,lock]=(x,y)
        fill_field(actual,required)
        fill_field(apply(read(without/"field"/f"level-{l}.json.gz"),without,l),KEYS)
        if supports[str(l)]["field"]:
            fill_field(read(peers/"field"/f"level-{l}.json.gz"),supports[str(l)]["field"])
        fixed_bard.update({(lv,i,c,lock):v for (k,lv,i,c,lock),v in data.items() if k=="Bard" and lv==l})
        if paidroot:
            for ix,r in paid_records(paidroot,"off","field",l).items():
                kid,lv,i,c,lock=ix;k=kid.removesuffix(SUFFIX)
                if not kid.endswith(SUFFIX) or k not in SHARES:continue
                w=paid_share(k,paidroot);oldv=data[k,lv,i,c,lock]
                data[k,lv,i,c,lock]=tuple((1-w)*x+w*y for x,y in zip(oldv,r[6:8]))
        for run in ("measured","repeat"):
            def unpack(doc):
                return {(r["key"],r["day"],r["shell"]):r for r in doc["rows"] if r["day"]<20}
            original=unpack(measured(primary,run,l,with_purchases=False));tab=dict(original)
            from official_guardians_apply import apply as ongoing
            replacement=unpack(ongoing(read(without/run/f"level-{l}.json.gz"),run,l,"off"))
            tab.update({p:r for p,r in replacement.items() if p[0] in KEYS})
            if supports[str(l)]["days"]:
                extra=unpack(read(peers/run/f"level-{l}.json.gz"))
                tab.update({p:r for p,r in extra.items() if p[0] in supports[str(l)]["days"]})
            if paidroot:
                for (kid,d,s),other in paid_records(paidroot,"off",run,l).items():
                    k=kid.removesuffix(SUFFIX);ix=k,d,s
                    if kid.endswith(SUFFIX) and k in SHARES and ix in tab:
                        oldr=tab[ix];w=paid_share(k,paidroot)
                        tab[ix]={**oldr,"means":[(1-w)*a+w*b for a,b in zip(oldr["means"][:13],other["means"][:13])]}
            for (k,d,s),r in tab.items():
                if k not in required:continue
                ref=tab["Ref",d,s];rec=days.setdefault((k,l,d,s),[0.]*4)
                for j,col in enumerate((0,3,4,5)):rec[j]+=50*(r["means"][col]-ref["means"][col])
    _,_,features=__import__('official_func_summary').controlled(set(SUBJECTS),tiers)
    for k in focal:
        cls=SUBJECTS[k]
        for t in tiers:
            for l in levels(t):
                before=qual[k,l]
                for n in ("第二个独立岗位","守闸兼任","常态伤害",*AXES[2:4]):before.discard(n)
                physical=[];upper=[]
                for n,lane in zip(DAMAGE,LANES):
                    fixed_floor=max(ref_damage(l,lane),no_dmg['Bard',l,n][0])
                    all_peers=[no_dmg[o,l,n][0] for o in CLASSES if o!=cls]
                    known_peers=[no_dmg[o,l,n][0] if (o,l,n) in compared else 0. for o in CLASSES if o!=cls]
                    x=no_dmg[k,l,n][0]
                    physical.append(100*(x-max(fixed_floor,sorted(all_peers,reverse=True)[1])))
                    upper.append(100*(x-max(fixed_floor,sorted(known_peers,reverse=True)[1])))
                low_ok=sorted(physical,reverse=True)[1]>=10;high_ok=sorted(upper,reverse=True)[1]>=10
                assert low_ok==high_ok,("需补同阶DPR备选的撤术对照",k,l)
                if low_ok:before.add("常态伤害")
                else:before.discard("同回合双重见证")
                shield=[]
                for case in product(("箭阵","光耀"),("集中","分散"),("齐射","集火")):
                    x=ward[k,l,*case];alt=sorted((ward[o,l,*case] for o in CLASSES if o!=cls),reverse=True)[1]
                    shield.append(100*(x-max(ward["Ref",l,*case],ward["Bard@fixed",l,*case],alt)))
                if guard_margin(shield)>=10:before.add("守闸兼任")
                dual=[];cc=[]
                for d in range(5*t-5,5*t):
                    if "双岗" in CARDS[d]["tags"]:
                        parts=[]
                        for s in range(2):
                            _,j1,j2,both=days[k,l,d,s];x=days[k,l,d,s][0]
                            alt=sorted((days[o,l,d,s][0] for o in CLASSES if o!=cls),reverse=True)[1]
                            parts.append(x-alt if x>=25 and min(j1,j2,both)>1.e-8 else 0.)
                        dual.append(min(parts))
                    if "控反" in CARDS[d]["tags"]:cc.append(days[k,l,d,1][0])
                if sorted(dual,reverse=True)[1]>=10:before.add("第二个独立岗位")
                ctl[k,l]=min(cc)>0 and mean(cc)>=10
                for a in AXES[2:4]:
                    margins=[]
                    for c in "ABCD":
                        x,b,h=features(k,l,a,c)
                        alt=sorted((features(o,l,a,c)[0] for o in CLASSES if o!=cls),reverse=True)[1]
                        margins.append(100*(x-max(b,h,alt)))
                    if ctl[k,l] and sorted(margins,reverse=True)[1]>=20:before.add(a)
    prior_tiers=rank.TIERS;rank.TIERS=tiers
    try:cap=rank.retest(data,qualifying_levels=qual,control_days=ctl,subjects={k:SUBJECTS[k] for k in focal},fixed_bard=fixed_bard)
    finally:rank.TIERS=prior_tiers
    result=[]
    for k in focal:
        for t in tiers:
            one=damage_weights(k,t,baseline);two=damage_weights(k,t,no_dmg);dm=mean(one)-mean(two)
            n=nv[k,t];fx=float(n["功能九成均效pp"]);r=scores[k,t]
            score=float(r["两队平均pp"])-fx-dm
            _,without_score,g=project(score,fixed[t],cap[k,t][0])
            result.append([k,t,n["五日曾施法百分比"],n["十七岗位曾施法加权百分比"],fx,dm,fx+dm,r["资格上限"],cap[k,t][0],
                 r["综合定档分"],r["档位"],without_score,g,r["档位"]!=g," / ".join(cap[k,t][1])])
    columns=("身份 Tier 五日实际采用% 岗位实际采用% 功能净贡献pp 伤害净贡献pp 全评净贡献pp "
             "常规资格上限 关闭新星资格上限 有新星分 有新星档 关闭新星还原备法分 关闭新星档 单独新星是否改变字母 关闭新星仍成立的高档见证").split()
    if ready_only:export("nova-grade-impact-ready.csv",columns,result)
    # Other subclasses never enter these five operators' base-class replacement seats.
    all_focal={(k,lv,n) for k in focal for lv in range(1,21) for n in DAMAGE}
    if not ready_only or len(result)==len(focal)*4 and all_focal<=evidence.keys():
        export("nova-grade-impact.csv",columns,result)
    print(len(result),"个单机制整档对照",flush=True)
    return tiers
if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--ready",action="store_true");run(p.parse_args().ready)

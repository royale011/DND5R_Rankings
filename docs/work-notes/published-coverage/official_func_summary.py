"""Join independently rolled official days, field duties and controlled tasks."""
import argparse,csv,gzip,hashlib,json,sys
from collections import Counter,defaultdict
from functools import cache
from itertools import product
from pathlib import Path
from statistics import mean
from official_func_controls import HERE,NOTES,ROOT,export

FIELD=NOTES/"tier-adventure-days/field-trial"
sys.path.insert(0,str(FIELD))
import rank
from calculate import CARDS,CLASSES,SUBJECTS,TIER_LEVELS,tier,GRADES,project
from missions import AXES,CASES,WEIGHTS,OLD,WARD,INIT,SAVE,CRITICAL,SEAL,RELAY,DAMAGE,EXPEND,ref_damage,duties,guard_margin,functions
from shared import rows
from reference import FIELDS,LANES as OPPORTUNITIES
from dpr.resource_matrix.model import CN,LANES

CACHE=ROOT/"tmp/published-coverage/official"
HISTORY=NOTES/"overall-score-trial";DAYS=FIELD.parent/"trial"
SORROW="Fighter/Sorrow Knight/DnDBeyondDrops"
RETIRE="Warlock/The Celestial/XGE"
ALL=("Ref",*SUBJECTS)
CONTROL_WITNESSES={}
assert len(ALL)==len(set(ALL)) and SORROW in ALL and RETIRE not in ALL
def levels(t):
    first,last=TIER_LEVELS[t-1];return range(first,last+1)
def read(path):return json.loads(gzip.decompress(path.read_bytes()))
@cache
def school_overlay():
    path=CACHE/"dunamancy.json"
    if not path.exists():return (),None
    meta=json.loads(path.read_text("utf8"));assert meta["primary"]==(CACHE/"revision.txt").read_text().strip()
    return tuple(meta["keys"]),CACHE/"schools"/meta["revision"]
def measured(revision,folder,lv,*,with_purchases=True):
    name=f"level-{lv}.json.gz";doc=read(revision/folder/name)
    if folder=="field":
        from official_func_grave import apply
        doc=apply(doc,CACHE,lv)
    keys,overlay=school_overlay()
    if overlay is None:
        from official_policy_apply import apply as spell_plan
        from official_paid_apply import apply as paid
        if folder!="field":doc=spell_plan(doc,folder,lv)
        return paid(doc,folder,lv) if with_purchases else doc
    extra=read(overlay/folder/name)
    if folder=="field":
        assert (doc["n"],doc["seeds"])==(extra["n"],extra["seeds"])
        source={tuple(r[:5]):r for r in extra["data"]}
        for i,r in enumerate(doc["data"]):
            if r[0] in keys:doc["data"][i]=source[tuple(r[:5])]
            elif r[0] in ("Ref","Wizard","Bard"):assert r==source[tuple(r[:5])],(folder,lv,r[:5])
    else:
        assert (doc["n"],doc["seed"])==(extra["n"],extra["seed"])
        source={(r["key"],r["day"],r["shell"]):r for r in extra["rows"]}
        for i,r in enumerate(doc["rows"]):
            ix=r["key"],r["day"],r["shell"]
            if r["key"] in keys:doc["rows"][i]=source[ix]
            if r["key"] in ("Ref","Wizard","Bard"):
                assert r["gain"]==source[ix]["gain"] and r["means"]==source[ix]["means"],(folder,lv,ix)
    if folder!="field":
        from official_policy_apply import apply as spell_plan
        doc=spell_plan(doc,folder,lv)
    from official_paid_apply import apply as paid
    return paid(doc,folder,lv) if with_purchases else doc

def days_and_fields(revision,tiers):
    day={};raw_field={};tickets=[];field_receipts=[]
    for lv in [l for t in tiers for l in levels(t)]:
        main=measured(revision,"measured",lv);rep=measured(revision,"repeat",lv)
        assert main["seed"]==870251 and rep["seed"]==1208749 and main["n"]==rep["n"]==2048
        assert main["screen"]==rep["screen"]==160
        first={(r["key"],r["day"],r["shell"]):r for r in main["rows"]}
        second={(r["key"],r["day"],r["shell"]):r for r in rep["rows"]}
        assert set(first)==set(second)
        for (k,d,s),r in first.items():
            b=second[k,d,s];ref=first["Ref",d,s];peer=second["Ref",d,s]
            assert r["policy"]==b["policy"]
            if k=="Ref":continue
            a0,a1=(100*r["gain"],100*b["gain"])
            assert abs(r["gain"]-r["means"][0]+ref["means"][0])<1e-8
            vals=tuple(50*(r["means"][j]+b["means"][j]-ref["means"][j]-peer["means"][j]) for j in (0,3,4,5))
            day[k,lv,d,s]=vals
            tickets.append([k,lv,tier(lv),d,["混合队","同阶诗人队"][s],"中心" if d<20 else "留出",r["policy"],a0,a1,*vals,
                            r.get("spellPlan","original"),r.get("paidShare",0),r.get("paidPolicy","")])
        doc=measured(revision,"field",lv)
        assert doc["n"]==2048 and doc["screen"]==128 and doc["seeds"]==[1512201,8804107]
        for who,l,axis,case,lock,policy,x,y in doc["data"]:
            assert l==lv and 0<=min(x,y)<=max(x,y)<=1
            loc=(who,l,axis,case,lock);assert loc not in raw_field
            raw_field[loc]=(x,y)
            field_receipts.append([who,l,tier(l),axis,FIELDS[axis][0],case,lock,policy,x,y])
    assert len(raw_field)==len(ALL)*46*sum(len(levels(t)) for t in tiers)
    return day,raw_field,tickets,field_receipts

def controlled(need,tiers):
    import official_paid_apply as paid
    from official_paid_control_values import load as paid_tables,modify_tables,civil_rows
    root=paid.ready()
    old=rank.previous_parts();states={}
    for k in SUBJECTS:
        source="Fighter" if k==SORROW else k
        for t in tiers:
            # The previous edition's 50% day and all damage are replaced
            # elsewhere. Ward and alarm are rebuilt from individual cells.
            for g,v in old[source,t].items():
                if g not in ("伤害","护持","先攻与豁免"):
                    states[k,t,g]=[.5*x for x in v]
    details={}
    for name in ("official-ward.csv.gz","official-alarms.csv.gz","official-recovery.csv.gz"):
        if not (HERE/name).exists():raise FileNotFoundError(HERE/name)
    wards={};alarms={};extra={}
    for r in rows(HERE/"official-ward.csv.gz"):
        if int(r["Tier"]) not in tiers:continue
        v=r["身份"],int(r["等级"]),int(r["保留主动作和专注"]),r["危险"],r["站位"],r["火力"]
        wards[v]=(float(r["综合任务达成"]),float(r["独立护持交付"]))
    for r in rows(HERE/"official-alarms.csv.gz"):
        if int(r["Tier"]) in tiers:
            alarms[(r["身份"],int(r["等级"]),r["任务"],r["站位"],int(r["保留主动作和专注"]))]=float(r["指定目标全部达成"])
    schools,overlay=school_overlay()
    if overlay:
        for r in rows(overlay/"alarm-levels.csv.gz"):
            if r["身份"] in schools and int(r["Tier"]) in tiers:
                alarms[(r["身份"],int(r["等级"]),r["任务"],r["站位"],int(r["保留主动作和专注"]))]=float(r["指定目标全部达成"])
    modify_tables(wards,alarms,tiers,root)
    old_civic,new_civic=civil_rows(HISTORY,root)
    paid_probes=paid_tables(root)[0] if root else {}
    for r in rows(HERE/"official-recovery.csv.gz"):
        if int(r["Tier"]) in tiers:extra[r["身份"],int(r["等级"])]=float(r.get("占六人缺口的有效恢复比例增量",r.get("六名伤员成对核算的成功率增量")))
    old_f=functions()
    changed={};source_checks=[]
    for who in (SORROW,*schools):
        from fractions import Fraction
        stem=hashlib.sha256(who.encode()).hexdigest()[:12]
        folder=ROOT/"tmp/official-subclass-trial-parts" if who==SORROW else overlay/"probes"
        receipt=folder/SUBJECTS[who]/(stem+"-checks.csv")
        if not receipt.is_file() and who==SORROW:
            from assess import evaluated
            evaluated(who)
        for r in rows(receipt):
            changed[who,int(r["等级"]),r["分项"],r["题目"]]=float(Fraction(r["全配置净增"]))
            source_checks.append([who,r["等级"],r["Tier"],r["分项"],r["题目"],r["入围配置占比"],r["同配置底盘成功率"],
                                  r["同配置子职成功率"],r["全配置净增"],r["主要路线"]])
    if len(tuple(tiers))==4:
        export("official-subclass-probe-rechecks.csv.gz","身份 等级 Tier 分项 题目 入围配置占比 同配置底盘达成 同配置子职达成 全配置净增 主要路线".split(),source_checks)
    def feature(k,lv,axis,case):
        measured=k==SORROW or k in schools
        x,b,h=old_f(SUBJECTS[k] if measured else k,lv,axis,case)
        if measured:x+=changed.get((k,lv,axis,case),0.)
        if axis==AXES[1] and case=="D":
            x+=extra[k,lv];b+=extra["Ref",lv];h+=extra["Bard",lv]
        if root:x+=paid.share(k,root)*paid_probes.get((k,lv,axis,case),0.)
        assert -1e-8<=x<=1+1e-8,(k,lv,axis,case,x)
        return min(1.,max(0.,x)),b,h
    # A group's competitor can improve, so paired marginal credit is
    # recomputed even for an operator whose own recovery remains identical.
    for k,cls in SUBJECTS.items():
        for t in tiers:
            wh=[0.,0.];ah=[0.,0.]
            for lv in levels(t):
                wd=[]
                for haz,geo,fire in product(("箭阵","光耀"),("集中","分散"),("齐射","集火")):
                    val=[wards[z,lv,0,haz,geo,fire][0] for z in (k,"Ref","Bard@fixed")]
                    busy,mixed,bard=duties(*val);wd.append(((busy+mixed)/2,(busy+bard)/2))
                for s in range(2):wh[s]+=.02*mean(v[s] for v in wd)/len(levels(t))
                for task,w in (("先攻",.01),("豁免",.005),("指定一人豁免",.005)):
                    for pos in ("集中","分散"):
                        for mode,ww in ((0,.75),(2,.25)):
                            busy,mixed,bard=duties(*(alarms[z,lv,task,pos,mode] for z in (k,"Ref","Bard@fixed")))
                            for s,v in enumerate((mixed,bard)):ah[s]+=w*ww*(busy+v)/(4*len(levels(t)))
                for i,axis in enumerate(AXES):
                    cases="ABCD" if k==SORROW or k in schools or root and paid.share(k,root) else "D" if i==1 else ""
                    for case in cases:
                        base=old_f("Fighter" if k==SORROW else k,lv,axis,case)
                        updated=feature(k,lv,axis,case)
                        g="其余战斗" if i<6 else ("情报","交涉","探索","补给","战役")[i-6]
                        cost=WEIGHTS[axis]*.5*CASES["ABCD".index(case)]/len(levels(t))
                        bd=duties(*base);ud=duties(*updated)
                        line=states[k,t,g]
                        for s in range(2):line[s]+=cost*(ud[0]+ud[1+s]-bd[0]-bd[1+s])/2
                if root and paid.share(k,root):
                    old_who="Fighter" if k==SORROW else k
                    for g,tests in (("交涉",("普通验签","严格验签")),("战役",("明亮走廊","昏暗走廊","远地无树","远地配树"))):
                        for test in tests:
                            old_x=old_civic[old_who,lv,test];new_x=new_civic[k,lv,test]
                            b=old_civic["Ref",lv,test];h=old_civic["Bard",lv,test]
                            pre=duties(old_x,b,h);now=duties(new_x,b,h)
                            for s in range(2):states[k,t,g][s]+=.005*(now[0]+now[1+s]-pre[0]-pre[1+s])/(2*len(tests)*len(levels(t)))
            states[k,t,"护持"]=wh;states[k,t,"先攻与豁免"]=ah
    CONTROL_WITNESSES.clear()
    if root:
        from official_paid_control_values import control_witnesses
        CONTROL_WITNESSES.update(control_witnesses(tiers,root,alarms,old_civic,new_civic,feature))
    return states,wards,feature

def damage_levels():
    from official_func_damage_inputs import load as signed_damage,all_component_cells,PendingSignatures
    try:out,receipt=signed_damage()
    except PendingSignatures:return {}, "待同版本 DPR 签出"
    if all_component_cells(SUBJECTS,DAMAGE,out):
        return out,"本批N/own全部齐全"
    return {}, "待本批 DPR"

def damage_weights(k,t,data):
    normal=[0.,0.];stage=[0.,0.]
    eng={CN[l]:l for l in LANES}
    for lv in levels(t):
        for lab in DAMAGE:
            def measured(paid):
                b=ref_damage(lv,eng[lab])
                x=data[k,lv,lab][paid];h=data['Bard',lv,lab][paid]
                related=duties(x,b,h)
                return [(related[0]+v)/2 for v in related[1:]]
            v0=measured(0);v1=measured(1);share=EXPEND[lab[-2:]]
            for i in range(2):normal[i]+=.05*((1-share)*v0[i]+share*v1[i])/(6*len(levels(t)))
        for name,paid,_ in OPPORTUNITIES[t-1]:
            b=ref_damage(lv,eng[name]);x=data[k,lv,name][paid];h=data["Bard",lv,name][paid];a,b,c=duties(x,b,h)
            stage[0]+=.05*(a+b)/(16*len(levels(t)));stage[1]+=.05*(a+c)/(16*len(levels(t)))
    return tuple(normal[i]+stage[i] for i in range(2))

def ratings(tiers,paid_scale=1.):
    from official_policy_apply import wait_complete,completed
    import official_paid_apply as paid
    import official_guardians_apply as guardians
    paid.SCALE=paid_scale
    if len(tuple(tiers))==4:wait_complete();paid.wait_complete();guardians.wait_complete()
    rev=(CACHE/"revision.txt").read_text().strip();dir=CACHE/"revisions"/rev
    _,school_dir=school_overlay()
    plans=completed()
    buys=paid.ready()
    spirits=guardians.ready()
    model=rev+("+"+school_dir.name if school_dir else "")+("+"+plans.name if plans else "")+("+"+buys.name if buys else "")+("+"+spirits.name if spirits else "")
    day,f,tickets,field_receipts=days_and_fields(dir,tiers)
    controlled_values,wards,feature=controlled(set(SUBJECTS),tiers)
    if paid_scale==1. and len(tuple(tiers))==4:
        from official_func_feature_index import publish
        publish(feature)
    old={(r["身份"],int(r["Tier"])):r for r in rows(FIELD/"scores.csv")}
    fixed={int(r["Tier"]):tuple(float(r[c]) for c in ("净增中心pp","档序中心","每pp斜率")) for r in rows(FIELD/"conversion.csv")}
    dpr,source=damage_levels()
    # Bridge tests require the original independent probes plus the newly
    # rolled same-day receipts. Sorrow has individually measured control cells.
    qual=defaultdict(set);ctl={}
    for r in rows(DAYS/"eligibility.csv"):
        if r["身份"] not in SUBJECTS or int(r["Tier"]) not in tiers:continue
        if r["高档资格"] in ("第二个独立岗位","守闸兼任",*AXES[2:4]):continue
        for lv in r["覆盖等级"].split(","):
            if lv:qual[r["身份"],int(lv)].add(r["高档资格"])
    @cache
    def benchmark(cls,lv,axis,case):
        return sorted((feature(o,lv,axis,case)[0] for o in CLASSES if o!=cls),reverse=True)[1]
    @cache
    def competitor(cls,lv,d,s):return sorted((day[o,lv,d,s][0] for o in CLASSES if o!=cls),reverse=True)[1]
    @cache
    def alternative(cls,lv,case):return sorted((wards[(o,lv,1,*case)][1] for o in CLASSES if o!=cls),reverse=True)[1]
    for k,cls in SUBJECTS.items():
        for t in tiers:
            for lv in levels(t):
                if k==SORROW:
                    base=qual["Fighter",lv]
                    # The support requirements for no-action joint certificates
                    # remain those of Fighter. Re-test the physical component
                    # only when a full per-level damage table is present.
                    qual[k,lv].update(x for x in base if x not in ("常态伤害","同回合双重见证"))
                for lab,passed in CONTROL_WITNESSES.get((k,lv),{}).items():
                    if passed:qual[k,lv].add(lab)
                    else:qual[k,lv].discard(lab)
                twins=[];control=[]
                for d in range(5*(t-1),5*t):
                    if "双岗" in CARDS[d]["tags"]:
                        delta=[]
                        for s in range(2):
                            total,j1,j2,both=day[k,lv,d,s]
                            delta.append(total-competitor(cls,lv,d,s) if total>=25 and min(j1,j2,both)>1e-8 else 0)
                        twins.append(min(delta))
                    if "控反" in CARDS[d]["tags"]:control.append(day[k,lv,d,1][0])
                if sorted(twins,reverse=True)[1]>=10:qual[k,lv].add("第二个独立岗位")
                ctl[k,lv]=min(control)>0 and mean(control)>=10-1e-10
                for ax in AXES[2:4]:
                    scores=[]
                    for case in "ABCD":
                        x,b,h=feature(k,lv,ax,case);scores.append(100*(x-max(b,h,benchmark(cls,lv,ax,case))))
                    if ctl[k,lv] and sorted(scores,reverse=True)[1]>=20-1e-10:qual[k,lv].add(ax)
                wd=[]
                for case in product(("箭阵","光耀"),("集中","分散"),("齐射","集火")):
                    x,b,h=(wards[(z,lv,1,*case)][1] for z in (k,"Ref","Bard@fixed"))
                    wd.append(100*(x-max(b,h,alternative(cls,lv,case))))
                if guard_margin(wd)>=10-1e-10:qual[k,lv].add("守闸兼任")
                if dpr:
                    ds=[100*(dpr[k,lv,n][0]-max(ref_damage(lv,l),dpr["Bard",lv,n][0],
                        sorted((dpr[o,lv,n][0] for o in CLASSES if o!=cls),reverse=True)[1])) for l,n in zip(LANES,DAMAGE)]
                    qual[k,lv].discard("常态伤害")
                    if sorted(ds,reverse=True)[1]>=10:qual[k,lv].add("常态伤害")
                    else:qual[k,lv].discard("同回合双重见证")
    filtered=tuple(tiers)
    previous_tiers=rank.TIERS;rank.TIERS=filtered
    gate_rows=[]
    try:elig=rank.retest(f,qualifying_levels=qual,control_days=ctl,subjects=SUBJECTS,recorder=lambda proofs,_:gate_rows.extend(proofs),fixed_bard=paid.FROZEN_BARD)
    finally:rank.TIERS=previous_tiers
    part=[];scores=[];roles=[];total_rows=[]
    for k,cls in SUBJECTS.items():
        for t in tiers:
            mass=.5
            days=[mass*mean(day[k,lv,d,s][0] for lv in levels(t) for d in range(5*t-5,5*t)) for s in range(2)]
            field=[0.,0.]
            for i,(name,wt) in enumerate(FIELDS):
                raw=[];pair=[]
                for lv in levels(t):
                    for c in range(2):
                        vals=f[k,lv,i,c,0];b=f["Ref",lv,i,c,0];h=paid.FROZEN_BARD.get((lv,i,c,0),f["Bard",lv,i,c,0])
                        both=[rank.comparison(vals,b,h,j) for j in range(2)]
                        raw.append(mean(vals));pair.append([mean(a[s] for a in both) for s in range(2)])
                mx,bd=(mean(z[s] for z in pair) for s in range(2))
                roles.append([k,t,name,wt,100*mean(raw),mx,bd])
                field[0]+=wt*mx;field[1]+=wt*bd
            control=[sum(v[s] for (key,t1,g),v in controlled_values.items() if key==k and t1==t) for s in range(2)]
            total=[days[s]+field[s]+control[s] for s in range(2)]
            cap,why=elig[k,t]
            scores.append([k,cls,t,*days,*field,*control,*total,cap," / ".join(why),model])
            part.extend([[k,t,g,*v] for (name,tt,g),v in controlled_values.items() if k==name and t==tt])
            if dpr:
                dmg=damage_weights(k,t,dpr);full=[total[s]+dmg[s] for s in range(2)]
                raw,num,band=project(mean(full),fixed[t],cap);oldr=old.get((k,t),{})
                total_rows.append([k,cls,t,*full,mean(full),*dmg,cap,num,band,oldr.get("综合定档分",""),oldr.get("综合档","")," / ".join(why)])
    suffix="" if len(tiers)==4 else "-"+''.join(f"T{x}" for x in tiers)
    where=HERE if len(tiers)==4 else dir/"preview";where.mkdir(exist_ok=True)
    def emit(label,columns,records,ext=".csv.gz"):export(where/(label+suffix+ext),columns.split(),records)
    if paid_scale!=1.:
        label={0.:"zero",.5:"half",2.:"double"}[paid_scale]
        table={(r[0],r[2]):r for r in total_rows}
        export("official-paid-"+label+".csv","身份 本职 Tier 先验倍率 混合九成pp 诗人九成pp 资格上限 完整分 完整档".split(),
               ([r[0],r[1],r[2],paid_scale,r[9],r[10],r[11],
                 table.get((r[0],r[2]),[""]*13)[9],table.get((r[0],r[2]),[""]*13)[10]] for r in scores))
        return
    emit("official-functional","身份 本职 Tier 五日混合贡献pp 五日诗人贡献pp 十七岗位混合贡献pp 十七岗位诗人贡献pp 控制题混合贡献pp 控制题诗人贡献pp 九成混合净增pp 九成诗人净增pp 资格上限 高档见证 运行指纹",scores,".csv")
    ready=HERE/"official-functional-ready.csv"
    table={}
    if ready.exists():
        for r in rows(ready):
            if r["运行指纹"]==model:table[r["身份"],int(r["Tier"])]=list(r.values())
    for row in scores:table[row[0],row[2]]=row
    columns="身份 本职 Tier 五日混合贡献pp 五日诗人贡献pp 十七岗位混合贡献pp 十七岗位诗人贡献pp 控制题混合贡献pp 控制题诗人贡献pp 九成混合净增pp 九成诗人净增pp 资格上限 高档见证 运行指纹".split()
    export(ready,columns,[table[k] for k in sorted(table)])
    emit("official-days","身份 等级 Tier 场景 队伍 用途 预选策略 一批净增pp 二批净增pp 平均席位净增pp 首岗差pp 次岗差pp 同时完成差pp 五日施法策略 付费端点混合系数 付费卡预选策略",tickets)
    emit("official-fields","身份 等级 Tier 岗位编号 岗位 场景分支 保留动作和专注 预选策略 独立样本甲 独立样本乙",field_receipts)
    emit("official-roles","身份 Tier 岗位 全评份额 本席成功率% 混合队可归因pp 诗人队可归因pp",roles)
    emit("official-control-contributions","身份 Tier 项目 混合贡献pp 诗人贡献pp",part)
    emit("official-gates","身份 等级 Tier 资格 独立证据已过 新场合直接见证pp 异场佐证pp 直接门槛pp 佐证门槛pp 同日条件成立 通过",gate_rows)
    emit("official-gate-inputs","身份 等级 当日控反条件 复测前具名见证",
         ([k,lv,ctl[k,lv]," / ".join(sorted(qual[k,lv]))] for k in SUBJECTS for t in tiers for lv in levels(t)))
    if dpr:
        if len(tiers)==4 and (HERE/"official-totals-run.json").is_file():
            from official_func_total_manifest import compare_totals
            compare_totals(total_rows)
        else:
            emit("official-totals","身份 本职 Tier 混合净增pp 诗人队净增pp 两队平均pp DPR混合贡献pp DPR诗人贡献pp 资格上限 综合定档分 档位 原分 原档位 高档见证",sorted(total_rows,key=lambda r:(r[0],r[2])),".csv")
    print(len(scores),len(tickets),len(field_receipts),len(roles),source,flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--tiers",nargs="+",type=int,default=[1,2,3,4])
    ratings(tuple(p.parse_args().tiers))

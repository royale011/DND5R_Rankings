"""Full-precision build measurements, level/phase ranks, and source audit."""
import csv
import gzip
import io
import json
import math
import os
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean, mean
from ..__main__ import SCENARIOS, publish, write_csv
from ..display import localized as original_name
from dpr.published_names import visible
from ..model import CLASSES, CASES, CN, LANES, TIER_LEVELS, tier
from ..scoring import BAND_STATUS, DPR_SCALE_VERSION, VIEWS, bands_for, grade
from .adoption import probabilities
from .catalog import SUPERSEDED, catalog
from .measure import family
from .paladin_paths import career_label, career_shares, encode_build, reference_build, sheet_path, split_build
from dpr.area_conditions import CONDITION_NAMES, probability_records

def localized(text):
    return visible(original_name(text))

KI="查档用未舍入%"
RANK_COLUMN="DPR评级"
from ..attribution import ACTOR_COLUMNS, credited_actors
ACTOR_VIEWS=("N","own","A","Xt","sacrifice")
DEPLOY_NAMES={"ordinary":"常态","simulacrum":"拟像","binding":"异界誓缚","ally":"异界誓盟",
              "sim_spell":"拟像（七环制作）","sim_boon":"拟像（幻术恩惠制作）","sim_wish":"拟像（九环祈愿）",
              "sim_intervention":"拟像（进阶神圣干预）","sim_scroll":"拟像（七环卷轴）","sim_wish_scroll":"拟像（祈愿卷轴）",
              "gate":"异界之门","form":"固化形态","hallow_site":"既有圣居阵地",
              "intervention":"当日神圣干预","prayer":"队友治疗祷言"}
DEPLOY_NAMES.update(CONDITION_NAMES)
from .artificer_elements import TIMING_NAMES
DEPLOY_NAMES.update(TIMING_NAMES)
DEPLOY_NAMES["magen"]="事先造好的电魔卫"
def actor_values(s):
    return (s["raw"]-s["unitRaw"],s["unitRaw"],s["damage"]-s["unitDamage"],s["unitDamage"],
            s["attributed"]-s["unitAttributed"],s["unitAttributed"])
def actor_view_columns(views):
    return [n+word for n in views for word in ("本体原始HP","部署原始HP","本体有效HP","部署有效HP","本体可归因%","部署可归因%")]

CONFIRMED_INHERIT={"College of Glamour","Life Domain","Circle of Dreams","Abjurer","Oath of the Holy"}

def equivalence(spec,equal):
    if not equal:return "已测差量"
    if spec.name in CONFIRMED_INHERIT:return "等同本职"
    return "当前窗口同值"

BUILD_NAMES={"ordinary":"基准配置","evocation":"塑能专家","conjuration":"咒法专家",
             "spellfire":"咒火专家","fury":"怒雷破","transmutation":"变化专家",
             "shadow_pact":"契约追寻者／暗影诱捕者","fey_pact":"契约追寻者／妖精咒虐者"}
def spec_label(spec):
    if spec.name in ("Celestial Patron","The Celestial","Bladesinger","Bladesinging"):
        return f"{spec.display}（{spec.source}）"
    return spec.display

def label(k,cls=None,spec=None,level=None):
    general,career=split_build(k)
    a,_,b=general.partition("+")
    name=BUILD_NAMES[a]+{"":"", "overload":"＋咒能爆发之恩惠", "simulacrum":"＋学派宗师之恩惠（幻术·拟像）",
                         "magen":"＋学派宗师之恩惠（变化·创造魔卫）"}[b]
    if cls=="Artificer" and career=="elements":return name+"〔仿制元素宝石／器具〕"
    return name+"〔"+career_label(career,spec,level)+"〕" if cls=="Paladin" else name

def mean_build(key, data, weights):
    return math.fsum(w*data[o][key] for o,w in weights.items())

def blend(data,weights):
    base=data["ordinary"]
    result=base.copy()
    for k in ("base","unit","noLongPrep","scarce","rich","own_only","all20","all60","se_bound","nativeUsed","ungated",
              "potential","no_build","double_build","personal"):
        result[k]=mean_build(k,data,weights)
    result["gains"]=[math.fsum(w*data[o]["gains"][i] for o,w in weights.items()) for i in range(6)]
    for n in (*VIEWS,"N20","N60","A20","Xt20"):
        v=base[n].copy()
        for k,x in v.items():
            if k!="reach" and isinstance(x,(int,float)):
                v[k]=math.fsum(w*data[o][n][k] for o,w in weights.items())
        plans=defaultdict(float)
        for o,w in weights.items():plans[data[o][n]["route"]]+=w
        if len(plans)>1:
            v["route"]=" / ".join(f"{name} {w:.0%}" for name,w in sorted(plans.items(),key=lambda a:-a[1]))
            v["ledger"]="配置于战前固定；各配置的路线、距离、原始与有效伤害见 official/profiles.csv.gz。"
        result[n]=v
    return result

def evocation(data,weights):
    selected=[(k,w) for k,w in weights.items() if split_build(k)[0].partition("+")[0]=="evocation"]
    p=math.fsum(w for _,w in selected)
    if not p:return 0.,None,None,0.,0.
    on=math.fsum(w*data[k]["base"] for k,w in selected)/p
    off=math.fsum(w*data[reference_build(k)]["base"] for k,w in selected)/p
    return p,off,on,on-off,p*(on-off)


def raised_evocation(data,weights):
    """Move only ordinary adopters with exactly the same career and epic feat."""
    increments=[]
    for key,w in weights.items():
        if split_build(key)[0].partition("+")[0]!="evocation":continue
        ordinary=reference_build(key)
        increments.append(min(w*.5,weights[ordinary])*(data[key]["base"]-data[ordinary]["base"]))
    return math.fsum(increments)


PATH_DELTA_COLUMNS=("子职加权%","底盘加权%","同武器与专长配置底盘%","按子职武器份额重配底盘%",
                    "同配置机制差pp","通用专长及恩惠份额差pp","武器路径份额差pp","合计差pp")
CAREER_FILES=("paladin-careers.csv","paladin-career-controls.csv","paladin-career-deltas.csv")


def path_delta(weights,data,parent_weights,parent_data):
    """Change mechanics, general/epic mix, then weapon mix at a fixed level."""
    by_path=defaultdict(dict)
    for key,w in parent_weights.items():
        general,career=split_build(key)
        by_path[sheet_path(career)][general]=w
    amounts=defaultdict(float);matched=[]
    for key,w in weights.items():
        general,career=split_build(key);path=sheet_path(career)
        amounts[path]+=w
        matched.append(w*parent_data[encode_build(general,path)]["base"])
    counter=[]
    for path,p in amounts.items():
        # No baseline player starts converting at the oath-only level 13.
        # Give that measured control the prior general/epic mix of its origin.
        origin=path.removeprefix("late16_") if path not in by_path else path
        prior={g:w for g,w in by_path[origin].items() if encode_build(g,path) in parent_data}
        total=math.fsum(prior.values())
        counter.append(p*math.fsum(w*parent_data[encode_build(general,path)]["base"]
                                   for general,w in prior.items())/total)
    score=mean_build("base",data,weights);base=mean_build("base",parent_data,parent_weights)
    matched=math.fsum(matched);counter=math.fsum(counter)
    return score,base,matched,counter,score-matched,matched-counter,counter-base,score-base


def write_paladin_tables(folder,paths,deltas):
    f,w=csvopen(folder/CAREER_FILES[0],["身份","对象","来源","Tier","等级","固定成长路径",
                                      "中央份额","低双持情形份额","高双持情形份额"])
    try:
        for (identity,title,source,t),by_level in paths.items():
            all_paths=sorted({p for mix in by_level.values() for p in mix})
            for lv,mix in by_level.items():
                for path,values in sorted(mix.items()):
                    w.writerow([identity,title,source,t,lv,path,*map(repr,values)])
            for path in all_paths:
                avg=[fmean(mix.get(path,(0.,0.,0.))[i] for mix in by_level.values()) for i in range(3)]
                w.writerow([identity,title,source,t,"",path,*map(repr,avg)])
    finally:f.close()
    f,w=csvopen(folder/CAREER_FILES[2],["身份","对象","来源","Tier","等级","分项",*PATH_DELTA_COLUMNS])
    try:
        for (identity,title,source,t,lane),group in deltas.items():
            for lv,values in group.items():
                w.writerow([identity,title,source,t,lv,CN[lane],*map(repr,values)])
            w.writerow([identity,title,source,t,"",CN[lane],*(repr(fmean(x)) for x in zip(*group.values()))])
    finally:f.close()

def csvopen(path,fields):
    f=path.open("w",encoding="utf-8-sig",newline="")
    writer=csv.writer(f,lineterminator="\n");writer.writerow(fields)
    return f,writer

def write_all(cache_by_class,dest,coarse,samples,seed):
    folder=dest/"official";folder.mkdir(parents=True)
    specs=catalog(); spec_by_key={s.key:s for s in specs}
    ek=next(s for s in specs if s.name=="Eldritch Knight")
    ids={**CASES,**{s.key:spec_label(s) for s in specs}}
    roles={**{c:"底盘" if c in CLASSES else "构筑对照" for c in CASES},
           **{s.key:"EGW对照" if s.source=="EGW" else "官方子职" for s in specs}}
    headers=["身份","范围","职业","子职／底盘","来源","Tier","等级","分项",KI,RANK_COLUMN,"DPR量尺版本","档线状态","底盘未舍入%",
             "与当前底盘差pp","复核结果","配置稀少%","配置丰富%","塑能采用率","无塑能条件%","有塑能条件%",
             "塑能净贡献pp","塑能采用半量%","塑能采用1.5倍%","抽样误差参照pp"]
    lf,lw=csvopen(folder/"levels.csv",headers+ACTOR_COLUMNS)
    sf,sw=csvopen(folder/"adoption.csv",["身份","职业","对象","来源","等级","固定配置","采用权重"])
    ph=["身份","等级","分项","配置","中央权重","条件未舍入%","稀少%","丰富%","抽样误差参照pp","无队友%","仅旧支援%","队友来源概率与有效增量pp"]
    for n in VIEWS:ph.extend([n+"原始DPR",n+"有效DPR",n+"有效%",n+"可归因%",n+"路线",n+"距离",n+"后备",n+"资源动作"])
    ph.extend(["本体加权有效%","部署加权有效%","无额外部署机会%","额外部署机会净增pp",*actor_view_columns(VIEWS)])
    # Deterministic gzip header for identical inputs.
    binary=(folder/"profiles.csv.gz").open("wb")
    gz=gzip.GzipFile(fileobj=binary,filename="",mode="wb",mtime=0,compresslevel=6)
    stream=io.TextIOWrapper(gz,encoding="utf-8",newline="")
    pw=csv.writer(stream,lineterminator="\n");pw.writerow(ph)
    dbinary=(folder/"deployment-profiles.csv.gz").open("wb")
    dgzip=gzip.GzipFile(fileobj=dbinary,filename="",mode="wb",mtime=0,compresslevel=6)
    dstream=io.TextIOWrapper(dgzip,encoding="utf-8",newline="")
    dw=csv.writer(dstream,lineterminator="\n")
    dh=["身份","等级","分项","固定构筑","构筑采用率","部署条件","中央出现率","稀少出现率","丰富出现率","极限出现率",
        "条件加权有效%","本体有效%","部署有效%","同构筑无额外机会%","对该构筑净增pp","稀少条件%","丰富条件%"]
    for n in ACTOR_VIEWS:dh.extend([n+"路线",n+"动作与资源"])
    dw.writerow(dh+actor_view_columns(ACTOR_VIEWS))
    paths=defaultdict(dict);path_deltas=defaultdict(dict)
    control_file,control_writer=csvopen(folder/CAREER_FILES[1],
        ["身份","来源","Tier","等级","分项","固定配置","中央采用率","条件未舍入%",
         "常规路线","常规动作与资源","追加路线","追加动作与资源","含支援极限路线","含支援极限动作与资源"])
    actors=defaultdict(list)
    stages=defaultdict(list); scenarios=defaultdict(list); representative={}; allies=defaultdict(list)
    parent_scores={}; originals={}
    seen=set()
    try:
        for c in CASES:
            for lv in range(1,21):
                path=cache_by_class[c]/f"{c}-{lv}-all.json"
                raw=json.loads(path.read_text("utf-8"))
                from dpr.retained_support import apply_published
                raw=apply_published(c,lv,raw,coarse,samples,seed)
                base_key=c
                if c=="EldritchKnight":raw[ek.key]=raw[c]
                if c=="Paladin":
                    from .paladin_paths import control_builds
                    core_w=probabilities(c,lv)
                    controls=set(control_builds(lv,core_w))
                    if controls & set(core_w):raise ValueError(("nonzero control",lv,controls & set(core_w)))
                    for opt in sorted(controls):
                        for lane in LANES:
                            physical=raw[c][opt][lane]
                            control_writer.writerow([c,"XPHB",tier(lv),lv,CN[lane],label(opt,c,None,lv),"0",
                                repr(physical["base"]),*(localized(physical[n][key]) for n in ("N","A","Xt") for key in ("route","ledger"))])
                for k,row in raw.items():
                    if k in SUPERSEDED:
                        continue
                    spec=spec_by_key.get(k); main=spec.cls if spec else c
                    source=spec.source if spec else ("XPHB/EFA" if c in CLASSES else "构筑")
                    as_cls="EldritchKnight" if spec is ek else c
                    weights=probabilities(as_cls,lv,spec)
                    expected=set(weights)|(controls if c=="Paladin" and k==c else set())
                    if expected!=set(row):raise ValueError((k,lv,expected,row.keys()))
                    names={o:label(o,as_cls,spec,lv) for o in weights}
                    for o,w in weights.items():sw.writerow([k,CLASSES.get(main,main),ids[k],source,lv,names[o],repr(w)])
                    if c=="Paladin":
                        variants=[career_shares(lv,spec,variant) for variant in ("central","low","high")]
                        paths[k,ids[k],source,tier(lv)][lv]={
                            career_label(p,spec,lv):tuple(v.get(p,0.) for v in variants)
                            for p in set().union(*variants)}
                    for lane in LANES:
                        data={o:row[o][lane] for o in weights}
                        v=blend(data,weights);score=v["base"]
                        if not math.isfinite(score) or not 0<=score<=(100/3 if lane.endswith("sustained") else 100)+1e-8:
                            raise ValueError(("invalid effective HP",k,lv,lane,score))
                        seen.add((k,lv,lane))
                        if k==c:
                            originals.setdefault((lv,c),{})[lane]=v
                            parent_scores[c,lv,lane]=score
                        # The permanent checklist EK alias compares with Fighter.
                        parent=parent_scores.get((main,lv,lane),score)
                        diff=score-parent
                        p,off,on,d,contri=evocation(data,weights)
                        low=score-.5*contri; high=score+raised_evocation(data,weights)
                        if c=="Paladin":
                            reference={o:measurement[lane] for o,measurement in raw[c].items()}
                            path_deltas[k,ids[k],source,tier(lv),lane][lv]=path_delta(weights,data,core_w,reference)
                        verdict=("底盘" if k in CLASSES else "构筑对照" if k in CASES else
                                 equivalence(spec,diff==0))
                        stage=tier(lv)
                        actor_row=credited_actors(v)
                        actors[k,stage,lane].append(actor_row)
                        lw.writerow([k,roles[k],CLASSES.get(main,main),ids[k],source,stage,lv,CN[lane],
                            repr(score),grade(lane,score,stage),DPR_SCALE_VERSION,BAND_STATUS[lane.rsplit("_",1)[-1]],repr(parent),repr(diff),verdict,
                            repr(v["scarce"]),repr(v["rich"]),repr(p),"" if off is None else repr(off),
                            "" if on is None else repr(on),repr(contri),repr(low),repr(high),repr(v["se_bound"]),*map(repr,actor_row)])
                        scenarios[k,stage,lane].append(tuple(v[n][m] for n in VIEWS for m in ("raw","damage","pct","attributed")))
                        left,right=TIER_LEVELS[stage-1]
                        if lv==(left+right)//2:
                            representative_key=(max((o for o in weights if split_build(o)[0]=="ordinary"),
                                                    key=weights.get) if c=="Paladin" else "ordinary")
                            prefix=names[representative_key]+"／" if c=="Paladin" else ""
                            representative[k,stage,lane]=[lv,*[prefix+localized(data[representative_key][n]["route"])
                                                               for n in ("N","A","Xt")]]
                        stages[k,stage,lane].append((score,parent,contri,low,high,v["se_bound"],v["scarce"],v["rich"]))
                        methods=("conventional","shining","faerie","entangle","web","wolf","guiding","blinding","hold","stun","grave")
                        party_cols=[mean_build(ky,data,weights) if ky in data["ordinary"] else score for ky in ("withoutAlly","formerSupport")]
                        for m in methods:
                            for pos in (0,1):
                                party_cols.append(math.fsum(w*data[o].get("partySources",{}).get(m,(0.,0.))[pos] for o,w in weights.items()))
                        allies[k,stage,lane].append(party_cols)
                        for o,w in weights.items():
                            a=data[o];pr=[k,lv,CN[lane],names[o],repr(w),repr(a["base"]),repr(a["scarce"]),repr(a["rich"]),repr(a["se_bound"]),repr(a.get("withoutAlly",a["base"])),repr(a.get("formerSupport",a["base"])),json.dumps(a.get("partySources",{}),separators=(",",":"))]
                            for n in VIEWS:
                                s=a[n];pr.extend([s["raw"],s["damage"],s["pct"],s["attributed"],localized(s["route"]),s["reach"],localized(s["fallback"]),localized(s["ledger"])])
                            pr+=list(map(repr,(a["base"]-a["unit"],a["unit"],a["noLongPrep"],a["base"]-a["noLongPrep"])))
                            pr.extend(v for n in VIEWS for v in actor_values(a[n]))
                            pw.writerow(pr)
                            for scope,details in a["deployments"].items():
                                q=details["weights"];v0=details["base"];u0=details["unit"]
                                preserved=details.get("noLongPrep",a["noLongPrep"])
                                title="＋".join(DEPLOY_NAMES[bit] for bit in scope.split("+"))
                                dw.writerow([k,lv,CN[lane],names[o],repr(w),title,repr(q["base"]),repr(q["scarce"]),repr(q["rich"]),repr(q["extreme"]),
                                    repr(v0),repr(v0-u0),repr(u0),repr(preserved),repr(v0-preserved),
                                    repr(details["scarce"]),repr(details["rich"]),
                                    *(localized(details[n][key]) for n in ACTOR_VIEWS for key in ("route","ledger")),
                                    *(x for n in ACTOR_VIEWS for x in actor_values(details[n]))])
    finally:
        lf.close();sf.close();stream.close();binary.close();dstream.close();dbinary.close()
        control_file.close()
    if len(seen)!=len(ids)*20*len(LANES):raise ValueError(("coverage",len(seen),len(ids)))
    publish(originals,dest)
    write_paladin_tables(folder,paths,path_deltas)
    tables={key:tuple(mean(col) for col in zip(*rows)) for key,rows in stages.items()}
    th=["身份","范围","职业","子职／底盘","来源","Tier","分项",KI,RANK_COLUMN,"DPR量尺版本","档线状态","底盘未舍入%","与当前底盘差pp",
        "复核结果","塑能净贡献pp","塑能采用半量%","塑能采用1.5倍%","误差参照pp","稀少%","丰富%"]
    th.extend([n+suffix for n in VIEWS for suffix in ("原始DPR","有效DPR","有效%","可归因%")])
    with (folder/"tiers.csv").open("w",encoding="utf-8-sig",newline="") as f:
        tw=csv.writer(f,lineterminator="\n");tw.writerow(th+ACTOR_COLUMNS)
        for (k,t,lane),(score,par,con,low,high,se,scarce,rich) in tables.items():
            sp=spec_by_key.get(k)
            same=all(x[0]==x[1] for x in stages[k,t,lane])
            tw.writerow([k,roles[k],CLASSES.get(sp.cls if sp else k,k),ids[k],sp.source if sp else "底盘／对照",
                        t,CN[lane],repr(score),grade(lane,score,t),DPR_SCALE_VERSION,BAND_STATUS[lane.rsplit("_",1)[-1]],repr(par),repr(score-par),
                        equivalence(sp,same) if sp else roles[k],
                        repr(con),repr(low),repr(high),repr(se),repr(scarce),repr(rich),
                        *(repr(mean(a)) for a in zip(*scenarios[k,t,lane])),
                        *(repr(mean(a)) for a in zip(*actors[k,t,lane]))])
    pfile,pwrite=csvopen(folder/"party-tiers.csv",["身份","职业或子职","Tier","分项","本轮未舍入%",
        "无队友%","通用支援对照%","造优与控场来源细分后相对通用支援差pp",
        *(m+suffix for m in methods for suffix in ("队友可投入联合权重","可归因增量pp"))])
    for (k,t,l),rows in allies.items():
        avg=[mean(col) for col in zip(*rows)];score=tables[k,t,l][0]
        pwrite.writerow([k,ids[k],t,CN[l],repr(score),repr(avg[0]),repr(avg[1]),repr(score-avg[1]),
                         *(repr(v) for v in avg[2:])])
    pfile.close()
    cf,cw=csvopen(folder/"class-ceilings.csv",["职业","Tier","分项","官方子职","来源",KI,"常规可归因%",
        "追加可归因%","极限含支援可归因%","代表等级","该级普通配置常规路线","该级普通配置追加路线","该级普通配置极限路线"])
    for cls in CLASSES:
        choices=[s for s in specs if s.cls==cls and s.source!="EGW"]
        for t in range(1,5):
            for l in LANES:
                sp=max(choices,key=lambda s:tables[s.key,t,l][0]); key=(sp.key,t,l)
                avg=[mean(a) for a in zip(*scenarios[key])]
                cw.writerow([CLASSES[cls],t,CN[l],spec_label(sp),sp.source,repr(tables[key][0]),
                    *(repr(avg[4*list(VIEWS).index(n)+3]) for n in ("N","A","Xt")),*representative[key]])
    cf.close()
    af,aw=csvopen(folder/"sources.csv",["身份","来源类型","职业","子职","正式来源","结构化源文件","已核对的生效等级与特性","逐项判定依据","与底盘相等阶段格","已测差量阶段格"])
    for s in specs:
        same=sum(all(v[0]==v[1] for v in stages[s.key,t,l]) for t in range(1,5) for l in LANES)
        audit=localized(family(s.cls).audit(s))
        if s.cls in ("Druid","Bard","Sorcerer","Wizard","Warlock") or s.name=="Arcana Domain":
            audit+=(" 闪电之环的移动、本人行动、敌方回合及两场资源独立核算。"
                    +("八环秘奥每长休一次，其他八环秘奥另为互斥选法。" if s.cls=="Warlock" else
                      "领域八环法师法术固定择一。" if s.name=="Arcana Domain" else ""))
        if s.name=="Swarmkeeper":audit+=" 集群推行在荆棘丛术中的增量按地形、合法移动与动作分别核算。"
        aw.writerow([s.key,roles[s.key],CLASSES[s.cls],s.display,s.source,
            s.source_file,
            " / ".join(f"{lv} {f['name']}" for lv,f in s.features),audit,same,24-same])
    af.close()
    f,w=csvopen(folder/"area-assumptions.csv",["条件代码","公开名称","持有人或时点","适用分母","稀少份额","中央份额","丰富份额"])
    try:w.writerows(probability_records())
    finally:f.close()
    render(folder,tables,ids,roles,spec_by_key,coarse,samples,seed,has_careers=True,has_area=True)
    return tables

def render(folder,tables,ids,roles,specs,coarse,samples,seed,verified_ex=(),conditional=None,has_careers=False,has_area=False):
    conditional=conditional or {}
    title=["# 正式出版子职与底盘的六项 DPR","",
        f"全表含 {sum(roles[k]=='官方子职' for k in specs)} 条官方子职记录和 3 条 EGW 对照。每格使用正式量尺 `{DPR_SCALE_VERSION}`，逐级与阶段均按所属 Tier 查档。数值为该 Tier 各等级的加权有效削血百分比。生命骰、战前准备、队友、物品和近距／远程机会分别记账。","",
        "[逐级结果](levels.csv) · [逐阶段完整精度](tiers.csv) · [固定配置采用权重](adoption.csv) · [队友支援的阶段贡献](party-tiers.csv) · [条件测算与实际路线（压缩 CSV）](profiles.csv.gz) · [各部署条件、本体与部署伤害（压缩 CSV）](deployment-profiles.csv.gz) · [具名条件 EX 与送验记录](deployment-ex.csv) · [源文与继承审计](sources.csv) · [六项上界](ceilings.md) · [各职业内部上界与代表打法](class-ceilings.csv)","",
        "等号表示阶段均值与当前底盘完全相等。来源表与逐级表另行区分有直接继承依据的子职和本次窗口内实测同值的情况。每个子职仍保留六项的完整数值。[逐职业可引用的规则与实测](review-evidence/README.md) · [20 级对泰拉斯奎的近距／远程爆发](tarrasque-20.md)",""]
    if has_careers:
        title.extend(["圣武士每级先算已投入的武器路线、通用专长与恩惠，再按联合份额合成。本职额外测了巨灵在 13 级转型的同配置对照，中央采用率为零。[逐级与阶段的成长路径份额](paladin-careers.csv) · [机制、专长及路径占比各自的差量](paladin-career-deltas.csv) · [零采用率的同路径对照](paladin-career-controls.csv)",""])
    if has_area:
        title.extend(["可往返的边界、目标会在哪个回合行动，以及固有的八环选法都属于人物与遭遇条件。表中的部署净增始终比较同一条件、同一角色在撤去额外部署之后的实际后备。[地形与选法的采用份额](area-assumptions.csv) · [闪电之环的逐格移动与两战预算](../../2026-11-28-dpr-lightning-ring.md)",""])
    for cls,cn in CLASSES.items():
        title.extend([f"## {cn}","","| 子职 | 阶段 | "+" | ".join(CN.values())+" |","|---|---|"+"---:|"*6])
        for k in [cls,*[k for k,s in specs.items() if s.cls==cls]]:
            for t in range(1,5):
                cells=[]
                for l in LANES:
                    x,parent,*_=tables[k,t,l]
                    rank="EX" if (k,t,l) in verified_ex else grade(l,x,t)
                    tag=' · 条件EX' if (k,t,CN[l]) in conditional and rank!='EX' else ''
                    cells.append(f"{'＝' if k!=cls and x==parent else ''}{rank} {x:.2f}%{tag}")
                title.append("| "+" | ".join([ids[k],f"T{t}",*cells])+" |")
        title.append("")
    (folder/"ranks.md").write_text("\n".join(title),encoding="utf-8",newline="\n")
    winners=["# 六项加权结果的实测上界","",
        "各阶段只在官方子职中取最大值。三项 EGW 例外、无子职底盘、兼职炮台和单场极限路线可在各自记录中对照。","",
        "| 阶段 | "+" | ".join(CN.values())+" |","|---|"+"---:|"*6]
    first=[k for k in specs if roles[k]=="官方子职"]
    upper={}
    for t in range(1,5):
        cells=[]
        for l in LANES:
            x,k=max((tables[k,t,l][0],k) for k in first)
            upper[t,l]=(x,k)
            cells.append(f"{ids[k]} {x:.4f}%")
        winners.append("| "+" | ".join([f"T{t}",*cells])+" |")
    winners.extend(["","## 本阶段及以后的可达上界与正式 S+","",
        "持续、爆发和范围各自合看两个距离的可达上界。T4 远程范围的三个高档单独区分三目标的实际削血。表中列出本期及以后最高的未舍入测算值（显示六位小数）及两个距离实际使用的 S+。","",
        "| 阶段 | 持续后续最高 | 持续 S+ | 爆发后续最高 | 爆发 S+ | AoE 后续最高 | 近距 AoE S+ | 远程 AoE S+ |",
        "|---|---:|---:|---:|---:|---:|---:|---:|"])
    for t in range(1,5):
        cells=[]
        for kind in ("sustained","burst","aoe"):
            peak=max(v for (u,l),(v,_) in upper.items() if u>=t and l.endswith(kind))
            cells.extend((f"{peak:.6f}%",f"{bands_for('close_'+kind,t)[0]}%"))
        cells.append(f"{bands_for('ranged_aoe',t)[0]}%")
        winners.append("| "+" | ".join([f"T{t}",*cells])+" |")
    winners.extend(["","## 含对照样本时的最高值","",
                    "| 阶段 | "+" | ".join(CN.values())+" |","|---|"+"---:|"*6])
    for t in range(1,5):
        cells=[]
        for l in LANES:
            val,k=max((tables[k,t,l][0],k) for k in ids)
            name=ids[k] if roles[k]=="EGW对照" else f"{ids[k]}（{roles[k]}）"
            cells.append(f"{name} {val:.4f}%")
        winners.append("| "+" | ".join([f"T{t}",*cells])+" |")
    winners.extend(["",f"每条随机路线粗筛 {coarse:,} 次、入围 {samples:,} 次，种子 {seed}。可精确积分的豁免直接积分。已收录的队友条件变化按入围样本数的四分之一求值。独立复测采用另一种子和更高样本数。[独立种子的上界复核](ceiling-check.csv) · [定稿依据与部署权重](../../2026-11-28-dpr-deployment-final.md)",""])
    (folder/"ceilings.md").write_text("\n".join(winners),encoding="utf-8",newline="\n")

def regrade_corpus(out,coarse=256,samples=8192,seed=7313621):
    folder=Path(out)/"official"
    if not folder.is_dir():return
    specs={s.key:s for s in catalog()}
    ids={**CASES,**{k:spec_label(s) for k,s in specs.items()}}
    roles={**{k:"底盘" if k in CLASSES else "构筑对照" for k in CASES},
           **{k:"EGW对照" if s.source=="EGW" else "官方子职" for k,s in specs.items()}}
    lane_id={v:k for k,v in CN.items()}
    from .deployment_ex import published_certificates
    ledger=folder/"deployment-ex.csv"
    level_proofs,stage_proofs,certified=published_certificates(ledger)
    maps={};saved={};tier_ex=set(certified)
    for file,axis,n in (("levels.csv","等级",20),("tiers.csv","Tier",4)):
        src=(folder/file).read_bytes()
        reader=csv.DictReader(io.StringIO(src.decode("utf-8-sig")))
        columns=reader.fieldnames or []
        rank_headers=[name for name in (RANK_COLUMN,"暂行档") if name in columns]
        if len(rank_headers)!=1 or KI not in columns:
            raise ValueError(f"{file} 缺少唯一的 DPR 档位列或未舍入百分比")
        old_rank=rank_headers[0]
        columns=[name for name in columns if name not in ("DPR量尺版本","档线状态")]
        column=columns.index(old_rank)
        columns[column:column+1]=[RANK_COLUMN,"DPR量尺版本","档线状态"]
        if "条件EX见证" not in columns:columns.append("条件EX见证")
        rows=list(reader); vals={}
        for r in rows:
            k=r["身份"]; pos=int(r[axis]); lane=lane_id[r["分项"]]; key=(k,pos,lane)
            if key in vals:raise ValueError(("duplicate",key))
            stage=int(r["Tier"])
            if axis=="等级" and (not 1<=pos<=20 or tier(pos)!=stage):
                raise ValueError(f"{file} 中 {pos} 级与 T{stage} 不符")
            score=float(r[KI])
            ordinary=grade(lane,score,stage)
            legacy_ex=r.pop(old_rank)=="EX" and not ledger.exists()
            r[RANK_COLUMN]="EX" if legacy_ex else ordinary
            if axis=="Tier" and key in certified:r[RANK_COLUMN]="EX"
            if axis=="Tier" and r[RANK_COLUMN]=="EX":tier_ex.add(key)
            proofs=stage_proofs if axis=="Tier" else level_proofs
            r["条件EX见证"]=proofs.get((k,pos,r["分项"]),"")
            r["DPR量尺版本"]=DPR_SCALE_VERSION
            r["档线状态"]=BAND_STATUS[lane.rsplit("_",1)[-1]]
            vals[key]=(score,float(r["底盘未舍入%"]))
        if set(vals)!={(k,i,l) for k in ids for i in range(1,n+1) for l in LANES}:
            raise ValueError(("missing cells",file))
        maps[axis]=vals;saved[file]=(src,columns,rows)
    for (k,t,l),v in maps["Tier"].items():
        a,b=TIER_LEVELS[t-1]
        for j in (0,1):
            if mean(maps["等级"][k,i,l][j] for i in range(a,b+1))!=v[j]:
                raise ValueError(("level/Tier mismatch",k,t,l))
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        stage=Path(tmp)
        for file,(original,keys,rows) in saved.items():
            with (stage/file).open("w",encoding="utf-8-sig",newline="") as fp:
                wr=csv.DictWriter(fp,keys,lineterminator="\n")
                wr.writeheader();wr.writerows(rows)
        render(stage,maps["Tier"],ids,roles,specs,coarse,samples,seed,tier_ex,stage_proofs,
               has_careers=all((folder/p).is_file() for p in CAREER_FILES),has_area=(folder/"area-assumptions.csv").is_file())
        if any((folder/f).read_bytes()!=data[0] for f,data in saved.items()):
            raise ValueError("重查档位时输入已发生变化")
        for f in stage.iterdir():
            dest=folder/f.name
            if not dest.exists() or f.read_bytes()!=dest.read_bytes():os.replace(f,dest)
    print(f"全样本已重查 {len(maps['等级'])} 个逐级分项和 {len(maps['Tier'])} 个阶段分项。")


def regrade_published(out, coarse=256, samples=8192, seed=7313621):
    """Validate both mirrors of a publication before replacing any grade file."""
    from ..__main__ import regrade

    out=Path(out)
    if not (out/"official").is_dir():
        regrade(out)
        return
    inputs=("levels.csv","tiers.csv","official/levels.csv","official/tiers.csv")
    originals={name:(out/name).read_bytes() for name in inputs}
    proof="official/deployment-ex.csv"
    if (out/proof).is_file():originals[proof]=(out/proof).read_bytes()
    for path in (*CAREER_FILES,"area-assumptions.csv"):
        f=out/"official"/path
        if f.is_file():originals["official/"+path]=f.read_bytes()
    with tempfile.TemporaryDirectory(dir=out) as directory:
        stage=Path(directory)
        (stage/"official").mkdir()
        for name,contents in originals.items():
            (stage/name).write_bytes(contents)
        regrade_corpus(stage,coarse,samples,seed)
        regrade(stage)
        files=[*inputs,"ranks.md","official/ranks.md","official/ceilings.md"]
        archive=out/"official"
        supporting=[archive/"profiles.csv.gz",archive/"sources.csv"]
        with (archive/"tiers.csv").open(encoding="utf-8-sig",newline="") as stream:
            actors="本体加权有效HP" in next(csv.reader(stream))
        if actors and all(path.exists() for path in supporting):
            from dpr.review_evidence import generate
            generate(stage,archive)
            files.extend(p.relative_to(stage) for p in sorted((stage/"official/review-evidence").glob("*.md")))
        if (archive/"deployment-update.csv").exists():
            save_deployment_comparison(out,stage)
            files.append("official/deployment-update.csv")
        if any((out/name).read_bytes()!=contents for name,contents in originals.items()):
            raise ValueError("重查过程中有测算表被更新，请使用最新数值重试")
        for name in files:
            generated=stage/name
            dest=out/name
            if not dest.exists() or dest.read_bytes()!=generated.read_bytes():
                dest.parent.mkdir(parents=True,exist_ok=True)
                os.replace(generated,dest)


def save_previous_comparison(out,stage):
    previous=out/"tiers.csv"
    if not previous.exists():return
    latest=stage/"tiers.csv"
    labels=("职业","Tier","分项")
    def old_table(path,field):
        with path.open(encoding="utf-8-sig",newline="") as f:
            return {tuple(r[k] for k in labels):float(r[field]) for r in csv.DictReader(f)}
    compare=out/"official/base-comparison.csv"
    old=old_table(compare,"上轮未舍入%") if compare.exists() else old_table(previous,KI)
    new=old_table(latest,KI)
    if set(old)!=set(new):raise ValueError("校准前后底盘范围不一致")
    handle,wr=csvopen(stage/"official/base-comparison.csv",[*labels,"上轮未舍入%","本轮未舍入%","差值pp"])
    for key,val in new.items():wr.writerow([*key,repr(old[key]),repr(val),repr(val-old[key])])
    handle.close()


def save_deployment_comparison(previous, stage):
    """Compare against the recorded pre-deployment measurement, also on a regrade."""
    previous=Path(previous)/"official"
    target=Path(stage)/"official"
    if not (previous/"tiers.csv").exists():return
    path=previous/"deployment-update.csv"
    def key(r):return (r["身份"],r["Tier"],r["分项"])
    with (path if path.exists() else previous/"tiers.csv").open(encoding="utf-8-sig",newline="") as f:
        old={key(r):(r.get("补测前未舍入%",r.get(KI)),r.get("补测前档位",r.get(RANK_COLUMN,r.get("暂行档"))))
             for r in csv.DictReader(f)}
    cols=["身份","范围","职业","子职／底盘","Tier","分项","补测前未舍入%","补测前档位",
          "本轮未舍入%","本轮档位","数值差pp","本体加权有效%","部署加权有效%","额外部署机会净增pp","条件EX见证"]
    file,writer=csvopen(target/"deployment-update.csv",cols)
    try:
        with (target/"tiers.csv").open(encoding="utf-8-sig",newline="") as f:
            for r in csv.DictReader(f):
                before,letter=old.get(key(r),("",""))
                writer.writerow([*(r[n] for n in cols[:6]),before,letter,r[KI],r[RANK_COLUMN],
                    repr(float(r[KI])-float(before)) if before else "",
                    *(r[n] for n in cols[-4:])])
    finally:file.close()


def publish_corpus(cache_by_class,out,coarse,samples,seed):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        stage=Path(tmp);write_all(cache_by_class,stage,coarse,samples,seed)
        save_previous_comparison(out,stage)
        from dpr.tarrasque_melee import export as export_melee
        from dpr.tarrasque_reference import generate as export_burst, audit as audit_burst
        export_melee(stage/"official/tarrasque-melee.csv")
        export_burst(stage)
        audit_burst(stage)
        from .deployment_ex import write_records
        write_records(stage/"official/deployment-ex.csv",stage/"official/profiles.csv.gz",stage/"official/deployment-profiles.csv.gz")
        regrade_published(stage,coarse,samples,seed)
        save_deployment_comparison(out,stage)
        for f in sorted(stage.rglob("*")):
            if f.is_file():
                target=out/f.relative_to(stage);target.parent.mkdir(parents=True,exist_ok=True)
                os.replace(f,target)
    print("已复核完整对象与六项覆盖并发布。")

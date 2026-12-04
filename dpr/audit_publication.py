"""Read-only audit of the DPR publication. Run: python -m dpr.audit_publication --out DIR

DIR may contain the official/ directory or be that directory. No dice are rolled
and no results, caches, ranks, or repository files are written.
"""
import argparse
import csv
import gzip
import hashlib
import math
import re
import sys
from array import array
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from dpr.resource_matrix.model import CASES, CLASSES, CN, LANES, ROOT, TIER_LEVELS, targets, tier
from dpr.resource_matrix.rank_bands import (BAND_STATUS, CALIBRATED_PEAKS, DPR_SCALE_VERSION,
                                           RAW_EX_SCREEN_PERCENT, REFERENCE_OPENINGS, bands_for, grade, verified_opening_cutoff)
from dpr.resource_matrix.subclasses.catalog import SUPERSEDED, catalog
from dpr.area_conditions import CONDITIONS, CONDITION_NAMES, condition_distribution, no_deployment_scope, probability_records
from dpr.resource_matrix.subclasses.paladin_paths import (
    career_label, career_shares, control_builds, decode_career_label, encode_build,
    reference_build, sheet_path, split_build,
)


SCORE="查档用未舍入%"
RANK="DPR评级"
ACTOR=("本体加权有效HP","部署加权有效HP","本体加权有效%","部署加权有效%","无额外部署机会%","额外部署机会净增pp")
VIEWS=("N","own","build","item","ally","A","X0","Xs","Xt","sacrifice")
DVIEWS=("N","own","A","Xt","sacrifice")
PARTS=("本体原始HP","部署原始HP","本体有效HP","部署有效HP","本体可归因%","部署可归因%")
VIEW_TOTALS=("原始DPR","有效DPR","有效%","可归因%")
LANE_BY_NAME={v:k for k,v in CN.items()}
OPTIONS={"基准配置":"ordinary","塑能专家":"evocation","咒法专家":"conjuration","咒火专家":"spellfire",
         "怒雷破":"fury","变化专家":"transmutation","契约追寻者／暗影诱捕者":"shadow_pact","契约追寻者／妖精咒虐者":"fey_pact"}
EPICS={"咒能爆发之恩惠":"overload","学派宗师之恩惠（幻术·拟像）":"simulacrum","学派宗师之恩惠（变化·创造魔卫）":"magen"}
SCOPES={"常态":"","拟像":"simulacrum","异界誓缚":"binding","异界誓盟":"ally","异界之门":"gate",
        "拟像（七环制作）":"sim_spell","拟像（幻术恩惠制作）":"sim_boon",
        "拟像（九环祈愿）":"sim_wish","拟像（进阶神圣干预）":"sim_intervention",
        "拟像（七环卷轴）":"sim_scroll","拟像（祈愿卷轴）":"sim_wish_scroll",
        "固化形态":"form","既有圣居阵地":"hallow_site","当日神圣干预":"intervention","队友治疗祷言":"prayer"}
SCOPES.update({visible:key for key,visible in CONDITION_NAMES.items()})
SCOPES["事先造好的电魔卫"]="magen"
from dpr.resource_matrix.subclasses.artificer_elements import LABEL as ELEMENT_LABEL,TIMING,TIMING_NAMES
SCOPES.update({visible:key for key,visible in TIMING_NAMES.items()})
ELEMENT_TIMES=frozenset(TIMING_NAMES)
PROB_COLUMNS=("中央出现率","稀少出现率","丰富出现率","极限出现率")
ENVIRONMENTS=("base","scarce","rich","extreme")
TOL=1e-9


class AuditError(ValueError):
    pass


def require(ok,key,msg):
    if not ok:raise AuditError(f"{key}: {msg}")


def equal(actual,expected,key):
    if not math.isclose(actual,expected,rel_tol=2e-12,abs_tol=TOL):
        raise AuditError(f"{key}: published {actual:.16g}, reconstructed {expected:.16g}")


def number(row,col):
    try:v=float(row[col])
    except (TypeError,ValueError,KeyError) as exc:raise AuditError(f"{row.get('身份')}: invalid {col} = {row.get(col)!r}") from exc
    require(math.isfinite(v),row.get("身份"),f"nonfinite {col}")
    return v


def within(v,low,high,key):
    require(low-TOL<=v<=high+TOL,key,f"{v} outside [{low}, {high}]")
    return v


def rows(path,columns=()):
    opener=gzip.open if path.suffix==".gz" else open
    with opener(path,"rt",encoding="utf-8-sig",newline="") as stream:
        reader=csv.DictReader(stream);names=reader.fieldnames or []
        require(len(names)==len(set(names)),path.name,"duplicate column names")
        missing=set(columns)-set(names)
        require(not missing,path.name,f"missing columns {sorted(missing)}")
        for line,row in enumerate(reader,2):
            require(None not in row and (not names or row[names[-1]] is not None),f"{path.name}:{line}","wrong number of CSV cells")
            yield row


def unique(table,key,value,description):
    require(key not in table,key,f"duplicate {description}")
    table[key]=value


def same_keys(actual,expected,desc):
    a=set(actual);e=set(expected)
    require(a==e,desc,f"missing {sorted(e-a,key=str)[:4]}, extra {sorted(a-e,key=str)[:4]}")


def key_of(r,axis="等级"):
    name=r["分项"];require(name in LANE_BY_NAME,r["身份"],f"unknown lane {name}")
    return r["身份"],int(r[axis]),LANE_BY_NAME[name]


@lru_cache(None)
def cfg_name(label):
    general,marked,description=label.partition("〔")
    base,_,extra=general.partition("＋")
    require(base in OPTIONS and (not extra or extra in EPICS),label,"unknown build")
    option=OPTIONS[base]+("+"+EPICS[extra] if extra else "")
    if not marked:return option
    require(description.endswith("〕") and description.count("〕")==1,label,"invalid weapon path label")
    if description[:-1]==ELEMENT_LABEL:return encode_build(option,"elements")
    try:career=decode_career_label(description[:-1])
    except (KeyError,StopIteration,ValueError) as exc:raise AuditError(f"unknown weapon path {label}") from exc
    return encode_build(option,career)


def scope_of(label):
    bits=label.split("＋")
    require(all(b in SCOPES for b in bits) and len(bits)==len(set(bits)),label,"unknown/duplicate deployment")
    require("常态" not in bits or len(bits)==1,label,"ordinary combined with another source")
    s=frozenset(SCOPES[b] for b in bits if SCOPES[b])
    require(len(s & ELEMENT_TIMES)<=1,label,"two exclusive elemental clock states")
    require(len(s-CONDITIONS-ELEMENT_TIMES-{"intervention","prayer"})<=1 and not {"intervention","prayer"}<=s,label,"nonexclusive deployment")
    if s & ELEMENT_TIMES:
        require(all(term.startswith("sim") or term=="magen" for term in s-ELEMENT_TIMES-CONDITIONS),label,"impossible elemental co-deployment")
    require(not {"sim_intervention","intervention"}<=s,label,"same Divine Intervention spent twice")
    require(len(s & {"ring_arcanum","ring_other_arcanum","ring_mastery","ring_other_mastery"})<=1,
            label,"two mutually exclusive fixed eighth-level spell choices")
    return s


def view_columns(names,parts):
    return tuple(v+k for v in names for k in parts)


class Publication:
    def __init__(self,folder,legacy=False):
        self.folder=folder;self.legacy=legacy
        self.specs={s.key:s for s in catalog()}
        if legacy:
            declared={r["身份"] for r in rows(folder/"sources.csv",("身份",))}
            archive={s.key:s for s in catalog(include_superseded=True)}
            if "Fighter/Sorrow Knight/DnDBeyondDrops" not in declared:
                self.specs.pop("Fighter/Sorrow Knight/DnDBeyondDrops",None)
                old="Warlock/The Celestial/XGE"
                if old in archive:self.specs[old]=archive[old]
            self.specs.update({k:archive[k] for k in SUPERSEDED if k in declared and k in archive})
        self.roles={**{k:"底盘" if k in CLASSES else "构筑对照" for k in CASES},
                    **{k:"EGW对照" if s.source=="EGW" else "官方子职" for k,s in self.specs.items()}}
        self.totals=(len(self.roles)*120,len(self.roles)*24,sum(s.source!="EGW" for s in self.specs.values())*24)
        self.levels={};self.stages={};self.names={};self.adoption=defaultdict(dict)
        self.profiles={};self.level_views={};self.group_scopes={};self.screen={}
        self.stage_ex={};self.level_ex={};self.certified=set();self.n_deploy=0
        self.sizes={(lv,lane):t["hp"]*t["count"] for (lv,lane),t in targets().items()}
        self.old_source_counts={}

    def subjects(self):
        got={}
        for r in rows(self.folder/"sources.csv",("身份","正式来源","结构化源文件","逐项判定依据","已核对的生效等级与特性")):
            who=r["身份"];s=self.specs.get(who)
            require(s is not None,who,"not a published canonical subclass")
            expected=s.source_file
            require(r["结构化源文件"].replace("\\","/")==expected and (ROOT/expected).is_file(),who,"invalid source path")
            require(r["正式来源"]==s.source and r["来源类型"]==self.roles[who] and r["职业"]==CLASSES[s.cls],who,"wrong book, category or class")
            require(r["已核对的生效等级与特性"]==" / ".join(f"{lv} {f['name']}" for lv,f in s.features),who,"feature manifest differs from published source")
            require(bool(r["逐项判定依据"].strip()),who,"empty subclass audit")
            equal(int(r["与底盘相等阶段格"])+int(r["已测差量阶段格"]),24,who)
            unique(got,who,(int(r["与底盘相等阶段格"]),int(r["已测差量阶段格"])),"source")
        same_keys(got,self.specs,"sources.csv");self.old_source_counts=got
        require(len(self.roles)*120==self.totals[0] and sum(v=="官方子职" for v in self.roles.values())*24==self.totals[2],"source census","subject counts disagree with the selected publication scope")

    def axes(self):
        shared=("身份","范围","Tier","分项",SCORE,RANK,"DPR量尺版本","档线状态","底盘未舍入%","与当前底盘差pp","子职／底盘")
        for is_stage,axis,filename,table in ((False,"等级","levels.csv",self.levels),(True,"Tier","tiers.csv",self.stages)):
            extra=() if self.legacy else (*ACTOR,"条件EX见证")
            for r in rows(self.folder/filename,(*shared,axis,*extra)):
                k=key_of(r,axis);who,pos,lane=k;t=int(r["Tier"])
                require(who in self.roles and self.roles[who]==r["范围"],k,"unknown identity or category")
                require(1<=pos<=(4 if is_stage else 20) and (is_stage or t==tier(pos)),k,"wrong level/tier")
                require(r["DPR量尺版本"]==DPR_SCALE_VERSION and r["档线状态"]==BAND_STATUS[lane.split("_")[-1]],k,"scale mismatch")
                if who in self.specs:require(r["来源"]==self.specs[who].source,k,"wrong source")
                label=self.names.setdefault(who,r["子职／底盘"]);require(label==r["子职／底盘"],k,"identity display changed")
                val=number(r,SCORE);par=number(r,"底盘未舍入%")
                within(val,0,100/3 if lane.endswith("sustained") else 100,k)
                equal(number(r,"与当前底盘差pp"),val-par,k)
                require(r[RANK]=="EX" or r[RANK]==grade(lane,val,t),k,"ordinary letter disagrees with full precision")
                if not self.legacy:
                    a=[number(r,col) for col in ACTOR]
                    for x in a[:5]:within(x,0,math.inf,k)
                    equal(a[2]+a[3],val,(k,"attribution"));equal(val-a[4],a[5],(k,"deployment delta"))
                    if not is_stage:
                        for i in (0,1):equal(a[i],a[2+i]*self.sizes[pos,lane]/100,(k,ACTOR[i]))
                unique(table,k,r,filename)
            same_keys(table,((who,i,l) for who in self.roles for i in range(1,(4 if is_stage else 20)+1) for l in LANES),filename)
        require((len(self.levels),len(self.stages),sum(r["范围"]=="官方子职" for r in self.stages.values()))==self.totals,"axes","wrong coverage")
        for (who,lv,lane),r in self.levels.items():
            origin=self.specs[who].cls if who in self.specs else who
            equal(number(r,"底盘未舍入%"),number(self.levels[origin,lv,lane],SCORE),(who,lv,lane,"actual parent"))

    def weights(self):
        for r in rows(self.folder/"adoption.csv",("身份","等级","固定配置","采用权重")):
            k=(r["身份"],int(r["等级"]));w=within(number(r,"采用权重"),0,1,k)
            ident=self.levels.get((*k,LANES[0]))
            require(ident is not None and r["来源"]==ident["来源"] and r["职业"]==ident["职业"] and
                    r["对象"]==ident["子职／底盘"],k,"adoption identity or source differs from measured cell")
            unique(self.adoption[k],r["固定配置"],w,"adoption")
        same_keys(self.adoption,((who,lv) for who in self.roles for lv in range(1,21)),"adoption.csv")
        from dpr.resource_matrix.subclasses.adoption import probabilities
        for (who,lv),mix in self.adoption.items():
            equal(math.fsum(mix.values()),1,(who,lv,"adoption sum"))
            require(any(cfg_name(label)=="ordinary" for label in mix),(who,lv),"missing ordinary configuration")
            if not self.legacy:
                sp=self.specs.get(who)
                cls="EldritchKnight" if sp and sp.name=="Eldritch Knight" else sp.cls if sp else who
                refs=probabilities(cls,lv,sp)
                same_keys((cfg_name(a) for a in mix),refs,(who,lv,"published choices"))
                require(len(mix)==len(refs),(who,lv),"duplicate public labels for one fixed build")
                for a,w in mix.items():
                    equal(w,refs[cfg_name(a)],(who,lv,a))
                    element=cls=="Artificer" and lv>=10 and split_build(cfg_name(a))[1]=="elements"
                    require(("〔" in a)==(cls=="Paladin" or element),(who,lv,a),"missing or spurious fixed career")
                    if cls=="Paladin":
                        career=split_build(cfg_name(a))[1]
                        require(a.endswith("〔"+career_label(career,sp,lv)+"〕"),(who,lv,a),"mismatched rune or career")

    def _screen(self,source,k,view,config,name,raw):
        who,lv,lane=k;kind=lane.split("_")[-1];pct=100*raw/self.sizes[lv,lane]
        if pct<RAW_EX_SCREEN_PERCENT[kind]:return
        key=(source,who,tier(lv),lane)
        item=self.screen.setdefault(key,[0,set(),None,None])
        item[0]+=1;item[1].add(lv);peak=(pct,lv,view,config,name,raw)
        views=DVIEWS if source=="逐部署原始送验" else VIEWS
        cheap=(views.index(view),lv,config,name)
        if item[2] is None or pct>item[2][0]:item[3]=cheap
        elif pct==item[2][0]:item[3]=min(item[3],cheap)
        if item[2] is None or peak>item[2]:item[2]=peak

    def measured_profiles(self):
        ph=("身份","等级","分项","配置","中央权重","条件未舍入%","稀少%","丰富%","抽样误差参照pp")
        cols=view_columns(VIEWS,VIEW_TOTALS)
        final_cols=() if self.legacy else (*ACTOR[2:],*view_columns(VIEWS,PARTS))
        partial=defaultdict(list)
        for r in rows(self.folder/"profiles.csv.gz",(*ph,*cols,*final_cols)):
            k=key_of(r);who,lv,lane=k;cfg=r["配置"];pk=(*k,cfg)
            require(k in self.levels and cfg in self.adoption[who,lv],pk,"profile not in census")
            w=number(r,"中央权重");equal(w,self.adoption[who,lv][cfg],pk)
            vals=[number(r,col) for col in ("条件未舍入%","稀少%","丰富%","抽样误差参照pp")]
            for v in vals[:3]:within(v,0,100/3 if lane.endswith("sustained") else 100,pk)
            own=[] if self.legacy else [number(r,col) for col in ACTOR[2:]]
            if own:
                equal(own[0]+own[1],vals[0],pk);equal(own[2]+own[3],vals[0],pk)
            views=[];parts=[]
            for n in VIEWS:
                raw,hp,pct,credited=(number(r,n+c) for c in VIEW_TOTALS)
                within(hp,0,raw,pk);equal(pct,100*hp/self.sizes[lv,lane],(pk,n))
                within(pct,0,100/3 if lane.endswith("sustained") else 100,(pk,n));within(credited,0,100,(pk,n))
                views.extend((raw,hp,pct,credited))
                self._screen("全表原始送验",k,n,cfg,r[n+"路线"],raw)
                if own:
                    a=[number(r,n+c) for c in PARTS]
                    validate_parts(a,pk,self.sizes[lv,lane],lane)
                    for act,req in ((a[0]+a[1],raw),(a[2]+a[3],hp),(a[4]+a[5],credited)):equal(act,req,(pk,n))
                    if n in DVIEWS:parts.extend(a)
            unique(self.profiles,pk,array("d",[w,*vals,*own,*parts]),"profiles")
            partial[k].append((w,array("d",views)))
        for k,level_row in self.levels.items():
            who,lv,lane=k;weights=self.adoption[who,lv]
            profiles=[]
            for cfg,w in weights.items():
                p=self.profiles.get((*k,cfg));require(p is not None,(*k,cfg),"missing profile")
                profiles.append((w,p))
            labels=(SCORE,"配置稀少%","配置丰富%","抽样误差参照pp")+(() if self.legacy else ACTOR[2:])
            for i,c in enumerate(labels,1):
                equal(math.fsum(w*p[i] for w,p in profiles),number(level_row,c),(k,c))
            self.level_views[k]=array("d",(math.fsum(w*a[i] for w,a in partial[k]) for i in range(4*len(VIEWS))))
            if not self.legacy:
                by_code={cfg_name(cfg):(w,self.profiles[(*k,cfg)][1]) for cfg,w in weights.items()}
                ev=[(w,x,by_code[reference_build(code)]) for code,(w,x) in by_code.items()
                    if split_build(code)[0].partition("+")[0]=="evocation"]
                p=math.fsum(w for w,x,(room,y) in ev)
                equal(number(level_row,"塑能采用率"),p,(k,"evocation adoption"))
                contribution=math.fsum(w*(x-y) for w,x,(room,y) in ev)
                equal(number(level_row,"塑能净贡献pp"),contribution,(k,"fixed career and epic evocation effect"))
                if p:
                    for col,expected in (("有塑能条件%",math.fsum(w*x for w,x,_ in ev)/p),
                                         ("无塑能条件%",math.fsum(w*y for w,_,(_,y) in ev)/p)):
                        equal(number(level_row,col),expected,(k,col))
                else:require(not level_row["有塑能条件%"] and not level_row["无塑能条件%"],k,"empty evocation cohort has an estimate")
                equal(number(level_row,"塑能采用半量%"),number(level_row,SCORE)-.5*contribution,(k,"evocation half"))
                raised=math.fsum(min(room,w*.5)*(x-y) for w,x,(room,y) in ev)
                equal(number(level_row,"塑能采用1.5倍%"),number(level_row,SCORE)+raised,(k,"evocation one and a half"))

    def deployments(self):
        cols=("身份","等级","分项","固定构筑","构筑采用率","部署条件",*PROB_COLUMNS,
              "条件加权有效%","本体有效%","部署有效%","同构筑无额外机会%","对该构筑净增pp",
              "稀少条件%","丰富条件%",*view_columns(DVIEWS,PARTS))
        grouped={}
        for r in rows(self.folder/"deployment-profiles.csv.gz",cols):
            k=key_of(r);who,lv,lane=k;cfg=r["固定构筑"];pk=(*k,cfg)
            p=self.profiles.get(pk);require(p is not None,pk,"deployment without build profile")
            self.n_deploy+=1;equal(number(r,"构筑采用率"),p[0],pk)
            name=r["部署条件"];scope=scope_of(name)
            weight=tuple(within(number(r,c),0,1,pk) for c in PROB_COLUMNS)
            g=grouped.setdefault(pk,ScopeTotals())
            val=number(r,"条件加权有效%");own=number(r,"本体有效%");unit=number(r,"部署有效%")
            scarce=number(r,"稀少条件%");rich=number(r,"丰富条件%")
            for v in (val,own,unit,scarce,rich):
                within(v,0,100/3 if lane.endswith("sustained") else 100,pk)
            equal(own+unit,val,pk);preserved=number(r,"同构筑无额外机会%")
            unique(g.scopes,scope,(*weight,val,preserved),(pk,"deployment state"))
            equal(val-preserved,number(r,"对该构筑净增pp"),pk)
            if no_deployment_scope(scope)==scope and ELEMENT_LABEL not in cfg:
                equal(val,preserved,(pk,"same terrain and spell selection without deployment"))
            g.sums[-1]+=weight[0]*preserved
            for i,x in enumerate((weight[0]*val,weight[1]*scarce,weight[2]*rich,weight[0]*own,weight[0]*unit)):
                g.sums[i]+=x
            for i,n in enumerate(DVIEWS):
                parts=tuple(number(r,n+suffix) for suffix in PARTS)
                validate_parts(parts,(pk,name,n),self.sizes[lv,lane],lane)
                self._screen("逐部署原始送验",k,n,cfg+"／"+name,r[n+"路线"],parts[0]+parts[1])
                if i<3:
                    for j,x in enumerate(parts):g.sums[5+6*i+j]+=weight[0]*x
                elif weight[3]>0:
                    # Extreme views select the highest payable effective damage;
                    # they do not average the rare setups back into it.
                    damage=parts[2]+parts[3];old,values=g.extreme[n]
                    if damage>old+TOL:g.extreme[n]=(damage,{parts})
                    elif abs(damage-old)<=TOL:values.add(parts)
        from dpr.resource_matrix.subclasses.deployment import preparation
        configs={}
        for pk,p in self.profiles.items():
            who,lv,lane,cfg=pk;g=grouped.get(pk)
            if not g:
                equal(p[1],p[7],(pk,"unreported deployment gain"))
                continue
            require(frozenset() in g.scopes and len(g.scopes)>1,pk,"incomplete conditional states")
            config_key=(who,lv,cfg)
            if config_key not in configs:
                sp=self.specs.get(who);cls=sp.cls if sp else who
                if sp and sp.name=="Eldritch Knight":cls="EldritchKnight";sp=None
                configs[config_key]=preparation(cls,lv,sp,cfg_name(cfg))
            allowed=set().union(*g.scopes)
            for state,details in g.scopes.items():
                if allowed & ELEMENT_TIMES:
                    require(ELEMENT_LABEL in cfg and lv>=10,pk,"element deployment without the fixed career")
                    anchors=[frozenset((TIMING[i,0,False],)) for i in (1,2)]
                    require(all(a in g.scopes for a in anchors),pk,"missing cold first/second encounter")
                    phase=next((w for (w,lead,keep),code in TIMING.items() if code in state),None)
                    expect=g.scopes[anchors[phase-1]][4] if phase else math.fsum(g.scopes[a][4] for a in anchors)/2
                    equal(details[5],expect,(pk,state,"same encounter with no warning and no prior bodies"))
                    continue
                anchor=no_deployment_scope(state)
                require(anchor in g.scopes,(pk,state),"missing same terrain and selection without deployment")
                equal(details[5],g.scopes[anchor][4],(pk,state,"conditional counterfactual"))
            equal(g.sums[-1],p[7],(pk,"no deployment under the actual terrain and fixed choices"))
            for i,env in enumerate(ENVIRONMENTS):
                expected=defaultdict(float)
                prep=configs[config_key]
                terrain=condition_distribution(prep.owner,allowed,env,lane) if allowed & CONDITIONS else {frozenset():1.}
                for state,m in prep[env].items():
                    for world,q in terrain.items():expected[frozenset(state & allowed)|world]+=m*q
                equal(math.fsum(x[i] for x in g.scopes.values()),1.,(pk,env,"deployment sum"))
                for state in set(expected)|set(g.scopes):
                    equal(g.scopes.get(state,(0.,)*4)[i],expected.get(state,0.),(pk,env,state))
            for got,want in zip(g.sums[:5],(p[1],p[2],p[3],p[5],p[6])):equal(got,want,(pk,"deployment aggregation"))
            for i,n in enumerate(DVIEWS):
                have=p[9+6*i:15+6*i]
                if i<3:
                    for j,x in enumerate(have):equal(g.sums[5+6*i+j],x,(pk,n,PARTS[j]))
                else:
                    peak,alternatives=g.extreme[n]
                    equal(have[2]+have[3],peak,(pk,n,"peak effective HP"))
                    require(any(all(math.isclose(a,b,rel_tol=2e-12,abs_tol=TOL) for a,b in zip(have,choice))
                                for choice in alternatives),pk,f"{n} joins actors from incompatible extreme states")
        require(bool(grouped),"deployment-profiles.csv.gz","missing every conditional group")
        self.group_scopes=len(grouped)

    def area_assumptions(self):
        expected={(row[0],row[2]):row for row in probability_records()}
        seen={}
        cols=("条件代码","公开名称","持有人或时点","适用分母","稀少份额","中央份额","丰富份额")
        for r in rows(self.folder/"area-assumptions.csv",cols):
            k=(r[cols[0]],r[cols[2]])
            require(k in expected,k,"unknown terrain or level-specific access")
            known=expected[k]
            require(tuple(r[c] for c in cols[:4])==tuple(known[:4]),k,"wrong owner or probability denominator")
            for c,p in zip(cols[4:],known[4:]):equal(number(r,c),p,(k,c))
            unique(seen,k,True,"area assumption")
        same_keys(seen,expected,"area-assumptions.csv")

    def phase_means(self):
        fields={SCORE:SCORE,"底盘未舍入%":"底盘未舍入%","塑能净贡献pp":"塑能净贡献pp",
                "塑能采用半量%":"塑能采用半量%","塑能采用1.5倍%":"塑能采用1.5倍%",
                "误差参照pp":"抽样误差参照pp","稀少%":"配置稀少%","丰富%":"配置丰富%"}
        if not self.legacy:fields.update({c:c for c in ACTOR})
        inherited=Counter()
        for k,r in self.stages.items():
            who,t,lane=k;low,high=TIER_LEVELS[t-1];n=high-low+1
            keys=[(who,lv,lane) for lv in range(low,high+1)]
            for out,inp in fields.items():
                val=math.fsum(number(self.levels[x],inp) for x in keys)/n
                equal(number(r,out),val,(k,out))
            for i,col in enumerate(view_columns(VIEWS,VIEW_TOTALS)):
                equal(number(r,col),math.fsum(self.level_views[x][i] for x in keys)/n,(k,col))
            if all(float(self.levels[x][SCORE])==float(self.levels[x]["底盘未舍入%"]) for x in keys):inherited[who]+=1
        for who,(same,different) in self.old_source_counts.items():
            require(inherited[who]==same,(who,"sources.csv"),"inherited cell count disagrees with all levels")

    def paladin_careers(self):
        people={"Paladin",*(k for k,s in self.specs.items() if s.cls=="Paladin")}
        environments=("central","low","high");columns=("中央份额","低双持情形份额","高双持情形份额")
        shares={}
        for who in people:
            spec=self.specs.get(who)
            for lv in range(1,21):
                central={}
                for cfg,w in self.adoption[who,lv].items():
                    title=cfg.partition("〔")[2].removesuffix("〕")
                    central[title]=central.get(title,0.)+w
                mixes=[career_shares(lv,spec,v) for v in environments]
                for code in set().union(*mixes):
                    title=career_label(code,spec,lv)
                    expected=tuple(m.get(code,0.) for m in mixes)
                    equal(central[title],expected[0],(who,lv,title,"joint adoption marginal"))
                    shares[who,tier(lv),lv,title]=expected
            for t,(lo,hi) in enumerate(TIER_LEVELS,1):
                paths={p for k,t0,lv,p in shares if k==who and t==t0 and lv}
                for path in paths:
                    coords=[shares.get((who,t,lv,path),(0.,0.,0.)) for lv in range(lo,hi+1)]
                    shares[who,t,0,path]=tuple(math.fsum(x)/len(coords) for x in zip(*coords))
        seen={}
        for r in rows(self.folder/"paladin-careers.csv",("身份","对象","来源","Tier","等级","固定成长路径",*columns)):
            who=r["身份"];t=int(r["Tier"]);lv=int(r["等级"] or 0);k=(who,t,lv,r["固定成长路径"])
            require(k in shares,k,"unmodeled career or row")
            representative=self.levels[who,lv or TIER_LEVELS[t-1][0],LANES[0]]
            require(r["对象"]==self.names[who] and r["来源"]==representative["来源"],k,"wrong career source")
            for c,x in zip(columns,shares[k]):equal(number(r,c),x,(k,c))
            unique(seen,k,True,"Paladin path")
        same_keys(seen,shares,"paladin-careers.csv")

        controls={}
        timing=("常规路线","常规动作与资源","追加路线","追加动作与资源","含支援极限路线","含支援极限动作与资源")
        for r in rows(self.folder/"paladin-career-controls.csv",("身份","来源","Tier","等级","分项","固定配置","中央采用率","条件未舍入%",*timing)):
            who,lv,lane=key_of(r);name=r["固定配置"];key=(lv,lane,cfg_name(name))
            require(who=="Paladin" and r["来源"]=="XPHB" and tier(lv)==int(r["Tier"]) and lv>=13,key,"wrong control or source")
            require(name not in self.adoption["Paladin",lv],key,"control appears in actual adoption")
            require(all(r[c].strip() for c in timing if c.endswith("路线")),key,"control lacks a route")
            equal(number(r,"中央采用率"),0,key)
            value=within(number(r,"条件未舍入%"),0,100/3 if lane.endswith("sustained") else 100,key)
            unique(controls,key,value,"Paladin control")
        all_controls={(lv,l,code) for lv in range(1,21) for l in LANES
                      for code in control_builds(lv,{cfg_name(n) for n in self.adoption["Paladin",lv]})}
        same_keys(controls,all_controls,"paladin-career-controls.csv")
        source=("子职加权%","底盘加权%","同武器与专长配置底盘%","按子职武器份额重配底盘%",
                "同配置机制差pp","通用专长及恩惠份额差pp","武器路径份额差pp","合计差pp")
        values={}
        for lv in range(1,21):
            parent=self.adoption["Paladin",lv]
            labels={cfg_name(n):n for n in parent};by_path=defaultdict(dict)
            for code,n in labels.items():
                g,p=split_build(code);by_path[p][g]=parent[n]
            for lane in LANES:
                base={code:self.profiles["Paladin",lv,lane,n][1] for code,n in labels.items()}
                base.update({code:x for (v,l,code),x in controls.items() if v==lv and l==lane})
                for who in people:
                    actual=self.adoption[who,lv];entry=self.levels[who,lv,lane]
                    mechanical=feat=0.
                    for n,w in actual.items():
                        g,id_path=split_build(cfg_name(n));p=sheet_path(id_path)
                        matched=base[encode_build(g,p)]
                        prior=by_path[p] if p in by_path else by_path[p.removeprefix("late16_")]
                        eligible=[(encode_build(g0,p),a) for g0,a in prior.items() if encode_build(g0,p) in base]
                        rebased=math.fsum(a*base[code] for code,a in eligible)/math.fsum(a for code,a in eligible)
                        mechanical+=w*(self.profiles[who,lv,lane,n][1]-matched)
                        feat+=w*(matched-rebased)
                    score=number(entry,SCORE);parent_score=number(entry,"底盘未舍入%");sub=score-parent_score
                    values[who,tier(lv),lv,lane]=(score,parent_score,score-mechanical,score-mechanical-feat,
                                                   mechanical,feat,sub-mechanical-feat,sub)
        for who in people:
            for t,(lo,hi) in enumerate(TIER_LEVELS,1):
                for l in LANES:
                    city=[values[who,t,lv,l] for lv in range(lo,hi+1)]
                    values[who,t,0,l]=tuple(math.fsum(x)/len(city) for x in zip(*city))
        seen={}
        for r in rows(self.folder/"paladin-career-deltas.csv",("身份","对象","来源","Tier","等级","分项",*source)):
            who=r["身份"];t=int(r["Tier"]);lv=int(r["等级"] or 0);k=who,t,lv,LANE_BY_NAME[r["分项"]]
            require(k in values and r["对象"]==self.names[who],k,"wrong mechanism comparison")
            level=self.levels[who,lv or TIER_LEVELS[t-1][0],LANES[0]]
            require(r["来源"]==level["来源"],k,"wrong mechanism source")
            for c,x in zip(source,values[k]):equal(number(r,c),x,(k,c))
            equal(math.fsum(number(r,c) for c in source[4:7]),number(r,source[7]),(k,"closed decomposition"))
            unique(seen,k,True,"Paladin mechanism comparison")
        same_keys(seen,values,"paladin-career-deltas.csv")

    def ceilings(self):
        seen={}
        for r in rows(self.folder/"class-ceilings.csv",("职业","Tier","分项","官方子职","来源",SCORE)):
            cls=r["职业"];t=int(r["Tier"]);lane=LANE_BY_NAME[r["分项"]]
            candidates=[k for k,s in self.specs.items() if CLASSES[s.cls]==cls and self.roles[k]=="官方子职"]
            require(bool(candidates),(cls,t,lane),"unknown class")
            peak=max(number(self.stages[k,t,lane],SCORE) for k in candidates)
            winners=[k for k in candidates if self.names[k]==r["官方子职"] and self.specs[k].source==r["来源"]]
            require(len(winners)==1,(cls,t,lane),"ambiguous or nonofficial winner")
            winner=self.stages[winners[0],t,lane]
            equal(number(winner,SCORE),peak,(cls,t,lane,"ceiling"));equal(number(r,SCORE),peak,(cls,t,lane))
            for col,view in (("常规可归因%","N"),("追加可归因%","A"),("极限含支援可归因%","Xt")):
                equal(number(r,col),number(winner,view+"可归因%"),(cls,t,lane,col))
            unique(seen,(cls,t,lane),True,"class ceiling")
        same_keys(seen,((name,t,l) for name in CLASSES.values() for t in range(1,5) for l in LANES),"class ceilings")
        independent=self.folder/"ceiling-check.csv"
        if self.legacy or not independent.exists():return  # May be produced later by the independent seed run.
        first=[k for k in self.specs if self.roles[k]=="官方子职"]
        ek=next(k for k,s in self.specs.items() if s.name=="Eldritch Knight")
        selected=set()
        for t in range(1,5):
            for lane in LANES:
                kind=lane.rsplit("_",1)[-1]
                peak=max(number(self.stages[k,t,lane],SCORE) for k in first)
                combined=max(number(self.stages[k,t,l],SCORE) for k in first for l in LANES if l.endswith("_"+kind))
                for k in first:
                    v=number(self.stages[k,t,lane],SCORE)
                    if v==peak or v>=combined-.25 or (k==ek and t==4 and lane=="ranged_aoe"):selected.add((k,t,lane))
        checks={}
        for r in rows(independent,("身份","Tier","分项","主测未舍入%","独立种子复测%","差pp","复测种子","复测次数")):
            k=key_of(r,"Tier");require(k in selected,k,"noncandidate in independent measurement")
            base=number(r,"主测未舍入%");verify=number(r,"独立种子复测%")
            equal(base,number(self.stages[k],SCORE),k);equal(verify-base,number(r,"差pp"),k)
            within(verify,0.,100/3 if k[-1].endswith("sustained") else 100,k)
            require(int(r["复测种子"])==394221 and int(r["复测次数"])==32768,k,"independent seed/sample mismatch")
            unique(checks,k,True,"independent high-water mark")
        same_keys(checks,selected,"independent ceiling census")

    def ex_evidence(self):
        manifest={};screens=set();direct=set();inherited=[]
        lcerts=defaultdict(list);tcerts=defaultdict(list)
        allowed_status={"条件EX","该条件未达EX","阶段EX","等级EX","阶段待实证",
                        "该路线不足以给阶段EX","限定地形／进攻策略的送验见证","同版数据定位"}
        for r in rows(self.folder/"deployment-ex.csv",("记录","身份","等级","Tier","分项","判定","目标","资源／路线","任务")):
            typ=r["记录"];status=r["判定"];who=r["身份"]
            require(status in allowed_status,(typ,who),f"unknown certificate status {status}")
            if typ=="输入校验":
                require(status=="同版数据定位",typ,"fingerprint marked as a conclusion")
                unique(manifest,r["目标"],r["资源／路线"],"EX data fingerprint");continue
            if typ in ("全表原始送验","逐部署原始送验"):
                t=int(r["Tier"]);lane=LANE_BY_NAME[r["分项"]];key=(typ,who,t,lane)
                require(status=="阶段待实证" and not r["单场或单回合成功率"] and not r["两战均成功率"],key,"raw screen treated as proof")
                equal(number(r,"阶段下界"),0.,key);equal(number(r,"阶段上界"),1.,key)
                require(key in self.screen and key not in screens,key,"unexpected/duplicate raw screen")
                screens.add(key);hits,levels,peak,cheap=self.screen[key];pct,lv,view,cfg,title,raw=peak
                require({int(x) for x in r["等级"].split(",")}==levels,key,"wrong screened levels")
                require(r["依据"].startswith(f"{hits}个") and r["资源／路线"]==f"峰值{lv}级／{view}／{cfg}／{title}",key,"wrong raw count or peak route")
                equal(number(r,"期望原始HP"),raw,key)
                if not self.legacy:
                    ix,pos,lc,rt=cheap;views=DVIEWS if typ=="逐部署原始送验" else VIEWS
                    require(r.get("同峰最简投影")==f"{pos}级／{views[ix]}／{lc}／{rt}",key,"wrong least-demanding equal peak")
                continue
            if r["阶段下界"] or r["阶段上界"]:
                lo=number(r,"阶段下界");hi=number(r,"阶段上界")
                within(lo,0,1,typ);within(hi,lo,1,typ)
            if status in ("阶段EX","等级EX"):
                require("实名" in typ or "具名" in typ,(typ,who),"EX without a named stage dossier")
                require(number(r,"阶段下界")>=.5 and r["目标"] and r["任务"],(typ,who),"insufficient integrated success bound")
                idx=int(r["Tier"] if status=="阶段EX" else r["等级"])
                self.certified.add((status,who,idx,LANE_BY_NAME[r["分项"]]))
            if status in ("条件EX","该条件未达EX"):
                lane=LANE_BY_NAME[r["分项"]];field="两战均成功率" if lane.endswith("sustained") else "单场或单回合成功率"
                success=within(number(r,field),0,1,who)
                require((success>=.5)==(status=="条件EX"),(typ,who),"named success contradicts status")
                require(r["目标"] and r["任务"] and r["资源／路线"] and "送验" not in typ,who,"named case is incomplete")
                within(number(r,"期望有效HP"),0,number(r,"期望原始HP"),(typ,who))
                if r["本体先手有效HP"] or r["部署对余血的有效HP"]:
                    equal(number(r,"本体先手有效HP")+number(r,"部署对余血的有效HP"),number(r,"期望有效HP"),(typ,who))
                if status=="条件EX":
                    lv=int(r["等级"]);t=int(r["Tier"]);require(t==tier(lv),who,"wrong phase for named witness")
                    target=f"{r['任务']} · {r['目标']}"
                    for key in dict.fromkeys(s.strip() for s in who.split(" / ")):
                        require(key in self.roles,key,"unknown certificate subject")
                        witness=(lv,lane,r["目标"],r["资源／路线"],success,number(r,"期望有效HP"))
                        if typ=="本职见证继承":
                            parent=self.specs[key].cls if key in self.specs else "Fighter" if key=="EldritchKnight" else ""
                            require(parent and "继承本职条件EX" in r["任务"],key,"no explicit parent for inherited witness")
                            inherited.append((parent,*witness))
                        else:direct.add((key,*witness))
                        # A published cell links the task and target once; its
                        # registered setups and probabilities remain in the ledger.
                        if target not in lcerts[key,lv,lane]:lcerts[key,lv,lane].append(target)
                        entry=f"{lv}级 {target}"
                        if entry not in tcerts[key,t,lane]:tcerts[key,t,lane].append(entry)
        for witness in inherited:require(witness in direct,witness,"inherited witness does not match its registered parent")
        for file in (("profiles.csv.gz",) if self.legacy else ("profiles.csv.gz","deployment-profiles.csv.gz")):
            with (self.folder/file).open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
            require(manifest.get(file)==digest,file,"EX screen fingerprint is absent or stale")
        same_keys(screens,self.screen,"raw EX screen coverage")
        if self.legacy:return
        for table,named,kind in ((self.levels,lcerts,"等级EX"),(self.stages,tcerts,"阶段EX")):
            for key,r in table.items():
                require((r[RANK]=="EX")==((kind,*key) in self.certified),key,"rank EX lacks the corresponding weighted named evidence")
                expected=Counter(named.get(key,[]));actual=Counter(r["条件EX见证"].split(" / ") if r["条件EX见证"] else [])
                require(actual==expected,key,f"conditional witness links differ: {actual} != {expected}")
        self.stage_ex=tcerts;self.level_ex=lcerts

    def comparisons(self):
        seen={}
        for row in rows(self.folder/"party-tiers.csv",("身份","Tier","分项","本轮未舍入%","通用支援对照%","造优与控场来源细分后相对通用支援差pp")):
            key=key_of(row,"Tier");require(key in self.stages,key,"unknown party row")
            score=number(self.stages[key],SCORE)
            equal(number(row,"本轮未舍入%"),score,key)
            equal(number(row,"造优与控场来源细分后相对通用支援差pp"),score-number(row,"通用支援对照%"),key)
            unique(seen,key,True,"party stage")
        same_keys(seen,self.stages,"party-tiers.csv")
        file=self.folder/"deployment-update.csv"
        if self.legacy or not file.is_file():return  # No previous publication on a fresh output root.
        seen={}
        for row in rows(file,("身份","Tier","分项","本轮未舍入%","本轮档位","补测前未舍入%","数值差pp","条件EX见证")):
            key=key_of(row,"Tier");require(key in self.stages,key,"unknown comparison row")
            stage=self.stages[key];score=number(stage,SCORE)
            equal(number(row,"本轮未舍入%"),score,key)
            require(row["本轮档位"]==stage[RANK] and row["条件EX见证"]==stage["条件EX见证"],key,"stale comparison rank or witness")
            if row["补测前未舍入%"]:equal(number(row,"数值差pp"),score-number(row,"补测前未舍入%"),key)
            for col in ("本体加权有效%","部署加权有效%","额外部署机会净增pp"):equal(number(row,col),number(stage,col),key)
            unique(seen,key,True,"deployment comparison")
        same_keys(seen,self.stages,"deployment-update.csv")

    def displays(self):
        path=self.folder/"ranks.md";document=path.read_text(encoding="utf8")
        refs=set(re.findall(r"\[[^\]]+\]\(([^)#]+)(?:#[^)]*)?\)",document))
        required={"levels.csv","tiers.csv","sources.csv","profiles.csv.gz","ceilings.md","adoption.csv"}
        if not self.legacy:required.update({"deployment-ex.csv","deployment-profiles.csv.gz",
            "paladin-careers.csv","paladin-career-controls.csv","paladin-career-deltas.csv","area-assumptions.csv"})
        require(required<=refs,path.name,f"missing links {sorted(required-refs)}")
        for ref in required:require((self.folder/ref).is_file(),ref,"dead publication link")
        lookup={}
        for who in self.roles:
            if who not in CLASSES and who not in self.specs:continue
            cn=CLASSES[who] if who in CLASSES else CLASSES[self.specs[who].cls]
            unique(lookup,(cn,self.names[who]),who,"ambiguous Markdown label")
        seen={};cn=""
        for line in document.splitlines():
            if line.startswith("## "):cn=line[3:].strip()
            if not line.startswith("|"):continue
            cells=[v.strip() for v in line.strip("|").split("|")]
            if len(cells)<2 or not re.fullmatch(r"T[1-4]",cells[1]):continue
            require(len(cells)==8,(cn,cells[0]),"Markdown needs exactly six damage columns")
            who=lookup.get((cn,cells[0]));require(who is not None,(cn,cells[0]),"unknown displayed subject")
            stage=int(cells[1][1]);unique(seen,(who,stage),True,"Markdown row")
            for lane,display in zip(LANES,cells[2:]):
                key=(who,stage,lane);r=self.stages[key];v=number(r,SCORE)
                inherited="＝" if who not in CLASSES and v==number(r,"底盘未舍入%") else ""
                tag=" · 条件EX" if key in self.stage_ex and r[RANK]!="EX" else ""
                require(display==f"{inherited}{r[RANK]} {v:.2f}%{tag}",key,"stale Markdown cell")
        same_keys(seen,((who,t) for who in lookup.values() for t in range(1,5)),"Markdown census")
        text=(self.folder/"ceilings.md").read_text(encoding="utf8")
        head=text.split("\n## ",1)[0]
        first=[k for k in self.specs if self.roles[k]=="官方子职"]
        expected=[]
        for t in range(1,5):
            cells=[]
            for lane in LANES:
                peak,who=max((number(self.stages[k,t,lane],SCORE),k) for k in first)
                cells.append(f"{self.names[who]} {peak:.4f}%")
            expected.append("| "+" | ".join([f"T{t}",*cells])+" |")
        require(all(row in head for row in expected),"ceilings.md","first-party ceiling differs from stage files")

    def mirrors(self):
        root=self.folder.parent
        if not (root/"levels.csv").is_file() and not (root/"tiers.csv").is_file():return
        by_name={v:k for k,v in CASES.items()}
        for file,axis,table,limit in (("levels.csv","等级",self.levels,20),("tiers.csv","Tier",self.stages,4)):
            seen={}
            for r in rows(root/file,("职业",axis,"分项",SCORE)):
                who=by_name.get(r["职业"]);require(who is not None,r["职业"],"unknown mirror subject")
                lv=int(r[axis]);lane=LANE_BY_NAME[r["分项"]];key=(who,lv,lane)
                equal(number(r,SCORE),number(table[key],SCORE),(file,key))
                if axis=="等级" and "单只HP" in r:
                    equal(number(r,"单只HP")*number(r,"目标数"),self.sizes[lv,lane],(file,key,"HP denominator"))
                unique(seen,key,True,file)
            same_keys(seen,((k,pos,l) for k in CASES for pos in range(1,limit+1) for l in LANES),file)

    def run(self):
        self.subjects();self.axes();self.weights();self.measured_profiles()
        if not self.legacy:self.deployments();self.paladin_careers();self.area_assumptions()
        self.phase_means();self.ceilings();self.ex_evidence();self.displays();self.mirrors();self.comparisons()
        return {"subjects":len(self.roles),"levels":len(self.levels),"stages":len(self.stages),
                "first_party_stages":sum(v["范围"]=="官方子职" for v in self.stages.values()),
                "build_profiles":len(self.profiles),"deployment_profiles":self.n_deploy,
                "raw_screens":len(self.screen),"conditional_witness_cells":len(self.level_ex)}


def validate_parts(a,key,size,lane):
    for x in a:within(x,0,math.inf,key)
    for i in (0,1):within(a[2+i],0,a[i],(key,"physical effective vs raw"))
    cap=100/3 if lane.endswith("sustained") else 100
    within(100*(a[2]+a[3])/size,0,cap,key)
    within(a[4]+a[5],0,cap,key)
    # The best raw route and the route maximizing attributable value can differ;
    # only the corresponding decomposition is required to conserve each total.


class ScopeTotals:
    __slots__=("scopes","sums","extreme")
    def __init__(self):
        self.scopes={}
        self.sums=array("d",[0.]*(6+3*6))
        self.extreme={name:(-math.inf,set()) for name in DVIEWS[3:]}


def verify_ranged_middle_boundary(stages, checks, *, index=1, window=.25):
    """Check the actual neighboring first-party outputs on both sides of a T4 area cut."""
    lane = "ranged_aoe"
    threshold = bands_for(lane, 4)[index]
    candidates = {who: number(row, SCORE) for (who, t, axis), row in stages.items()
                  if t == 4 and axis == lane and row["范围"] == "官方子职"}
    repeats = {}
    for row in checks:
        if row["Tier"] != "4" or LANE_BY_NAME[row["分项"]] != lane:
            continue
        who = row["身份"]
        require(who in candidates, who, "nonofficial or missing ranged boundary case")
        equal(number(row, "主测未舍入%"), candidates[who], (who, "ranged boundary primary"))
        unique(repeats, who, number(row, "独立种子复测%"), "ranged boundary case")
    verified = 0
    for above in (False, True):
        side = {who: score for who, score in candidates.items() if (score >= threshold) == above}
        require(bool(side), threshold, "ranged S split has no official sample on one side")
        nearest = (min if above else max)(side.values())
        if abs(nearest-threshold) > window:
            continue
        for who, score in side.items():
            if score == nearest:
                require(who in repeats, (who,threshold), "nearest actual ranged area boundary was not remeasured")
                require((repeats[who] >= threshold) == above, (who, threshold), "independent sample crosses the adopted ranged area boundary")
                verified += 1
    return verified


def main(argv=None):
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out",type=Path,default=ROOT/"docs/work-notes/dpr-class-matrix")
    cli.add_argument("--legacy-core",action="store_true",
                     help="audit an archived pre-deployment publication; skips actor/deployment evidence")
    cli.add_argument("--calibration",action="store_true",help="compare the frozen first-party peaks with all stage measurements")
    args=cli.parse_args(argv)
    folder=args.out/"official" if (args.out/"official").is_dir() else args.out
    try:
        publication=Publication(folder,args.legacy_core)
        report=publication.run()
        if args.calibration:
            evidence_fields=("身份","Tier","分项","主测未舍入%","独立种子复测%")
            independent=list(rows(folder/"ceiling-check.csv",evidence_fields))
            reference=list(rows(ROOT/"docs/work-notes/2026-11-28-dpr-v21-ceiling-check.csv",evidence_fields))
            for row in independent:
                key=(row["身份"],int(row["Tier"]),LANE_BY_NAME[row["分项"]])
                stage=publication.stages[key]
                require(stage["范围"]=="官方子职",key,"nonofficial ceiling witness")
                equal(number(stage,SCORE),number(row,"主测未舍入%"),(key,"same measured inputs"))
            for t in range(1,5):
                for lane in LANES:
                    values=[row for row in independent if int(row["Tier"])==t and LANE_BY_NAME[row["分项"]]==lane]
                    observed=max(number(r,SCORE) for (_,i,axis),r in publication.stages.items()
                                 if i==t and axis==lane and r["范围"]=="官方子职")
                    equal(observed,max(number(r,"主测未舍入%") for r in values),(t,lane,"current distance leader"))
            for kind,stored in CALIBRATED_PEAKS.items():
                original_checks=[]
                # The weapon review recalibrates sustained damage at T1. The
                # burst/area common curves retain the preceding signed cohort.
                calibration=independent if kind=="sustained" else reference
                for i,value in enumerate(stored,1):
                    original=[r for r in calibration if int(r["Tier"])==i and LANE_BY_NAME[r["分项"]].endswith(kind)]
                    equal(value,max(number(r,"主测未舍入%") for r in original),(kind,i,"frozen common calibration"))
                    original_checks.append(max(number(r,"独立种子复测%") for r in original))
                    later=[r for r in independent if int(r["Tier"])>=i and LANE_BY_NAME[r["分项"]].endswith(kind)]
                    supported=min(max(number(r,col) for r in later) for col in ("主测未舍入%","独立种子复测%"))
                    require(supported>=bands_for(kind,i)[0],(kind,i),"retained shared S+ is no longer reachable")
                anchor=(stored[0],)*4 if kind=="sustained" else stored
                independent_anchor=(original_checks[0],)*4 if kind=="sustained" else original_checks
                equal(REFERENCE_OPENINGS[kind],verified_opening_cutoff(kind,anchor,independent_anchor),(kind,"original reachability grid"))
            ranged=[r for r in independent if r["Tier"]=="4" and LANE_BY_NAME[r["分项"]]=="ranged_aoe"]
            require(min(max(number(r,c) for r in ranged) for c in ("主测未舍入%","独立种子复测%"))
                    >=bands_for("ranged_aoe",4)[0],("ranged_aoe",4),"special S+ lacks a measured witness")
            if not args.legacy_core:
                neighbors=list(rows(folder/"boundary-check.csv",evidence_fields))
                report["ranged_s_neighbors"] = verify_ranged_middle_boundary(publication.stages,neighbors)
                report["ranged_s_minus_neighbors"] = verify_ranged_middle_boundary(publication.stages,neighbors,index=2,window=math.inf)
                from dpr.rank_density import fit,read_points,validate_active,calibration_inputs
                official=[p for p in read_points(folder/"tiers.csv") if p.scope=="官方子职"]
                frozen=read_points(calibration_inputs())
                require(len(frozen)==3288 and all(p.scope=="官方子职" for p in frozen),"v2.3","incomplete historical calibration cohort")
                fixed=fit(frozen);validate_active(*fixed)
                latest=fit(official)
                report["density_current_proposal_different_cuts"]=sum(x!=y for key in fixed[0] for x,y in zip(fixed[0][key],latest[0][key]))+sum(a!=b for a,b in zip(fixed[1:],latest[1:]))
                report["density_stage_samples"] = len(official)
            from dpr.tarrasque_reference import audit
            report["named_burst_cells"],report["named_burst_candidates"]=audit(folder.parent)
    except (OSError,AuditError,ValueError,KeyError,csv.Error) as err:
        print(f"DPR audit failed: {err}",file=sys.stderr);return 1
    label="Legacy core only" if args.legacy_core else "Full DPR publication"
    print(label+" verified. "+"  ".join(f"{name}={n:,}" for name,n in report.items()))
    return 0


if __name__=="__main__":
    raise SystemExit(main())

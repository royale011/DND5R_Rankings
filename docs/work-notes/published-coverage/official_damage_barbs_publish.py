"""Publish only resolved SCC data to the transaction area and preserve independently readable terms."""
from collections import Counter,defaultdict
from functools import cache
from contextlib import contextmanager
import io
from pathlib import Path
from tempfile import NamedTemporaryFile
import argparse
import csv
import gzip
import hashlib
import json
import math
from official_damage_atomic import replace
from official_damage_barbs_inputs import HERE,OUT,SCRATCH,PERSONAL,entry,original,save,key_digest
from official_damage_barbs_run import stamp
from official_damage_barbs_full import revision
from dpr.resource_matrix.scoring import grade,VIEWS
from dpr.resource_matrix.model import LANES,TIER_LEVELS

def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        while b:=f.read(1024*1024):h.update(b)
    return h.hexdigest()
def load(path):
    with gzip.open(path,"rt",encoding="utf8") as f:return json.load(f)

@contextmanager
def stream_table(path,columns):
    with NamedTemporaryFile(dir=path.parent,delete=False) as raw:
        temp=Path(raw.name)
        with gzip.GzipFile(fileobj=raw,mode="wb",filename="",mtime=0,compresslevel=3) as gz:
            t=io.TextIOWrapper(gz,encoding="utf-8-sig",newline="")
            writer=csv.writer(t,lineterminator="\n");writer.writerow(columns)
            try:yield writer.writerow
            finally:t.flush();t.detach()
    replace(temp,path)
def personal():
    baseline=original();wanted=stamp();datalook={};terms=[]
    # Only runs on the same numerical kernel and candidate-generation
    # revision may release non-identical personal values.
    for path in (SCRATCH/("personal-"+wanted[:16])).glob("*.json.gz"):
        d=load(path);key=d["who"];lv=d["level"]
        from official_damage_barbs_reserved import applicable,receipt
        if applicable(key,lv) and d.get("sourceReaction")!=receipt():continue
        if d["rules"]!=wanted:raise ValueError(path)
        for l,x in d["levels"].items():datalook[key,lv,l]=(x,d["dice"],key_digest(d["parts"]))
        for l,x in d["levels"].items():
            subset=[r for r in d["parts"] if r[2]==l]
            x["mixed"]=[math.fsum(r[1]*(r[3][i] if r[3][i]==r[4][i] else math.fsum(((1-d["share"])*r[3][i],d["share"]*r[4][i]))) for r in subset) for i in range(4)]
        for option,w,l,old,new,kind,signature in d["parts"]:
            terms.append((key,lv,l,option,w,d["share"],d["payer"],*old,*new,kind,signature))
    out=[];changed=0;cert=Counter()
    for idx,r in baseline.items():
        k,lv,l=idx;share,payers,elig=entry(k,lv)
        old=[float(r[n]) for n in ("N可归因%","own可归因%","N有效%","own有效%")]
        if not share:
            values=old;why="购入与恢复表四窗相等，N/own均不能请求外援";proof=key_digest([elig,idx,old,r["规则指纹"],r["投骰指纹"]])
        elif idx in datalook:
            x,physics,code=datalook[idx]
            if x["old"]!=old:raise ValueError(("核验原数失败",idx))
            values=x["mixed"];why="先扣实买法术再检索本人、空手或已部署施法者的真实反应";proof=key_digest([elig,physics,code])
        else:continue
        cert[why]+=1
        if values[:2]!=old[:2]:changed+=1
        out.append((*idx,*values,*old[:2],share," | ".join(payers),why,proof))
    save(OUT/"official-barbs-dpr-personal-ready.csv.gz",PERSONAL,out)
    save(OUT/"official-barbs-dpr-personal-terms.csv.gz",("身份","等级","lane","DPR配置","配置份额","银光实备份额","腾位法术",
         "原N归因%","原own归因%","原N有效%","原own有效%","实备N归因%","实备own归因%","实备N有效%","实备own有效%",
         "实测口径","选路SHA256"),terms)
    meta=OUT/"official-barbs-dpr-personal-metadata.json"
    with NamedTemporaryFile(dir=OUT,delete=False,mode="w",encoding="utf8") as f:
        from official_damage_barbs_kernel import program
        f.write(json.dumps({"rules":wanted,"dice":program()[1],"counts":dict(cert),"changed":changed,"rows":len(out),
            "complete":len(out)==len(baseline)==18360,"file":"official-barbs-dpr-personal-ready.csv.gz","filename":"official-barbs-dpr-personal-ready.csv.gz",
            "sha256":sha(OUT/"official-barbs-dpr-personal-ready.csv.gz")},ensure_ascii=False,indent=2)+"\n");tmp=Path(f.name)
    replace(tmp,meta)
    print("个人就绪",len(out),"/",len(baseline),"N或own改变",changed,dict(cert),flush=True)
    return {r[:3]:r for r in out}

def full(complete=False):
    base="official-barbs-dpr-" if complete else "official-barbs-dpr-full-ready-"
    head=("身份","等级","lane","DPR配置","实际准备银光","原配置份额","联合份额","实际腾位","物理机会SHA256","正式%","部署%","稀少%","丰富%",
         *(tag+n for tag in VIEWS for n in ("有效%","归因%","部署归因%","路线")))
    with stream_table(OUT/(base+"fixed.csv.gz"),head) as fixed,stream_table(OUT/(base+"opportunities.csv.gz"),
                ("物理机会SHA256","包括每一部署状态、选择和归属的完整投影JSON")) as deployment:
        return _full(complete,base,fixed,deployment)

def _full(complete,base,fixed,deployment):
    from official_dpr_party_policies import apply,final_rules
    original_rows=original();n=personal();version=revision();fl=SCRATCH/("full-"+version[:16]);level=[];physics=set();unresolved=[]
    sources={};termset=set()
    available={p.name:p for p in fl.glob("*.json.gz")}
    for k,lv,_ in original_rows:
        name=key_digest(k)[:18]+f"-{lv}.json.gz"
        if name in available:sources[k,lv]=available[name]
    alias=next(k for (k,lv,l) in original_rows if k.startswith("Fighter/Eldritch Knight/"))
    for lv in range(1,21):
        if ("EldritchKnight",lv) in sources:sources.setdefault((alias,lv),sources["EldritchKnight",lv])
    for (key,lv),path in sorted(sources.items()):
        d=load(path)
        if d["rules"]!=version:raise ValueError("混用SCC全机会议定")
        d=apply(d,'official',complete)
        groups=defaultdict(list);builds=defaultdict(lambda:defaultdict(list));weights={};physics.add(d["dice"]);accepted=set()
        for opt,on,w,share,lane,h in d["records"]:
            v=d["values"][h];groups[lane].append((share,v));builds[lane][opt].append((share/w,v));weights[opt]=w
        for lane,parts in groups.items():
            idx=key,lv,lane
            if idx not in n:continue
            if abs(math.fsum(w for w,_ in parts)-1)>1.e-12:raise ValueError((idx,"实备与未备卡未合一"))
            prior=original_rows[idx];r=dict(prior)
            # Preserve the original fixed-build grouping. A party or preparation
            # branch sits inside a build, including when reconstructing the
            # unrounded scarcity/richness columns from the public fixed table.
            from official_damage_barbs_compatible import mean
            central,unit,scarce,rich=[math.fsum(weights[opt]*mean(branches,a) for opt,branches in builds[lane].items())
                                      for a in ("base","unit","scarce","rich")]
            mismatched=False
            for i,(view,attribute) in enumerate((("N","attributed"),("own","attributed"),("N","pct"),("own","pct"))):
                reweighted=math.fsum(w*v[view][attribute] for w,v in parts)
                if not math.isclose(reweighted,n[idx][3+i],abs_tol=2.e-10,rel_tol=1.e-12):
                    unresolved.append((*idx,view,attribute,reweighted,n[idx][3+i],version));mismatched=True
            if mismatched:continue
            accepted.add(lane)
            r.update({"N可归因%":n[idx][3],"own可归因%":n[idx][4],"N有效%":n[idx][5],"own有效%":n[idx][6],
                      "查档用未舍入%":central,"DPR评级":grade(lane,central,int(r["Tier"])),"本体加权有效%":central-unit,
                      "部署加权有效%":unit,"稀少%":scarce,"丰富%":rich,"配对上版%":prior["查档用未舍入%"],
                      "改变pp":central-float(prior["查档用未舍入%"]),"先前档位":prior["DPR评级"],
                      "规则指纹":final_rules(version) if complete else version,"投骰指纹":d["dice"],"银光实备份额":d["paidFraction"],"一次泛用伙伴机会内具备本术":d["helperProbability"],
                      '具名队伍增益候选已核':int(all(h in d['partyPolicy'] for opt,on,w,p,l,h in d['records'] if l==lane)),
                      "旧N可归因%":prior["N可归因%"],"旧own可归因%":prior["own可归因%"],"个人复核凭证":n[idx][-1]})
            level.append(r)
        for opt,on,w,share,lane,h in d["records"]:
            if lane not in accepted:continue
            v=d["values"][h]
            fixed((key,lv,lane,opt,on,w,share,d["payer"] if on else "",h,v["base"],v["unit"],v["scarce"],v["rich"],
                          *(v[tag][k] for tag in VIEWS for k in ("pct","attributed","unitAttributed","route"))))
            if h not in termset:
                deployment((h,json.dumps(v,ensure_ascii=False,separators=(",",":"))));termset.add(h)
    save(OUT/"official-barbs-dpr-pending-comparisons.csv",("身份","等级","lane","机会","指标","完整求解","独立个人","完整规则"),unresolved)
    if complete and (len(level)!=18360 or unresolved):raise ValueError(("完整发布仍缺等级或独立核对",len(level),unresolved[:3]))
    if len(physics)>1:raise ValueError("混用物理骰核")
    head=list(next(iter(original_rows.values())))+["银光实备份额","一次泛用伙伴机会内具备本术","旧N可归因%","旧own可归因%","个人复核凭证",'具名队伍增益候选已核']
    save(OUT/(base+"levels.csv.gz"),head,([r[h] for h in head] for r in level))
    if complete:
        from statistics import fmean
        from official_damage_barbs_inputs import rows
        from official_damage_barbs_parent import asset
        previous={(r['身份'],int(r['Tier']),r['lane']):r for r in rows(asset('dpr-tiers.csv'))}
        by=defaultdict(list)
        for r in level:by[r["身份"],int(r["Tier"]),r["lane"]].append(r)
        tiers=[]
        for (k,t,l),group in sorted(by.items()):
            a,b=TIER_LEVELS[t-1];assert sorted(int(r["等级"]) for r in group)==list(range(a,b+1))
            x=dict(group[0]);x["等级"]=""
            prior=previous[k,t,l]
            for col in ("查档用未舍入%","本体加权有效%","部署加权有效%","稀少%","丰富%","N可归因%","own可归因%","N有效%","own有效%","银光实备份额","一次泛用伙伴机会内具备本术"):
                x[col]=fmean(float(r[col]) for r in group)
            x.update({'配对上版%':float(prior['查档用未舍入%']),'先前档位':prior['DPR评级'],
                      '条件EX见证':prior['条件EX见证'],'旧N可归因%':prior['N可归因%'],'旧own可归因%':prior['own可归因%'],
                      '个人复核凭证':key_digest([r['个人复核凭证'] for r in sorted(group,key=lambda r:int(r['等级']))])})
            x["DPR评级"]=grade(l,x["查档用未舍入%"],t);x["改变pp"]=x["查档用未舍入%"]-x["配对上版%"];tiers.append(x)
        save(OUT/(base+"tiers.csv.gz"),head,([r[h] for h in head] for r in tiers))
    print("全资源已签出",len(level),"/18360；单列待核对",len(unresolved),flush=True)
    return len(level)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--full",action="store_true");p.add_argument("--complete",action="store_true");a=p.parse_args()
    if a.full or a.complete:full(a.complete)
    else:personal()

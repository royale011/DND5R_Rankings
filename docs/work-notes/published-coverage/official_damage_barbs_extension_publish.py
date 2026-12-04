"""Join the common support/staff rerun to the exact published extension personal cells."""
from collections import defaultdict
from functools import lru_cache
from statistics import fmean
import argparse
import csv
import gzip
import json
import math
from extension_damage_sources import subjects,book_cases,SHELF_NAMES,HERE
from extension_damage_publish import LEVEL,book_key
from dpr.resource_matrix.model import LANES,TIER_LEVELS
from dpr.resource_matrix.scoring import grade
from official_damage_barbs_inputs import OUT,SCRATCH,rows,save,key_digest
from official_damage_barbs_extension import revision
from official_damage_barbs_publish import stream_table,load

def emit(complete=False):
    from official_apothecary_dpr import amend,relevant,edition
    from official_dpr_party_policies import apply
    physical=HERE/"extension-damage-ready-levels.csv.gz"
    original={(r["身份"],r["书架"],int(r["等级"]),r["lane"]):r for r in rows(physical)}
    baseline_meta=HERE/'extension-damage-ready-run.json'
    named_ready=baseline_meta.is_file() and json.loads(baseline_meta.read_text('utf8')).get('optionalFormulaRules')==edition()
    tag=revision();folder=SCRATCH/("extension-full-"+tag[:16]);sources={p.name:p for p in folder.glob("*.json.gz")}
    prefix="extension-barbs-dpr-" if complete else "extension-barbs-dpr-ready-"
    level=[];phases=defaultdict(list);physical_seen=set();ss=subjects()
    OUT.mkdir(exist_ok=True,parents=True)
    with stream_table(OUT/(prefix+"fixed.csv.gz"),("身份","书架","等级","固定配置","份额","lane","物理SHA256","正式%","部署%","稀少%","丰富%")) as fixed, \
         stream_table(OUT/(prefix+"opportunities.csv.gz"),("物理SHA256","所有条件、收益与分摊JSON")) as detail:
        for key,s in sorted(ss.items()):
            for lv in range(1,s.limit+1):
                name=key_digest(key)[:18]+f"-{lv}.json.gz"
                if name not in sources:continue
                d=load(sources[name])
                if (d["rules"],d["who"],d["level"])!=(tag,key,lv):raise ValueError(("扩展SCC签名不合",key,lv))
                d=amend(d,'scc',complete=complete)
                if d is None:continue
                d=apply(d,'expanded',complete)
                if relevant(s.cls,lv) and not named_ready:
                    if complete:raise ValueError('完整扩展缺少对应的可保留配方基准')
                    continue
                groups=defaultdict(list)
                for rel,choice,w,lane,h in d["records"]:
                    shelf=SHELF_NAMES[rel];v=d["values"][h]
                    if h not in physical_seen:detail((h,json.dumps(v,ensure_ascii=False,separators=(",",":"))));physical_seen.add(h)
                    groups[shelf,lane].append((w,v,h,choice))
                    fixed((key,shelf,lv,choice,w,lane,h,v["base"],v["unit"],v["scarce"],v["rich"]))
                for (shelf,lane),parts in groups.items():
                    idx=key,shelf,lv,lane
                    if idx not in original:continue
                    old=original[idx];t=int(old["Tier"]);fresh=dict(old)
                    fresh['计算身份']=book_key(key,next(b for b in book_cases(s) if SHELF_NAMES[b]==shelf))
                    if abs(math.fsum(p for p,_,_,_ in parts)-1)>1.e-12:raise ValueError(("配置份额",idx))
                    def mean(f):return math.fsum(p*f(v) for p,v,_,_ in parts)
                    for col,n,kind in (("N可归因%","N","attributed"),("own可归因%","own","attributed"),("N有效%","N","pct"),("own有效%","own","pct")):
                        a=mean(lambda v:v[n][kind])
                        if not math.isclose(a,float(old[col]),rel_tol=1.e-12,abs_tol=2.e-9):raise ValueError(("SCC外援改变扩展个人机会",idx,col,a,old[col]))
                    score=mean(lambda v:v["base"]);unit=mean(lambda v:v["unit"]);se=mean(lambda v:v["se_bound"])
                    low=grade(lane,max(0.,score-2*se),t);hi=grade(lane,score+2*se,t)
                    fresh.update({"查档用未舍入%":score,"DPR评级":grade(lane,score,t),"本体加权有效%":score-unit,"部署加权有效%":unit,
                          "稀少%":mean(lambda v:v["scarce"]),"丰富%":mean(lambda v:v["rich"]),"抽样标准误保守界pp":se,
                          "上下两倍误差所及档位":low if low==hi else low+" ～ "+hi,"SCC前正式%":old["查档用未舍入%"],
                          "SCC差pp":score-float(old["查档用未舍入%"]),"银光本人实备份额":0.,"一次伙伴机会内具备本术":d["helperProbability"],
                          '具名队伍增益候选已核':int(all(h in d['partyPolicy'] for _,_,h,_ in parts)),
                          "物理与选择签名":key_digest(sorted((choice,p,h) for p,_,h,choice in parts))})
                    level.append(fresh);phases[key,shelf,t,lane].append(fresh)
    head=(*LEVEL,"SCC前正式%","SCC差pp","银光本人实备份额","一次伙伴机会内具备本术",'具名队伍增益候选已核')
    if complete and len(level)!=sum(6*s.limit*len(book_cases(s)) for s in ss.values()):raise ValueError(("扩展联动仍有缺格",len(level)))
    save(OUT/(prefix+"levels.csv.gz"),head,([r[col] for col in head] for r in level))
    tiers=[]
    for (k,book,t,lane),group in sorted(phases.items()):
        lo,hi=TIER_LEVELS[t-1]
        if len(group)!=min(hi,ss[k].limit)-lo+1:continue
        r=dict(group[0]);r["等级"]=""
        for c in ("N可归因%","own可归因%","查档用未舍入%","本体加权有效%","部署加权有效%","稀少%","丰富%","N有效%","own有效%",
                  "抽样标准误保守界pp","SCC前正式%","SCC差pp","一次伙伴机会内具备本术"):
            r[c]=fmean(float(q[c]) for q in group)
        r["DPR评级"]=grade(lane,r["查档用未舍入%"],t);r["固定配置数"]=sum(int(q["固定配置数"]) for q in group)
        r['具名队伍增益候选已核']=int(all(int(q['具名队伍增益候选已核']) for q in group))
        r["物理与选择签名"]=key_digest([q["物理与选择签名"] for q in group]);r["条件EX见证"]=" | ".join(dict.fromkeys(q["条件EX见证"] for q in group if q["条件EX见证"]))
        low=grade(lane,max(0.,r["查档用未舍入%"]-2*r["抽样标准误保守界pp"]),t);high=grade(lane,r["查档用未舍入%"]+2*r["抽样标准误保守界pp"],t)
        r["上下两倍误差所及档位"]=low if low==high else low+" ～ "+high;tiers.append(r)
    save(OUT/(prefix+"tiers.csv.gz"),head,([r[col] for col in head] for r in tiers))
    print("扩展SCC联动已签",len(level),len(tiers),flush=True)
    return len(level),len(tiers)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--complete",action="store_true");args=p.parse_args();emit(args.complete)

"""Screen uncapped sample maxima separately from the actual phase rankings and named results."""
from collections import Counter
import argparse
import csv
import gzip
from extension_damage_sources import HERE
from official_damage_export import save
from dpr.resource_matrix.model import LANES,targets,tier
from dpr.resource_matrix.scoring import RAW_EX_SCREEN_PERCENT,VIEWS

def audit(prefix="extension-damage-"):
    csv.field_size_limit(2**30);goals=targets();levels={};tops={};screens=[];counts=Counter()
    with gzip.open(HERE/(prefix+"levels.csv.gz"),"rt",encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f):
            key=(r["身份"],r["书架"],int(r["等级"]),r["lane"]);levels[key]=r
    with gzip.open(HERE/(prefix+"profiles.csv.gz"),"rt",encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f):
            lv=int(r["等级"]);lane=r["lane"];key=(r["身份"],r["书架"],lv,lane);t=goals[lv,lane]
            for view in VIEWS:
                raw=float(r[view+"原始DPR"]);ratio=100*raw/(t["hp"]*t["count"])
                if key not in tops or ratio>tops[key][0]:
                    tops[key]=(ratio,view,r["固定配置"],r[view+"路线"],raw,t["hp"]*t["count"])
    for key,(ratio,view,card,route,raw,hp) in sorted(tops.items()):
        subject,book,lv,lane=key;row=levels[key];cut=RAW_EX_SCREEN_PERCENT[lane.rsplit("_",1)[1]]
        if ratio<cut:continue
        counts[lane]+=1
        screens.append((subject,book,lv,lane,cut,ratio,raw,hp,view,card,route,row["查档用未舍入%"],row["DPR评级"],row["条件EX见证"]))
    if set(tops)!=levels.keys():raise ValueError("数值送验与逐级范围不一致")
    save(prefix+"raw-screen.csv.gz",("身份","书架","等级","lane","原始送验阈值%","最高固定卡原始伤害%","该投影的原始DPR","目标组总HP",
         "资源投影","固定卡","具名选路","正式有效%","普通分档","已成立的具名见证"),screens)
    peaks={}
    with (HERE/(prefix+"tiers.csv")).open(encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f):
            t=int(r["Tier"]);lane=r["lane"];score=float(r["查档用未舍入%"])
            for coverage in (("原书",) if r["书架"]=="原书" else ()) + ("含已核关联书",):
                key=coverage,t,lane
                if key not in peaks or score>float(peaks[key]["查档用未舍入%"]):peaks[key]=r
    save(prefix+"ceilings.csv",("范围","Tier","lane","身份","该行书架","加权有效%","DPR分档","N归因%","own归因%","标准误上界pp"),
         [(k[0],k[1],k[2],r["身份"],r["书架"],r["查档用未舍入%"],r["DPR评级"],r["N可归因%"],r["own可归因%"],r["抽样标准误保守界pp"]) for k,r in sorted(peaks.items())])
    print("促发原始送验的逐级项",len(screens),dict(counts),"完整阶段极值",len(peaks),flush=True)
    return dict(counts)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--ready",action="store_true");arg=p.parse_args()
    audit("extension-damage-ready-" if arg.ready else "extension-damage-")

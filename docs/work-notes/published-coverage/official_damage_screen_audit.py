"""Check the real acquisition ceiling of newly screened ordinary stage profiles."""
import csv
import gzip
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from official_damage_export import HERE,save
from dpr.resource_matrix.model import CN,TIER_LEVELS,targets,tier
from dpr.resource_matrix.scoring import RAW_EX_SCREEN_PERCENT,VIEWS,states


def run(profile_sha=None):
    profile=HERE/"dpr-measured-profiles.csv.gz"
    with profile.open("rb") as fp:actual_sha=hashlib.file_digest(fp,"sha256").hexdigest()
    if profile_sha is None:
        meta=json.loads((HERE/"dpr-run.json").read_text("utf8"))
        profile_sha=meta["sha256"][profile.name]
    if actual_sha!=profile_sha:raise ValueError("正式配置内容与送验依据的摘要不符")
    with (HERE/"dpr-ex-new-screens.csv").open(encoding="utf-8-sig",newline="") as fp:
        additions=list(csv.DictReader(fp))
    existing={(r["身份"],int(r["Tier"]),r["分项"]) for r in additions
              if r["记录"]=="全表原始送验" and r["身份"]!="Fighter/Sorrow Knight/DnDBeyondDrops"}
    lanes={v:k for k,v in CN.items()};hits=defaultdict(list)
    with gzip.open(profile,"rt",encoding="utf-8-sig",newline="") as fp:
        for r in csv.DictReader(fp):
            level=int(r["等级"]);key=r["身份"],tier(level),r["分项"]
            if key not in existing:continue
            lane=lanes[key[2]];t=targets()[level,lane]
            for n in VIEWS:
                raw=float(r[n+"原始DPR"])*100/(t["hp"]*t["count"])
                if raw<RAW_EX_SCREEN_PERCENT[lane.split("_")[1]]:continue
                hits[key].append((level,r["固定选择代码"],n,r[n+"路线"],raw))
    out=[]
    for (identity,phase,cn),observed in sorted(hits.items()):
        expensive=all("升华龙怒武器" in route and "血怒刺青" in route for _,_,_,route,_ in observed)
        lane=lanes[cn];lo,hi=TIER_LEVELS[phase-1];levels={level for level,*_ in observed}
        rarity={lv:math.fsum(p for s,p in states(lv,lane) if s.gear>=2) for lv in range(lo,hi+1)}
        upper=100*math.fsum(rarity.values())/(hi-lo+1) if expensive else ""
        crossed=100*math.fsum(rarity[l] for l in levels)/(hi-lo+1) if expensive else ""
        out.append((identity,phase,cn,",".join(map(str,sorted(levels))),len(observed),
                    "/".join(v for v in VIEWS if any(n==v for _,_,n,_,_ in observed)),max(r[4] for r in observed),
                    "升华龙怒武器与血怒刺青" if expensive else "需要逐路线核对",
                    upper,crossed,profile_sha))
    if set(hits)!=existing:raise ValueError("送验触线不能由固定配置原数重现")
    save("dpr-ex-new-bounds.csv",("身份","Tier","分项","实际触线等级","触线的配置与投影数","触线投影","最高截断前比例%",
         "每个触线选择的已核物品条件","宽放全部等级后该物品路线的阶段机会至多%","仅计实际触线等级的阶段机会至多%",
         "权威配置文件SHA256"),out)
    return out

if __name__=="__main__":
    for r in run():print(r[:10])

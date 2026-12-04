"""Independently reconstruct every published level and tier from the retained fixed cards."""
from collections import Counter,defaultdict
from decimal import Decimal
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
from statistics import fmean
from tempfile import NamedTemporaryFile
from extension_damage_sources import subjects,book_cases,SHELF_NAMES,HERE
from dpr.resource_matrix.model import TIER_LEVELS,LANES
from dpr.resource_matrix.scoring import grade
from official_damage_atomic import replace


def read(path):
    op=gzip.open if path.suffix==".gz" else open
    with op(path,"rt",encoding="utf-8-sig",newline="") as f:yield from csv.DictReader(f)

def validate(prefix="extension-damage-",partial=False):
    from extension_damage_publish import book_key
    csv.field_size_limit(2**30)
    p=lambda name:HERE/(prefix+name)
    ss=subjects();legal={(key,SHELF_NAMES[book],lv,lane) for key,s in ss.items() for book in book_cases(s)
                          for lv in range(1,s.limit+1) for lane in LANES}
    dims=("N可归因%","own可归因%","查档用未舍入%","部署加权有效%","稀少%","丰富%")
    by_shelf={v:k for k,v in SHELF_NAMES.items()}
    def key(row):
        if '计算身份' in row and row['计算身份']!=book_key(row['身份'],by_shelf[row['书架']]):raise ValueError(('计算书架身份不合',row))
        return row["身份"],row["书架"],int(row["等级"]),row["lane"]
    profiles=defaultdict(dict);all_choices=set()
    for r in read(p("profiles.csv.gz")):
        k=key(r);label=r["固定配置"];signature=r["候选与机会指纹"]
        if k not in legal or label in profiles[k] or len(signature)!=64:raise ValueError(("固定卡或数值签名",k,label))
        all_choices.add(signature);profiles[k][label]=(float(r["份额"]),tuple(float(r[v]) for v in dims),signature)
    physical={}
    files=[HERE/r["物理文件"] for r in read(p("opportunity-parts.csv"))]
    for physical_file in files:
        for r in read(physical_file):
            h=r["候选与机会指纹"]
            if h in physical:raise ValueError(("物理投影重复",h))
            v=json.loads(r["全部机会、部署状态、来源归属、选路及标准误的原始JSON"])
            from dpr.resource_matrix.scoring import VIEWS
            for n in VIEWS:
                if any(f not in v[n] for f in ("raw","damage","pct","attributed","route","unitDamage","unitAttributed")):
                    raise ValueError(("投影缺字段",n,h))
            if v["base"]<v["unit"]-1e-8 or not isinstance(v["deployments"],dict) or not math.isfinite(v["se_bound"]):
                raise ValueError(("来源、部署或抽样误差",h))
            physical[h]=v["se_bound"]
    if physical.keys()!=all_choices:raise ValueError("结果与固定卡不是同一组物理任务")
    levels={};byphase=defaultdict(list)
    for r in read(p("levels.csv.gz")):
        k=key(r)
        if k in levels or k not in profiles:raise ValueError(("重排或缺失",k))
        parts=list(profiles[k].values())
        assert abs(math.fsum(w for w,_,_ in parts)-1)<1e-12
        for i,n in enumerate(dims):
            got=math.fsum(w*v[i] for w,v,_ in parts)
            if got!=float(r[n]):raise ValueError(("逐级与原始卡复算不相等",k,n,got,r[n]))
        tier=int(r["Tier"]);v=float(r["查档用未舍入%"])
        bound=math.fsum(w*physical[h] for w,_,h in parts)
        if bound!=float(r["抽样标准误保守界pp"]):raise ValueError(("逐级抽样界未复现",k))
        if grade(k[-1],v,tier)!=r["DPR评级"]:raise ValueError(("逐级查档",k,v,r["DPR评级"]))
        if v>100/(3 if k[-1].endswith("sustained") else 1)+1.e-7:
            raise ValueError(("实际剩余HP超过分母",k,v))
        levels[k]=r;byphase[k[0],k[1],tier,k[3]].append(r)
    if levels.keys()!=profiles.keys() or not partial and levels.keys()!=legal:raise ValueError(("逐级范围",len(levels),len(legal)))
    stages=set();ranking=Counter()
    for r in read(p("tiers.csv")):
        k=(r["身份"],r["书架"],int(r["Tier"]),r["lane"])
        if k in stages:raise ValueError(("阶段重复",k))
        actual=sorted(byphase[k],key=lambda x:int(x["等级"]));lo,hi=TIER_LEVELS[k[2]-1]
        assert [int(x["等级"]) for x in actual]==list(range(lo,min(hi,ss[k[0]].limit)+1))
        for col in (*dims,"抽样标准误保守界pp"):
            if fmean(float(x[col]) for x in actual)!=float(r[col]):raise ValueError(("阶段与各级不一致",k,col))
        if grade(k[-1],float(r["查档用未舍入%"]),k[2])!=r["DPR评级"]:raise ValueError(("阶段查档",k))
        stages.add(k);ranking[r["DPR评级"]]+=1
    expected={k for k,rows in byphase.items() if len(rows)==min(TIER_LEVELS[k[2]-1][1],ss[k[0]].limit)-TIER_LEVELS[k[2]-1][0]+1}
    assert stages==expected
    count=Counter(k[1] for k in levels)
    expected_scope=Counter(k[1] for k in legal)
    if not partial and count!=expected_scope:raise ValueError(("逐身份书架与出版等级范围不符",count,expected_scope))
    result=dict(identities=len({k[0] for k in levels}),levels=len(levels),tiers=len(stages),byShelf=count,distinctPhysicalChoices=len(physical),
                fixedLanes=sum(len(p) for p in profiles.values()),byDPRGrade=ranking,
                compare="六项未舍入百分比：逐格按保存的固定卡份额以math.fsum重算，阶段按实际有资格等级平均；逐格及逐阶原始浮点完全相等。")
    with NamedTemporaryFile(dir=HERE,mode="w",encoding="utf8",delete=False) as f:
        f.write(json.dumps(result,ensure_ascii=False,indent=2)+"\n");tmp=Path(f.name)
    replace(tmp,p("validation.json"))
    return result

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument("--ready",action="store_true");args=parser.parse_args()
    print(validate("extension-damage-ready-" if args.ready else "extension-damage-",partial=args.ready),flush=True)

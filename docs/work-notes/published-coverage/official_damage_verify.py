"""Independent read-back of the published level/phase, fixed-choice and scope files."""
import csv
import gzip
import hashlib
import json
import math
from decimal import Decimal
from pathlib import Path
from collections import defaultdict
from official_damage import HERE
from official_damage_export import KI,RANK_COLUMN
from dpr.resource_matrix.model import CASES,CN,LANES,TIER_LEVELS,tier
from dpr.resource_matrix.scoring import grade
from dpr.resource_matrix.subclasses.catalog import catalog
def asset(name,directory=None):
    candidate=(directory or HERE)/name
    return candidate if candidate.is_file() else HERE/name
def rows(name,directory=None):
    p=asset(name,directory)
    opener=gzip.open if p.suffix==".gz" else open
    with opener(p,"rt",encoding="utf-8-sig",newline="") as fp:yield from csv.DictReader(fp)
def equal(a,b,tol=1e-8):
    if not math.isclose(float(a),float(b),rel_tol=0,abs_tol=tol):raise ValueError((a,b))
def run(directory=None):
    def scan(name):return rows(name,directory)
    active=set(CASES)|{s.key for s in catalog()};census=set()
    level={};raw_personal={};personal_text={};environment={};versions=set();phase=defaultdict(list)
    for r in scan("dpr-levels.csv.gz"):
        k,lv,l=r["身份"],int(r["等级"]),r["lane"];key=k,lv,l
        if key in level or k not in active or CN[l]!=r["分项"] or tier(lv)!=int(r["Tier"]):raise ValueError(("重复或错轴",key))
        q=tuple(map(float,(r[KI],r["本体加权有效%"],r["部署加权有效%"],r["N可归因%"],r["own可归因%"])))
        equal(q[0],q[1]+q[2])
        if not all(math.isfinite(x) and -1e-8<=x<=(100/3 if l.endswith("sustained") else 100)+1e-8 for x in q):raise ValueError((key,q))
        level[key]=q;raw_personal[key]=float(r["N有效%"]),float(r["own有效%"])
        personal_text[key]=(r["N可归因%"],r["own可归因%"])
        environment[key]=float(r["稀少%"]),float(r["丰富%"])
        versions.add((r["规则指纹"],r["投骰指纹"]))
        phase[k,tier(lv),l].append(q);census.add(k)
    if census!=active or len(level)!=120*len(active):raise ValueError("逐级清单不齐")
    if len(versions)!=1:raise ValueError(("投骰或规则版本混用",versions))
    previewed=set()
    for file in ("dpr-ready-levels.csv.gz","dpr-certified-lanes.csv.gz"):
        if not asset(file,directory).is_file():continue
        for row in scan(file):
            if (row["规则指纹"],row["投骰指纹"]) not in versions:continue
            key=row["身份"],int(row["等级"]),row["lane"]
            original=tuple(float(row[c]) for c in ("N可归因%","own可归因%","N有效%","own有效%"))
            if original!=(*level[key][3:],*raw_personal[key]):raise ValueError((file,key,"公开分片与最终四列不同"))
            previewed.add(key)
    seen=set()
    for r in scan("dpr-tiers.csv"):
        k,t,l=r["身份"],int(r["Tier"]),r["lane"];key=k,t,l
        if key in seen:raise ValueError(key)
        seen.add(key);vals=phase[key];a,b=TIER_LEVELS[t-1]
        if len(vals)!=b-a+1:raise ValueError(key)
        fields=(KI,"本体加权有效%","部署加权有效%","N可归因%","own可归因%")
        for f,col in zip(fields,zip(*vals)):equal(r[f],math.fsum(col)/len(col))
        if r[RANK_COLUMN]!=grade(l,float(r[KI]),t) and r[RANK_COLUMN]!="EX":raise ValueError(("档线",key))
    if len(seen)!=24*len(active):raise ValueError("阶段清单不齐")
    code={v:k for k,v in CN.items()};totals=defaultdict(lambda:[[] for _ in range(10)]);n=0;dn=0
    formations=iter(scan("dpr-formation-profiles.csv.gz"))
    for r in scan("dpr-measured-profiles.csv.gz"):
        key=r["身份"],int(r["等级"]),code[r["分项"]]
        out=totals[key];p=float(r["中央权重"]);out[0].append(p)
        if len(bytes.fromhex(r["候选成本与部署SHA256"]))!=32 or r["测算底盘"] not in CASES:raise ValueError(("固定卡指纹",key))
        for i,f in enumerate(("条件未舍入%","本体贡献%","部署贡献%","N可归因%","own可归因%","N有效%","own有效%","稀少%","丰富%"),1):
            out[i].append(p*float(r[f]))
        count=int(r["非零部署场况数"])
        conditions=[next(formations) for _ in range(count)];dn+=count
        if conditions:
            taken=set()
            for cond in conditions:
                if any(cond[c]!=r[c] for c in ("身份","等级","分项","固定选择代码")) or cond["部署条件"] in taken:
                    raise ValueError((key,r["固定选择代码"],"场况重复或错归配置"))
                equal(cond["注册份额"],p);taken.add(cond["部署条件"])
                equal(cond["条件未舍入%"],float(cond["本体贡献%"])+float(cond["部署贡献%"]))
            for weight in ("中央出现率","稀少出现率","丰富出现率","极限出现率"):
                equal(math.fsum(float(c[weight]) for c in conditions),1)
            for value in ("条件未舍入%","本体贡献%","部署贡献%","N可归因%","own可归因%"):
                recovered=math.fsum(float(c["中央出现率"])*float(c[value]) for c in conditions)
                equal(recovered,r[value])
        n+=1
    if next(formations,None) is not None:raise ValueError("多出无固定配置的部署场况")
    if totals.keys()!=level.keys():raise ValueError("固定配置覆盖缺口")
    for key,parts in totals.items():
        v=list(map(math.fsum,parts))
        equal(v[0],1)
        for x,y in zip(v[1:],level[key]):equal(x,y)
        if v[4:]!=[*level[key][3:],*raw_personal[key],*environment[key]]:raise ValueError((key,"本人投影与环境敏感度未逐位复原"))
    off={};diff={}
    for r in scan("dpr-nova-counterfactual.csv"):
        diff[r["身份"],int(r["等级"]),code[r["分项"]]]=float(r["N差pp"]),float(r["own差pp"])
    for r in scan("dpr-nova-off-levels.csv.gz"):
        key=r["身份"],int(r["等级"]),code[r["分项"]]
        if key in off:raise ValueError(key)
        off[key]=(float(r["N可归因%"]),float(r["own可归因%"]))
        if "完整投影" not in r["口径"]:
            for a,b,d in zip(level[key][3:],off[key],diff[key]):equal(a-b,d)
    if len(off)!=600:raise ValueError("神圣新星反事实清单不齐")
    frozen=set();receipt=asset("official-totals-run.json",directory)
    if receipt.is_file():
        saved=json.loads(receipt.read_text("utf8"))
        if (saved["rules"],saved["dice"]) in versions:
            source=asset(saved["personal_inputs"],directory)
            fingerprints=[v for n,v in saved["sha256"].items() if Path(n).name==source.name]
            with source.open("rb") as fp:
                if fingerprints!=[hashlib.file_digest(fp,"sha256").hexdigest()]:raise ValueError("独立综合输入的校验和不符")
            for r in scan(source.name):
                key=r["身份"],int(r["等级"]),code[r["分项"]]
                values=tuple(Decimal(r[n]) for n in ("N可归因%","own可归因%"))
                if key in frozen or values!=tuple(map(Decimal,personal_text[key])):raise ValueError((key,"与冻结的综合定档原始小数不同"))
                frozen.add(key)
            if len(frozen)!=saved["level_lane_cells"]:raise ValueError("独立综合输入个数不齐")
    ex=sum(r["DPR评级"]=="EX" for r in scan("dpr-tiers.csv"))
    return {"身份":len(census),"逐级格":len(level),"阶段格":len(seen),"固定选卡格":n,"逐张固定卡核对的场况":dn,
            "四项个人百分比与先行签出逐位相同":len(previewed),"与已冻结综合定档逐位相同的个人数值":2*len(frozen),
            "新星反事实格":len(off),"阶段EX":ex}
if __name__=="__main__":print(run())


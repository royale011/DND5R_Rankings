"""从已发布的逐级记录核对支付、两队总分、资格、整职留出与最终排序。"""
from collections import Counter,defaultdict
from decimal import Decimal
import hashlib
import json
import math
import re
import subprocess
from shared import *
from alarm import initiative,signature,saves,save_parts
from cards import Card
from actor import Subject
from civil_trials import relay,transport_signature,verified_signature
from calibrate import GRADES,INDEX,STEP,fit,project
from missions import OLD,CIVIL
from publish_trial import slug
from interventions import moves,FIELDS


def close(a,b,tol=1e-8):return abs(float(a)-float(b))<=tol
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def legal_cases():
    ref=signature(Card("Ref",18))
    expected=sum(((sum(1 if d+2>enemy+3 else .5 if d+2==enemy+3 else 0 for d in range(1,21)))/20)**3
                 for enemy in range(1,21))/20
    assert close(expected,initiative(ref,False,True)) and close(saves(ref,False,True),.2**3)
    assert close(saves(ref,True,True,True),.2)
    assert save_parts(10,9,False,False,False,0,0)==(1.,0.)
    assert save_parts(25,0,False,False,False,0,0)==(0.,0.)
    for l,n in ((8,1),(9,2),(15,2)):
        c=Subject("Artificer",l,key="Artificer/Artillerist/EFA",mode="常规")
        assert next(x for x in moves(c) if x[1]=="cannon")[5]==n
    a=list(transport_signature(Card("Ref",17)));a[9]=True
    assert close(relay(tuple(a),2),3/8)
    a[13]=True
    reaches=lambda j:sum(math.comb(j-1,k)*(5/6)**k*(1/6)**(j-1-k) for k in range(min(2,j-1)+1))
    assert close(relay(tuple(a),2),sum(reaches(j) for j in range(1,9))/8)
    assert close(verified_signature((17,2,5,1,0,0,True,False,False),0),.45)
    assert close(verified_signature((17,2,5,1,0,0,False,False,False),0),.30*.45)
    # Compare otherwise identical profiles. Every operator receives the same four-point shock on turn 2.
    tree=Subject("Barbarian",14,key="Barbarian/Path of the World Tree/XPHB",mode="常规")
    rage=next(m for m in moves(tree) if m[1]=="tree")
    gate=[0,0,[],[],[.5]*16,[.5]*16]
    cards=[dict(t=2,ready=True,con=mod,options=options,gate=gate) for mod,options in ((2,[]),(9,[]),(2,[0]))]
    request={"moves":[dict(zip(FIELDS,rage))],"profiles":cards,"seed":18731,"screen":64,"confirm":4096}
    res=json.loads(subprocess.run(["node",str(HERE/"ward_rolls.mjs")],input=json.dumps(request).encode(),stdout=subprocess.PIPE,check=True).stdout)
    for scene in range(8):
        plain,protected,raging=(z[2*scene+1] for z in res)
        assert close(plain["values"][3],.79,.025) and protected["values"][3]==1.
        assert raging["values"]==plain["values"] and raging["policy"]==[-1,-1]


def physical():
    declarations=[json.loads((HERE/f"field-run-{x}.json").read_text("utf-8")) for x in ("main","repeat")]
    assert declarations[0]["人物输入"]==declarations[1]["人物输入"] and declarations[0]["种子"]!=declarations[1]["种子"]
    names=["ward-levels.csv.gz","ward-repeat.csv.gz"]
    for d,n in zip(declarations,names):
        assert d["产物"]==sha(HERE/n) and d["物理模型"]==sha(HERE/"ward_rolls.mjs")
        seen=set()
        for r in rows(HERE/n):
            key=tuple(r[c] for c in ("身份","等级","危险","站位","火力","保留主动作和专注"))
            assert key not in seen;seen.add(key)
            cont,end,alive,free,late,rest,q,pure,a,b,m=(float(r[k]) for k in
                ("全员连续留岗","终场全员可行动","各人终场","主动作交付","后续解封达成","常规位未动用","综合任务达成",
                 "独立护持交付","护持全程四人","护持终场四人","护持主动作交付"))
            assert -.00000001<=cont<=end+1e-8 and end<=alive+1e-8 and alive<=1+1e-8
            assert all(-1e-8<=v<=1+1e-8 for v in (free,late,rest,pure,a,b,m))
            assert close(q,.3*(cont+end)+.2*(free+late)) and close(pure,.375*(a+b)+.25*m)
        assert len(seen)==153*20*16
    for r in rows(HERE/"joint-levels.csv.gz"):
        a,b,ab=(float(r[k]) for k in ("只计本人击破","只计无动作支援","两项同时完成"))
        assert max(0.,a+b-1)-1e-8<=ab<=min(a,b)+1e-8


def check():
    legal_cases();physical()
    for item in rows(HERE/"sources.csv"):
        p=ROOT/item["仓库文件"]
        with p.open("rb") as f:actual=hashlib.file_digest(f,"sha256").hexdigest()
        assert int(item["字节"])==p.stat().st_size and actual==item["SHA256"],p
    raw=list(rows(HERE/"scores.csv"));idx={(r["身份"],int(r["Tier"])):r for r in raw}
    assert len(idx)==len(raw)==608 and Counter(r["范围"] for r in raw)=={"官方子职":544,"底盘":52,"EGW对照":12}
    mass=Counter();combat=Counter();old=Counter();mixed=Counter();bard=Counter()
    for r in rows(HERE/"mission-levels.csv.gz"):
        k=r["身份"],int(r["Tier"]);lo,hi=TIER_LEVELS[k[1]-1];w=float(r["出现权重"])/(hi-lo+1);task=r["任务"]
        a=float(r["混合中心pp"]);b=float(r["诗人中心pp"])
        mass[k]+=w;mixed[k]+=w*a;bard[k]+=w*b
        if task==OLD:old[k]+=w*(a+b);combat[k]+=.6*w
        else:
            if task not in CIVIL:combat[k]+=w
            assert close(a,(float(r["后援分线pp"])+float(r["混合合流pp"]))/2)
            assert close(b,(float(r["后援分线pp"])+float(r["诗人合流pp"]))/2)
    bands={int(r["Tier"]):tuple(float(r[k]) for k in ("原始净增中心pp","档序中心","每pp档序斜率")) for r in rows(HERE/"conversion.csv")}
    for (k,t),r in idx.items():
        key=k,t;assert close(mass[key],1) and close(combat[key],.6)
        assert close(old[key],r["原三日净增pp"]) and close(mixed[key],r["扩展混合pp"]) and close(bard[key],r["扩展诗人pp"])
        assert close((mixed[key]+bard[key])/2,r["扩展净增pp"])
        s=float(r["综合定档分"]);i=min(len(GRADES)-1,int(s//STEP))
        assert GRADES[i]==r["新档"] and i<=INDEX[r["资格上限"]]
        assert close(project(float(r["扩展净增pp"]),bands[t],r["资格上限"])[1],s)
    for t in TIERS:
        for cap in ("S","S+","S++"):
            family=sorted((float(r["扩展净增pp"]),float(r["综合定档分"])) for r in raw if int(r["Tier"])==t and r["资格上限"]==cap)
            assert all(a[1]<=b[1] for a,b in zip(family,family[1:]))
    certs=defaultdict(lambda:defaultdict(set))
    for r in rows(HERE/"residual-levels.csv.gz"):
        pass_test=float(r["覆盖约束后的差pp"])>=float(r["需超替代pp"])-1e-10
        assert (r["通过"]=="True")==pass_test
        if pass_test:certs[r["身份"],int(r["Tier"])][r["残差检验"]].add(int(r["等级"]))
    for (k,t),r in idx.items():
        lo,hi=TIER_LEVELS[t-1];needed=(hi-lo+1)//2+1
        names={z for z,levels in certs[k,t].items() if len(levels)>=needed}
        double="同回合双重见证" in names and "常态伤害" in names and bool(names&{"三人先攻","三人豁免","关键一人豁免"})
        assert r["资格上限"]==("S++" if double else "S+" if names-{"同回合双重见证"} else "S")
    field=[(k,t,float(r["扩展净增pp"]),r["原综合档"]) for (k,t),r in idx.items() if r["范围"]=="官方子职"]
    for cls in CLASSES:
        other=[x for x in field if SUBJECTS[x[0]]!=cls]
        assert not any(SUBJECTS[x[0]]==cls for x in other)
        m,_=fit(other)
        for k,t,q,g in field:
            if SUBJECTS[k]==cls:
                r=idx[k,t];_,s,v=project(q,m[t],r["资格上限"])
                assert close(s,r["留职分"]) and v==r["留职档"]
    preview=(HERE/"index.md").read_text("utf-8");head,*blocks=re.split(r"^### T[1-4]$",preview,flags=re.M)
    assert len(blocks)==4
    assert re.findall(r"\(\.\./base-class-trial/sheets/(\w+)\.md\)",head)==sorted(CLASSES)
    for t,block in enumerate(blocks,1):
        lines=[s.strip("|").strip().split(" | ") for s in block.splitlines() if re.match(r"^\| \d+ \|",s)]
        official=sorted((r for (k,u),r in idx.items() if u==t and r["范围"]=="官方子职"),key=lambda r:(-Decimal(r["综合定档分"]),r["身份"].casefold()))
        assert len(lines)==len(official)==136
        for cells,r in zip(lines,official):
            place=1+sum(Decimal(x["综合定档分"])>Decimal(r["综合定档分"]) for x in official)
            assert int(cells[0])==place and cells[3]==f"{r['新档']}（{float(r['综合定档分']):.3f}）"
            assert "reviews/"+slug(SUBS[r["身份"]])+".md)" in cells[2]
    for (k,t),r in idx.items():
        p=BASE/"sheets"/(k+".md") if k in CLASSES else SUB/"reviews"/(slug(SUBS[k])+".md")
        text=p.read_text("utf-8")
        line=next(x for x in text.splitlines() if x.startswith(f"| T{t} |") and (" → " in x or k in CLASSES and x.startswith(f"| T{t} | **")))
        assert f"**{r['新档']}（{float(r['综合定档分']):.3f}）**" in line and "## 补入综合试算的功能题" in text
    for p in (HERE/"index.md",HERE/"protocol.md",NOTES/"2026-11-30-composite-score.md"):
        for link in re.findall(r"\]\(([^)\n]+)\)",p.read_text("utf-8")):
            if link.startswith(("http","#")):continue
            assert (p.parent/link.split("#")[0]).is_file(),(p,link)
    print("608 个定档分与原页、四张136行排序、13折整职外推、两次五轮模拟及同卡双岗均通过。")


if __name__=="__main__":check()

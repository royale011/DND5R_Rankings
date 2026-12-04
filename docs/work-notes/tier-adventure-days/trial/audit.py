"""核对逐级对照、版本、标定、排序与发布单页。"""
import argparse
from collections import Counter, defaultdict
from decimal import Decimal
import hashlib
import json
import re
from statistics import mean
from calculate import BASE,CACHE,CARDS,CLASSES,GRADES,HERE,NOTES,PREVIOUS,ROOT,SHELLS,SUB,SUBS,SUBJECTS,TIERS,TIER_LEVELS,csv_out,project,rows
from publish_trial import slug

OLD_PDK="Fighter/Purple Dragon Knight (Banneret)/SCAG"
NEW_PDK="Fighter/Banneret/FRHoF"

def digest(path):
    with path.open("rb") as stream:return hashlib.file_digest(stream,"sha256").hexdigest()

def validate(single_pages=True):
    rr=list(rows(HERE/"scores.csv"))
    assert Counter(r["范围"] for r in rr)=={"底盘":52,"官方子职":540,"EGW对照":12}
    base={(r["身份"],int(r["Tier"])):r for r in rr}
    assert len(base)==604 and {k for k,t in base}==set(SUBJECTS)
    assert OLD_PDK not in SUBJECTS and NEW_PDK in SUBJECTS
    receipts={}
    for tag in ("measured","repeat","rush","open"):
        a=json.loads((HERE/f"run-{tag}.json").read_text("utf8"));receipts[tag]=a
        for n in ("actors.mjs","actions.mjs","combat.mjs","scenes.mjs","high.mjs","finale.mjs","roll.mjs","inputs.py","run.py"):
            assert digest(HERE/n)==a[n],(tag,n)
        assert a["cards.json"]==digest(HERE.parent/"cards.json")
        assert a["inputs"]==receipts["measured"]["inputs"]
    assert receipts["measured"]["params"]["seed"]!=receipts["repeat"]["params"]["seed"]
    assert receipts["repeat"]["policy_receipt"]==digest(CACHE/"final/measured/run.json")
    by=defaultdict(list);by_day=defaultdict(list);seen=set();kinds=Counter()
    for r in rows(HERE/"day-levels.csv.gz"):
        k,lv,t,s=r["身份"],int(r["等级"]),int(r["Tier"]),r["队伍"]
        assert k!=OLD_PDK and 0<=float(r["本队交付%"])<=100+1e-8
        g=float(r["席位净增pp"])
        assert abs(float(r["本队交付%"])-float(r["替补交付%"])-g)<1e-8
        assert abs((float(r["第一批净增pp"])+float(r["第二批净增pp"]))/2-g)<1e-8
        row=k,lv,r["任务"],s
        assert row not in seen;seen.add(row);kinds[r["用途"]]+=1
        if r["用途"]=="中心":
            by[k,t,s].append(g);by_day[k,t,r["任务"]].append(g)
            if lv==20 and r["任务"]==CARDS[19]["name"]:
                assert abs(float(r["本队交付%"])-100*float(r["成功放逐比例"]))<1e-8
                assert float(r["曾到50HP比例"])+1e-10>=float(r["成功放逐比例"])
    assert kinds=={"中心":30200,"外部对照":1208}
    opponents={r["怪物或转移前本体"]:(int(r["先攻加值"]),int(r["敏捷豁免"])) for r in rows(HERE/"encounters.csv")}
    assert opponents["Fire Giant"]==(-1,3) and opponents["Lich"]==(17,10)
    extra=defaultdict(float)
    for r in rows(PREVIOUS/"components.csv.gz"):
        if r["任务"]!="三种共同日程":extra[r["身份"],int(r["Tier"])]+=float(r["对扩展分的贡献pp"])
    maps={int(r["Tier"]):tuple(float(r[k]) for k in ("原始净增中心pp","档序中心","每pp档序斜率")) for r in rows(HERE/"conversion.csv")}
    for (k,t),r in base.items():
        lo,hi=TIER_LEVELS[t-1]
        assert all(len(by[k,t,s])==5*(hi-lo+1) for s in SHELLS)
        q=mean(mean(by[k,t,s]) for s in SHELLS);total=q/2+extra[k,t]
        assert abs(q-float(r["新五日净增pp"]))<1e-8 and abs(total-float(r["新扩展净增pp"]))<1e-7
        _,score,rank=project(total,maps[t],r["资格上限"])
        assert score==float(r["综合定档分"]) and rank==r["综合档"]==GRADES[min(13,int(Decimal(r["综合定档分"])//5))]
        for i,c in enumerate("ABCDE"):
            assert abs(mean(by_day[k,t,CARDS[(t-1)*5+i]["name"]])-float(r[c+"日pp"]))<1e-8
        if single_pages:
            path=BASE/"sheets"/(k+".md") if k in CLASSES else SUB/"reviews"/(slug(SUBS[k])+".md")
            section=path.read_text("utf8").split("## 分阶段冒险日综合定档")[-1]
            assert f"| T{t} | **{rank}（{score:.3f}）**" in section,(k,t)
    text=(HERE/"index.md").read_text("utf8")
    assert "purple-dragon-knight-banneret-scag" not in text
    assert re.findall(r"/sheets/([A-Za-z]+)\.md",text.split("## 第一部分")[1].split("## 第二部分")[0])==sorted(CLASSES)
    for t in TIERS:
        table=text.split(f"### T{t}\n")[1].split("### ")[0]
        order=sorted((r for r in rr if r["范围"]=="官方子职" and int(r["Tier"])==t), key=lambda r:(-Decimal(r["综合定档分"]),r["身份"].casefold()))
        lines=[l for l in table.splitlines() if re.match(r"\| \d+ \|",l)]
        assert len(lines)==len(order)==135;prev=None
        for i,(line,r) in enumerate(zip(lines,order),1):
            v=Decimal(r["综合定档分"])
            if v!=prev:pos=i;prev=v
            assert line.startswith(f"| {pos} |") and slug(SUBS[r["身份"]])+".md)" in line
            assert f"**{r['综合档']}（{v:.3f}）**" in line
    for p in (HERE/"protocol.md",HERE/"index.md",HERE/"findings.md"):
        for link in re.findall(r"\]\(([^)\n]+)\)",p.read_text("utf8")):
            if not link.startswith(("http","#")):assert (p.parent/link.partition("#")[0]).is_file(),(p,link)
    print("604 个阶段分、135×4 排序、两种队伍 30,200 个中央与 1,208 个外部对照均相符。")

def sources():
    data=ROOT/"5etools-src/data"
    files=[HERE.parent/"cards.json",ROOT/"dpr/resource_matrix/subclasses/catalog.py",ROOT/"official-review-checklist.md",
           PREVIOUS/"scores.csv",PREVIOUS/"components.csv.gz",PREVIOUS/"residual-levels.csv.gz",BASE/"probes.csv.gz",SUB/"level-changes.csv.gz",
           BASE/"career-cards.csv",SUB/"career-inputs.csv.gz",SUB/"registry.py",SUB/"actor.py",BASE/"cards.py",BASE/"gear.py",
           PREVIOUS/"calibrate.py",ROOT/".codex/skills/official-dnd-ranking-review/references/ranking-scale.json",data/"items.json",data/"spells/spells-xphb.json"]
    files+=list(HERE.glob("*.py"))+list(HERE.glob("*.mjs"))+list(HERE.glob("run-*.json"))
    books={c["book"] for c in CARDS}|{"coa","cos","drde-twoo","tftyp-thsot"}
    files += [data/f"adventure/adventure-{k}.json" for k in books]
    from inputs import MOBS
    files += [data/f"bestiary/bestiary-{k.lower()}.json" for k in MOBS]
    files += [data/f"class/class-{c.lower()}.json" for c in CLASSES]
    files += [HERE/n for n in ("scores.csv","day-levels.csv.gz","conversion.csv","anchors.csv","sensitivity.csv.gz","folds.csv",
                              "eligibility.csv","retested-gates.csv.gz","encounters.csv","action-receipts.csv.gz","book-controls.csv","recovery-check.csv")]
    csv_out("sources.csv",["来源或产物","字节数","SHA256"],((p.relative_to(ROOT).as_posix(),p.stat().st_size,digest(p)) for p in sorted(set(files))))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--before-pages",action="store_true")
    validate(not p.parse_args().before_pages);sources()

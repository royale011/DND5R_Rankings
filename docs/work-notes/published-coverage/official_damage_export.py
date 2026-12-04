"""Export official D.P.R. at level and tier grain without replacing the historical release."""
import csv
import gzip
import io
import json
import math
import os
import sys
from collections import Counter,defaultdict
from pathlib import Path
from statistics import fmean
from tempfile import NamedTemporaryFile
from official_damage_atomic import replace
from functools import cache

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
from dpr.resource_matrix.model import CASES,CLASSES,CN,LANES,TIER_LEVELS,tier
from dpr.resource_matrix.scoring import grade
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses.catalog import SUPERSEDED,catalog
from dpr.resource_matrix.subclasses.report import KI,RANK_COLUMN,ACTOR_COLUMNS

HEAD=["身份","范围","职业","子职／底盘","来源","Tier","等级","分项","lane",KI,RANK_COLUMN,
      "本体加权有效%","部署加权有效%","稀少%","丰富%","配对上版%","改变pp","先前档位","条件EX见证",
      "N可归因%","own可归因%","N有效%","own有效%","规则指纹","投骰指纹","支援动作复核"]
HISTORY=ROOT/"docs/work-notes/dpr-class-matrix/official"

@cache
def sorrow_condition():
    from dpr.resource_matrix.subclasses.deployment_ex import COLUMNS,inherited_conditions
    from official_damage_sorrow import ID
    with (HISTORY/"deployment-ex.csv").open(encoding="utf-8-sig",newline="") as fp:
        original=[r for r in csv.DictReader(fp) if r["身份"]=="Fighter" and r["判定"]=="条件EX"]
    named=[r for r in inherited_conditions(original) if r["身份"]==ID]
    if not named:raise ValueError("哀恸骑士未匹配现役战士的具名见证")
    save("dpr-sorrow-conditional-ex.csv",COLUMNS,([r.get(k,"") for k in COLUMNS] for r in named))
    return {(int(r["等级"]),r["分项"]):r["等级"]+"级 "+r["任务"]+" · "+r["目标"] for r in named}
def oldtable(name):
    by="等级" if name=="levels" else "Tier"
    with (HISTORY/(name+".csv")).open(encoding="utf-8-sig",newline="") as f:
        return {(r["身份"],int(r[by]),r["分项"]):r for r in csv.DictReader(f)}

def save(name,head,rows):
    target=HERE/name
    with NamedTemporaryFile(dir=HERE,delete=False) as raw:
        path=Path(raw.name)
        if name.endswith(".gz"):
            gz=gzip.GzipFile(fileobj=raw,mode="wb",filename="",mtime=0,compresslevel=6)
            out=io.TextIOWrapper(gz,encoding="utf-8-sig",newline="")
        else:out=io.TextIOWrapper(raw,encoding="utf-8-sig",newline="")
        writer=csv.writer(out,lineterminator="\n");writer.writerow(head);writer.writerows(rows)
        out.flush()
        keep=out.detach()
        if name.endswith(".gz"):keep.close()
    replace(path,target)

def published_rows(chassis,lv,raw,specs,old):
    ek=next(s for s in specs.values() if s.name=="Eldritch Knight")
    if chassis=="EldritchKnight":
        raw[ek.key]=raw[chassis]
    for k,builds in raw.items():
        if k in SUPERSEDED:continue
        spec=specs.get(k)
        owner=spec.cls if spec else chassis
        title=spec.display if spec else CASES[chassis]
        kind=("EGW对照" if spec and spec.source=="EGW" else "官方子职" if spec else "底盘" if chassis in CLASSES else "独立构筑")
        release=spec.source if spec else "XPHB/EFA" if chassis in CLASSES else "构筑对照"
        weights=probabilities(chassis,lv,spec)
        if not weights.keys()<=builds.keys():
            raise ValueError((k,lv,"missing career",set(weights)-builds.keys()))
        for lane in LANES:
            values={name:math.fsum(w*builds[o][lane][name] for o,w in weights.items()) for name in ("base","unit","scarce","rich")}
            central=values["base"];unit=values["unit"]
            if not -1e-9<=unit<=central+1e-9 or central>(100/3 if lane.endswith("sustained") else 100)+1e-9:
                raise ValueError((k,lv,lane,values))
            oldrow=old.get((k,lv,CN[lane]),{})
            witness=oldrow.get("条件EX见证","")
            if k=="Fighter/Sorrow Knight/DnDBeyondDrops":
                witness=sorrow_condition().get((lv,CN[lane]),witness)
            yield [k,kind,CLASSES.get(owner,owner),title,release,tier(lv),lv,CN[lane],lane,central,
                   grade(lane,central,tier(lv)),central-unit,unit,values["scarce"],values["rich"],
                   oldrow.get(KI,""),central-float(oldrow[KI]) if oldrow else "",oldrow.get(RANK_COLUMN,""),
                   witness,*(math.fsum(w*builds[o][lane][projection][stat] for o,w in weights.items())
                     for stat in ("attributed","pct") for projection in ("N","own"))]
def publish(folders,select=(),partial=False):
    from official_damage import CACHE
    active=json.loads((CACHE/"active-run.json").read_text("utf-8"))
    from official_damage_retention import directory as retention_dir,changes,combine,run as restore_all
    if not partial and not select:
        from official_damage_egw import directory,compare
        for mode in ("tags","both"):
            for lv in range(1,21):
                if not (directory(mode)/f"Wizard-{lv}-filtered.json").is_file():
                    raise ValueError(("荒洲法表配对尚待完成",mode,lv))
        restore_all();compare()
    old=oldtable("levels");old_t=oldtable("tiers")
    specs={s.key:s for s in catalog()}
    allrows=[];cases=defaultdict(list)
    cache_root=CACHE/("preview-"+active["rules"]+"-"+active["dice"])
    cache_root.mkdir(parents=True,exist_ok=True)
    from official_damage import setup
    current_rules,current_dice,_,current_folders=setup()
    live=current_rules==active["rules"] and current_dice==active["dice"]
    for cls in CASES:
        if select and cls not in {k.split("/")[0] for k in select[1]}:continue
        for lv in range(1,21):
            path=select[0]/f"{cls}-{lv}-filtered.json" if select else folders[cls]/f"{cls}-{lv}-all.json"
            focus=None;ids=()
            if not select and cls=="Fighter":
                from official_damage_sorrow import directory,ID
                focus=directory()/f"Fighter-{lv}-filtered.json";ids=(ID,)
            if not select and cls=="Wizard":
                from official_damage_egw import directory,IDS
                focus=directory("tags")/f"Wizard-{lv}-filtered.json";ids=tuple(IDS)
            has=path.is_file();special=bool(focus and focus.is_file())
            if not has and not (partial and special):
                if select or partial:continue
                raise FileNotFoundError(path)
            corrected_file=retention_dir(active)/f"{cls}-{lv}.json"
            marks=[(str(p),p.stat().st_size,p.stat().st_mtime_ns) if p and p.is_file() else None for p in (path,focus,corrected_file)]
            stamp=json.dumps(marks,ensure_ascii=False)
            receipt=cache_root/f"{cls}-{lv}.json";converted=None
            if partial and receipt.is_file():
                old_receipt=json.loads(receipt.read_text("utf8"))
                if old_receipt["stamp"]==stamp:converted=old_receipt["rows"]
            if converted is None:
                raw=json.loads(path.read_text("utf8")) if has else {}
                if special:
                    new=json.loads(focus.read_text("utf8"))
                    if not has:raw[cls]=new[cls]
                    raw.update({k:new[k] for k in ids})
                elif focus and not partial:raise FileNotFoundError(focus)
                elif focus and (not live or folders[cls]!=current_folders[cls]):
                    for k in ids:raw.pop(k,None)
                retained=changes(cls,lv,active)
                raw=combine(raw,retained)
                converted=[]
                for row in published_rows(cls,lv,raw,specs,old):
                    if select and row[0] not in select[1]:continue
                    paid=sum(row[8] in lanes for lanes in retained.get(row[0],{}).values())
                    row.extend((active["rules"],active["dice"],paid));converted.append(row)
                if partial:
                    with NamedTemporaryFile(dir=cache_root,delete=False,mode="w",encoding="utf8") as fp:
                        json.dump(dict(stamp=stamp,rows=converted),fp,ensure_ascii=False,separators=(",",":"));tmp=Path(fp.name)
                    replace(tmp,receipt)
            for row in converted:
                allrows.append(row);cases[row[0],row[5],row[8]].append(row)
    phase=[]
    for (key,t,lane),rs in cases.items():
        a,b=TIER_LEVELS[t-1]
        if len(rs)!=b-a+1:
            if select or partial:continue
            raise ValueError((key,t,lane,"tier incomplete"))
        r=list(rs[0]);r[6]=""
        for i in (9,11,12,13,14,19,20,21,22):r[i]=fmean(x[i] for x in rs)
        r[25]=sum(x[25] for x in rs)
        r[10]=grade(lane,r[9],t)
        prior=old_t.get((key,t,CN[lane]),{})
        r[15]=prior.get(KI,"");r[16]=r[9]-float(r[15]) if prior else ""
        r[17]=prior.get(RANK_COLUMN,"");r[18]=prior.get("条件EX见证","")
        if key=="Fighter/Sorrow Knight/DnDBeyondDrops":
            r[18]=" / ".join(dict.fromkeys(v[18] for v in rs if v[18]))
        phase.append(r)
    if not select and not partial:
        expected=set(CASES)|specs.keys()
        if set(r[0] for r in phase)!=expected or len(phase)!=len(expected)*24 or len(allrows)!=len(expected)*120:
            raise ValueError(("incomplete official tables",len(allrows),len(phase),expected-set(r[0] for r in phase)))
        if len({(r[0],r[6],r[8]) for r in allrows})!=len(allrows):raise ValueError("重复的身份、等级或分项")
    prefix="dpr-sorrow-" if select else "dpr-ready-" if partial else "dpr-"
    save(prefix+"levels.csv.gz",HEAD,allrows);save(prefix+"tiers.csv",HEAD,phase)
    if not select:
        from official_damage_nova_pair import reconcile
        reconcile(allrows,partial)
    if partial:
        print("已完成的DPR逐级/整阶",len(allrows),len(phase))
    elif not select:
        changed=[r for r in phase if r[15]=="" or abs(r[16])>1e-9]
        save("dpr-changes.csv",HEAD,changed)
        from official_damage_evidence import write
        write(folders,allrows,phase)
        print("官方DPR",len(allrows),len(phase),"新身份格",sum(r[15]=="" for r in phase),"已存实值改变",sum(r[15]!="" and abs(r[16])>1e-9 for r in phase),"已存改档",sum(r[17]!="" and r[17]!=r[10] for r in phase))
    else:print("哀恸骑士已核逐级/整阶",len(allrows),len(phase))


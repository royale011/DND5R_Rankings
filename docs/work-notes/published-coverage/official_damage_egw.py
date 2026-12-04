"""A local two-school replay after the printed EGW spell-list audit."""
import argparse
import hashlib
import json
import os
import sqlite3
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
from official_damage import CACHE,ROOT,OPTIONAL_RULES_DICE,setup,bounded_dice
from official_damage_export import save
from dpr.resource_matrix.engine import SEED
from dpr.resource_matrix.subclasses.measure import compute
NAMES=("Chronurgy Magic","Graviturgy Magic")
IDS={"Wizard/"+n+"/EGW" for n in NAMES}
def directory(scope=None):
    h=hashlib.sha256()
    for p in ("subclasses/full_dunamancy.py","subclasses/full_wizards.py","subclasses/dunamancy_events.mjs",
              "subclasses/magen.py","subclasses/measure.py"):
        h.update((ROOT/"dpr/resource_matrix"/p).read_bytes())
    return CACHE/("egw-"+(scope or os.environ.get("DND5R_EGW_SPELL_SCOPE","tags"))+"-"+h.hexdigest()[:16])

def compare():
    import math
    from collections import defaultdict
    from statistics import fmean
    from dpr.resource_matrix.model import LANES,CN,tier
    from dpr.resource_matrix.scoring import grade
    from dpr.resource_matrix.subclasses.adoption import probabilities
    from dpr.resource_matrix.subclasses.catalog import catalog
    from official_damage_egw_choices import result as tested_choice
    from official_damage_retention import changes,combine
    meta=json.loads((CACHE/"active-run.json").read_text("utf8"))
    specs={s.key:s for s in catalog()};rows=[];tiers=defaultdict(list);tested=[]
    for lv in range(1,21):
        both=[directory(mode)/f"Wizard-{lv}-filtered.json" for mode in ("tags","both")]
        if not all(f.is_file() for f in both):return
        tables=[json.loads(f.read_text("utf8")) for f in both]
        combine(tables[0],changes("Wizard",lv,meta))
        for k in sorted(IDS):
            p=probabilities("Wizard",lv,specs[k])
            for lane in LANES:
                a,b=[math.fsum(w*t[k][o][lane]["base"] for o,w in p.items()) for t in tables]
                paid={};personal={};keep=0.
                for o,w in p.items():
                    old,new=(t[k][o][lane] for t in tables);paid[o]=new["base"]
                    personal[o]=[new[n]["attributed"] for n in ("N","own")]
                    if all(abs(v1-v2)<=1e-10 for v1,v2 in [(old["base"],new["base"]),
                            *((old[n][f],new[n][f]) for n in ("N","own") for f in ("attributed","pct"))]):continue
                    audit=tested_choice(k,lv,o,lane,old,new,meta);tested.append(audit)
                    paid[o]=audit[7];personal[o]=audit[16:18]
                    if audit[8]=="保留原准备":keep+=w
                value=math.fsum(w*paid[o] for o,w in p.items())
                pn=[math.fsum(w*tables[0][k][o][lane][n]["attributed"] for o,w in p.items()) for n in ("N","own")]
                pn.extend(math.fsum(w*personal[o][i] for o,w in p.items()) for i in (0,1))
                tiers[k,tier(lv),lane].append((a,value,b,100*keep,*pn))
                rows.append((k,tier(lv),lv,CN[lane],a,value,value-a,grade(lane,a,tier(lv)),grade(lane,value,tier(lv)),b,100*keep,*pn))
    for (k,t,lane),group in tiers.items():
        a,b,raw,keep,*pn=map(fmean,zip(*group));rows.append((k,t,"",CN[lane],a,b,b-a,grade(lane,a,t),grade(lane,b,t),raw,keep,*pn))
    save("dpr-egw-book-readings.csv",("身份","Tier","等级","分项","按星号%","同书全开%","差pp","按星号档","全开档",
         "整套较宽菜单单独实测%","保留原准备的固定人群%","按星号N可归因%","按星号own可归因%","同书全开N可归因%","同书全开own可归因%"),rows)
    save("dpr-egw-preparation-choices.csv",("身份","等级","固定选择","lane","严格法表实测%","扩展法表单独实测%",
         "合并全部合法候选实测%","采纳实测%","采用的准备方式","严格N路线","扩展N路线","合并N路线",
         "严格N可归因%","严格own可归因%","扩展单独N可归因%","扩展单独own可归因%","采纳N可归因%","采纳own可归因%"),tested)
def replay(lv,target):
    if directory()!=target:raise ValueError("EGW 源码在批次中途有变动")
    common,dice,numeric,files=setup();bounded_dice()
    target.mkdir(exist_ok=True)
    name=f"Wizard-{lv}-lanes.sqlite3"
    final=target/f"Wizard-{lv}-filtered.json"
    if final.is_file():return lv
    manifest=json.loads((CACHE/"active-run.json").read_text("utf-8"))
    standard=CACHE/manifest["folders"]["Wizard"];old_numeric=CACHE/("dice-"+manifest["dice"])/f"Wizard-{lv}.sqlite3"
    src=standard/f"Wizard-{lv}-all.json"
    prereg=target/f"Wizard-{lv}-matched-control.json"
    if src.is_file():
        proved=json.loads(src.read_text("utf-8"))
        prereg.write_text(json.dumps({"Wizard":proved["Wizard"]},ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    db=sqlite3.connect((target/name).as_uri(),uri=True,timeout=120)
    try:
        db.execute("CREATE TABLE IF NOT EXISTS result (key TEXT PRIMARY KEY,value TEXT NOT NULL) WITHOUT ROWID")
        for f in [standard/name,*CACHE.glob("egw-tags-*/"+name),*CACHE.glob("egw-both-*/"+name)]:
            if f.parent==target or not f.is_file():continue
            db.execute("ATTACH DATABASE ? AS old",(f.as_uri()+"?mode=ro",))
            db.execute("INSERT OR IGNORE INTO result SELECT key,value FROM old.result")
            db.commit();db.execute("DETACH DATABASE old")
    finally:db.close()
    predecessors=[CACHE/("dice-"+v)/f"Wizard-{lv}.sqlite3" for v in sorted(OPTIONAL_RULES_DICE) if v!=dice]
    compute(("Wizard",lv,256,8192,SEED,target,numeric,NAMES,prereg if prereg.is_file() else None,[old_numeric,*predecessors]))
    return lv

def main():
    cli=argparse.ArgumentParser();cli.add_argument("--levels",type=int,nargs="+",default=list(range(1,21)));cli.add_argument("--workers",type=int,default=1)
    cli.add_argument("--both",action="store_true",help="两学派均可选全组15项的同书解释")
    args=cli.parse_args()
    os.environ["DND5R_EGW_SPELL_SCOPE"]="both" if args.both else "tags"
    p=directory();p.mkdir(exist_ok=True)
    with ProcessPoolExecutor(max_workers=args.workers) as workers:
        jobs=[workers.submit(replay,i,p) for i in args.levels]
        for f in as_completed(jobs):print("EGW两个学派",f.result(),flush=True)
    compare()
if __name__=="__main__":main()


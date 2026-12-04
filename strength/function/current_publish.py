"""Publish completed joint worlds without replacing the independently reproducible former edition."""
import argparse
from collections import Counter
from contextlib import closing
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import sqlite3
import tempfile
from .core import *
from .current import store_path
from .current_control import file as control_path
from .store import FunctionStore
from .build import encode
from strength.storage import write_json

CURRENT_SOURCE=900001
SCHEMA="""
CREATE TABLE accepted(who TEXT,lv INTEGER,source INTEGER,panel BLOB,civil BLOB,day_file_sha TEXT,controlled_file_sha TEXT,PRIMARY KEY(who,lv)) WITHOUT ROWID;
CREATE TABLE additional(who TEXT,lv INTEGER,ward BLOB,alarm BLOB,joint BLOB,PRIMARY KEY(who,lv)) WITHOUT ROWID;
CREATE TABLE day_result(who TEXT,lv INTEGER,di INTEGER,team INTEGER,rep INTEGER,policy INTEGER,metrics TEXT,PRIMARY KEY(who,lv,di,team,rep)) WITHOUT ROWID;
CREATE TABLE field_result(who TEXT,lv INTEGER,job INTEGER,branch INTEGER,locked INTEGER,policy INTEGER,a REAL,b REAL,PRIMARY KEY(who,lv,job,branch,locked)) WITHOUT ROWID;
CREATE TABLE scope(key TEXT PRIMARY KEY,value TEXT) WITHOUT ROWID;
CREATE TABLE gate_level(who TEXT,lv INTEGER,predicate TEXT,record TEXT,PRIMARY KEY(who,lv,predicate)) WITHOUT ROWID;
CREATE TABLE gate_tier(who TEXT,tier INTEGER,environment TEXT,cap_start_score REAL,record TEXT,PRIMARY KEY(who,tier,environment)) WITHOUT ROWID;
"""


def load(path):return json.loads(gzip.decompress(path.read_bytes()))


def publish(directory,*,arcana=False,printed=False):
    directory=Path(directory)
    with tempfile.NamedTemporaryFile(dir=directory,prefix=".function-current-",delete=False) as f:tmp=Path(f.name)
    db=sqlite3.connect(tmp);numbers=Counter();changed=[];capsules={}
    try:
        db.executescript(SCHEMA)
        with FunctionStore(directory) as prior:
            keys=sorted(k for k,r in prior.names.items() if r["public"] and r["class_name"]=="Warlord" and k.removesuffix(LINKED).endswith("/KT-CLL"))
            if len(keys)!=18:raise ValueError(("source 316 identities/alternative shelves",len(keys)))
            from .arcana import THEURGY
            from .heliana import TARGETS as HEL
            from .missiles import TARGETS as MM
            from .steel import KEY as SMITH
            if arcana:keys.append(THEURGY)
            if printed:keys.extend((*HEL,*MM,SMITH))
            if printed:
                from .kernel import materialize
                programs={k:materialize(prior,"standard:missiles" if k in MM else "standard:heliana").name for k in (*HEL,*MM)}
                steel_program=materialize(prior,'standard:steel').name
            for lv in range(3 if arcana else 5,21):
                for key in keys:
                    if key not in (*HEL,*MM,THEURGY,SMITH) and lv<5:continue
                    src=CURRENT_SOURCE+(1 if key==THEURGY else 2 if key in HEL else 3 if key in MM else 4 if key==SMITH else 0)
                    dayfile=store_path(key,lv);ctlfile=control_path(key,lv)
                    d=load(dayfile);c=load(ctlfile)
                    if printed and key in programs and (d.get("physical_sources") or {}).get("executable")!=programs[key]:
                        raise ValueError(("true current rendered scenario program has not signed this card",key,lv))
                    if key==SMITH and d['physical_sources']['executable']!=steel_program:raise ValueError(('latest EFA firmware missing',key,lv))
                    if d["mismatches"] or c["mismatch"] or d["samples"]!=(2048 if key==SMITH else 512) or d["screen"]!=(160 if key==SMITH else 48):
                        raise ValueError(("incomplete same-world replay",key,lv))
                    old=prior._data(0 if key==SMITH else 1,key,lv,"standard",0)
                    if len(d["days"])!=len(old[0]) or len(d["fields"])!=2*len(old[1]):raise ValueError(("missing physical coordinates",key,lv))
                    civil=[*old[2]["civil"][:2],*c["transport_after"]]
                    if key in (*HEL,*MM,SMITH):
                        actual=c["after_special"];civil=[*actual["seal"],*c["transport_after"]]
                        db.execute("INSERT INTO additional VALUES (?,?,?,?,?)",(key,lv,*(encode(actual[n]) for n in ("ward","alarm","joint"))))
                        numbers["additional_controlled_actor_levels"]+=1
                    db.execute("INSERT INTO accepted VALUES (?,?,?,?,?,?,?)",(key,lv,src,encode(c["after"]),encode(civil),sha(dayfile),sha(ctlfile)))
                    for di,sh,j,p,pol,b,a,s in d["days"]:
                        db.execute("INSERT INTO day_result VALUES (?,?,?,?,?,?,?)",(key,lv,di,sh,j,pol,packed(a)))
                        numbers["day_confirmations"]+=1;numbers["changed_day_deliveries"]+=abs(a[0]-b[0])>1e-11
                        if printed and key==HEL[1] and lv>=14:
                            if len(a)!=21:raise ValueError(("capsule observations missing",key,lv,di))
                            for group in (f"T{tier(lv)}",f"T{tier(lv)}/day{di}"):
                                stats=capsules.setdefault(group,Counter())
                                for metric,value in zip(("first","first_ready","next","next_ready","after_dose","after_dose_ready","activated","recrafted"),a[13:],strict=True):
                                    stats[metric]+=round(value*d["samples"])
                    pair={}
                    for i,branch,locked,r,p,pol,b,a,s in d["fields"]:
                        row=pair.setdefault((i,branch,locked),[pol,None,None])
                        if row[0]!=pol:raise ValueError(("field training differs between confirmation seeds",key,lv,i,branch,locked))
                        row[1+r]=a
                        numbers["field_confirmations"]+=1;numbers["changed_field_confirmations"]+=abs(a-b)>1e-11
                    for (i,b,l),vals in pair.items():db.execute("INSERT INTO field_result VALUES (?,?,?,?,?,?,?,?)",(key,lv,i,b,l,*vals))
                    delta=sum(abs(x-y)>1e-11 for b,a in zip(c["before"],c["after"]) for x,y in zip(b,a))
                    numbers["controlled_cases"]+=44;numbers["changed_controlled_cases"]+=delta
                    numbers["actor_levels"]+=1
            db.executemany("INSERT INTO scope VALUES (?,?)",(("tier1","no uncommon/rare/very-rare allocation in the fixed inventory"),
                           ("non_warlords","no qualifying attunement in the tested party"),("joint_rule","all four source 316 publications applied in the same inventory, action/turn/dawn ledger and task")))
            db.commit()
    finally:db.close()
    if printed:
        from .capsule_windows import collect
        collect(directory)
    file=directory/"function-current.sqlite3"
    write_json(directory/"function-current-verification.json",{"complete":False,"phase":"installing verified task vectors before the independent qualification check","database":file.name})
    os.replace(tmp,file)
    with closing(sqlite3.connect(directory/"function.sqlite3")) as meta:
        meta.execute("INSERT OR REPLACE INTO evidence VALUES (?,?,?,?,?)",(CURRENT_SOURCE,"joint current publication-316 actions","function-current.sqlite3","linked by function-current-verification.json","same two complete confirmation worlds"))
        if arcana:
            src=ROOT/"5etools-src/data/class/class-cleric.json"
            meta.execute("INSERT OR REPLACE INTO evidence VALUES (?,?,?,?,?)",(CURRENT_SOURCE+1,"AU Modify Magic / Theurgy",src.relative_to(ROOT).as_posix(),sha(src),"all three ways to pay one shared Channel Arcana"))
        if printed:
            for n,p,label in ((2,"Loot Tavern; Heliana's Guide To Monster Hunting.json","funded culinary careers and timed biomancy"),
                              (3,"Mage Hand Press; Valda's Spire of Secrets - Player Pack 2.json","actual Magic Missile darts, refunds and shared orbit")):
                src=ROOT/"5etools-homebrew/collection"/p
                meta.execute("INSERT OR REPLACE INTO evidence VALUES (?,?,?,?,?)",(CURRENT_SOURCE+n,label,src.relative_to(ROOT).as_posix(),sha(src),"same-world original and paid physical-evidence overlays"))
            src=ROOT/'5etools-src/data/class/class-artificer.json'
            meta.execute('INSERT OR REPLACE INTO evidence VALUES (?,?,?,?,?)',(CURRENT_SOURCE+4,'EFA Battle Smith and Steel Defender',src.relative_to(ROOT).as_posix(),sha(src),'same owner turn, real movement, actions, reaction and a single daily Arcane Jolt pool'))
        meta.commit()
    with FunctionStore(directory) as store:
        for key in keys:
            for lv in range(1,21):
                for team in ("mixed","bard"):
                    old=store.level_vector(key,lv,"standard",team)
                    new=store.level_vector(key,lv,"standard",team,rules={"edition":"current"})
                    diff={k:new["modules_pp"][k]-old["modules_pp"][k] for k in MODULES}
                    if any(abs(x)>1e-11 for x in diff.values()):
                        changed.append({"identity":key,"level":lv,"team":team,"environments":["standard","setting"],"setting_share":0.,
                                        "before_pp":old["total_pp"],"current_pp":new["total_pp"],"delta_pp":new["total_pp"]-old["total_pp"],"modules":diff})
    receipt={"complete":False,"functional_joint_complete":True,"source":sha(PUB/"warlord-banners.json"),"measurements":dict(numbers),
             "changes":changed,"effect":"replayed jointly on the matched cards; gate and 2.41.4 verification have separate receipts","arcana_joint_complete":arcana,"printed_choices_complete":printed,
             "database":file.name,"sha256":sha(file)}
    if printed:
        from strength.damage.printed_choices import design
        receipt["printed_choices"]=design();receipt["printed_programs"]=programs;receipt['steel_program']=steel_program;receipt["capsule_participation"]={k:{**v,
            "first_ratio":v["first_ready"]/v["first"] if v["first"] else None,
            "next_ratio":v["next_ready"]/v["next"] if v["next"] else None,
            "rebuilt_after_actual_previous_use_ratio":v["after_dose_ready"]/v["after_dose"] if v["after_dose"] else None} for k,v in capsules.items()}
    write_json(directory/"function-current-verification.json",receipt)
    return {"counts":numbers,"changed":len(changed),"data":receipt["sha256"]}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("directory",type=Path);p.add_argument("--arcana",action="store_true");p.add_argument("--printed",action="store_true")
    a=p.parse_args();print(json.dumps(publish(a.directory,arcana=a.arcana,printed=a.printed),ensure_ascii=False))

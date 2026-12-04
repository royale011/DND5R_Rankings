"""Close a whole non-Paladin level when every current card already has a full numeric result."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import NamedTemporaryFile

from official_damage import CACHE,DEFAULT_ARCHIVE,ROOT,archive_inputs,setup
from official_damage_atomic import replace
from official_damage_signatures import fixed_inputs
from dpr.resource_matrix.engine import SEED
from dpr.resource_matrix.model import CASES,targets


def receipt(cls,lv,raw):
    shape=ast.literal_eval(raw);lane=shape[0][0] if isinstance(shape[0],tuple) else shape[0]
    data=dict(chassis=cls,level=lv,lane=lane,target=targets()[lv,lane],seed=SEED,samples=(256,8192),portfolio=raw)
    return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()


def complete(cls,lv,meta,verify=False):
    if cls=="Paladin":raise ValueError("圣武士另有不加权的职业对照卡，须走完整入口")
    folder=CACHE/meta["folders"][cls];folder.mkdir(exist_ok=True)
    file=folder/f"{cls}-{lv}-all.json";database=folder/f"{cls}-{lv}-lanes.sqlite3"
    if file.exists() and not verify:return None
    seeded=folder/f"{cls}-{lv}-verified-seed.json"
    if not seeded.exists():
        snap,old=archive_inputs(DEFAULT_ARCHIVE,cls,lv)
        if snap:
            actual=subprocess.run([sys.executable,"-B","-X","utf8",str(Path(__file__).with_name("official_damage.py")),
                "--seed-lanes",str(snap),str(old),cls,str(lv),str(database)],capture_output=True,text=True,encoding="utf8",check=True)
            seeded.write_text(actual.stdout.strip(),encoding="utf8")
    if not database.is_file():return (0,0,False)
    expected=fixed_inputs(cls,lv,meta)
    if cls=="EldritchKnight":expected={cls:expected[cls]}
    need={key for opts in expected.values() for col in opts.values() for key in col.values()}
    payloads={};db=sqlite3.connect(database.as_uri()+"?mode=ro",uri=True,timeout=60)
    try:
        for base,value in db.execute("SELECT key,value FROM result"):
            key=receipt(cls,lv,base)
            if key in need:
                actual=json.loads(value)
                if key in payloads and payloads[key]!=actual:raise ValueError((cls,lv,key,"相同输入输出不同"))
                payloads[key]=actual
    finally:db.close()
    if need!=payloads.keys():return len(payloads),len(need),False
    data={who:{o:{lane:payloads[h] for lane,h in axes.items()} for o,axes in cards.items()} for who,cards in expected.items()}
    if file.exists():
        if json.loads(file.read_text("utf8"))!=data:raise ValueError((cls,lv,"与常规整级入口不同"))
    elif not verify:
        with NamedTemporaryFile(mode="w",encoding="utf8",dir=folder,delete=False) as fp:
            json.dump(data,fp,ensure_ascii=False,separators=(",",":"));tmp=Path(fp.name)
        replace(tmp,file)
    return len(payloads),len(need),True


def main():
    a=argparse.ArgumentParser();a.add_argument("--classes",nargs="+",default=[c for c in CASES if c!="Paladin"])
    a.add_argument("--levels",nargs="+",type=int,default=list(range(1,21)));a.add_argument("--verify",action="store_true")
    args=a.parse_args();meta=json.loads((CACHE/"active-run.json").read_text("utf8"))
    if setup()[:2]!=(meta["rules"],meta["dice"]):raise ValueError("现行规则与批次不相同")
    for lv in args.levels:
        for cls in args.classes:
            row=complete(cls,lv,meta,args.verify)
            if row:print(cls,lv,*row,flush=True)

if __name__=="__main__":main()

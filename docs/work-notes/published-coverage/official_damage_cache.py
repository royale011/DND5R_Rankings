"""Reconcile archived raw dice by content key; never reuse an old winning route here."""
import csv
import json
import sqlite3
import sys
from pathlib import Path
from tempfile import gettempdir

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
from dpr.resource_matrix.subclasses.__main__ import fingerprint
from official_damage import CACHE,HIST_DICE,OPTIONAL_RULES_DICE
from official_damage_export import save

def prior_dirs(archive):
    # Each revision adds ONLY actions gated by fields its predecessor did not
    # emit. The DP, RNG, seed and old event handling are unchanged. A different
    # target, support mark, die minimum, trial count or schedule changes the key.
    master=Path(gettempdir())/"dnd5r-official-dpr"
    a=archive/"frozen-original/c3f6fca3bc82363f/dpr/resource_matrix"
    b=next((archive/"runs").glob("*/snapshot/dpr/resource_matrix"))
    c=next((archive/"owner-retention/release-candidates").glob("*/snapshot/dpr/resource_matrix"))
    versions=("94d07c104c61e874","598f3091309d2e69",HIST_DICE)
    for path,version in zip((a,b,c),versions):
        if fingerprint(path.rglob("*.mjs"))!=version:raise ValueError(("unverified simulator",path,version))
    d=fingerprint((ROOT/"dpr/resource_matrix").rglob("*.mjs"))
    if d not in OPTIONAL_RULES_DICE:raise ValueError(("new simulator needs a compatibility audit",d))
    paths=[master/("dice-"+versions[0]),*archive.glob("runs/*"+versions[1]+"*/dice-"+versions[1]),
           *archive.glob("ring-next/runs/*"+versions[2]+"*/dice-"+versions[2]),master/("dice-"+versions[2])]
    return paths,CACHE/("dice-"+d)

def merge(target,source):
    db=sqlite3.connect(target.as_uri(),uri=True,timeout=120)
    db.execute("CREATE TABLE IF NOT EXISTS dice(h BLOB PRIMARY KEY,v TEXT NOT NULL) WITHOUT ROWID")
    try:
        db.execute("ATTACH DATABASE ? AS archived",(source.as_uri()+"?mode=ro",))
        db.execute("BEGIN IMMEDIATE")
        disputed=db.execute("SELECT d.h,d.v,a.v FROM archived.dice a JOIN main.dice d USING(h) WHERE d.v<>a.v")
        for key,new,old in disputed:
            if json.loads(new)!=json.loads(old):raise ValueError(("different outcomes for the same physical hash",source,key.hex()))
        common=db.execute("SELECT COUNT(*) FROM archived.dice a JOIN main.dice d USING(h)").fetchone()[0]
        db.execute("INSERT OR IGNORE INTO main.dice SELECT h,v FROM archived.dice")
        added=db.execute("SELECT changes()").fetchone()[0]
        db.commit()
    finally:db.close()
    return common,added

def main():
    paths,dest=prior_dirs(Path(gettempdir())/"dnd5r-fighting-style-delta")
    dest.mkdir(parents=True,exist_ok=True)
    receipt=[]
    for folder in paths:
        for source in sorted(folder.glob("*.sqlite3"),key=lambda p:-p.stat().st_size):
            agreed,added=merge(dest/source.name,source)
            receipt.append((folder.name,source.name,agreed,added))
        print(folder.name,"累计",len(receipt),sum(r[3] for r in receipt),flush=True)
    save("dpr-dice-certificate.csv",("骰子版本","职业与等级","相同内容键交叉验证","新增物理骰式"),receipt)
if __name__=="__main__":main()


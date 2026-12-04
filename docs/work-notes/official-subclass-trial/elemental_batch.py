"""复用先前已发布并逐列配对验证的非元素配置；计算新版增加的固定元素配置。"""
import argparse,csv,gzip,hashlib,json,os,sys,tempfile,sqlite3
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from dpr.resource_matrix.model import CASES,OUT,LANES,CN
from dpr.resource_matrix.engine import SEED
from dpr.resource_matrix.subclasses.measure import compute
from dpr.resource_matrix.subclasses.report import label
from dpr.resource_matrix.subclasses.__main__ import fingerprint
from dpr.resource_matrix.subclasses.catalog import catalog

def caches(source=None):
    receipt=Path(tempfile.gettempdir())/"dnd5r-fighting-style-delta/owner-retention/current-run.json"
    src=Path(source) if source else Path(json.loads(receipt.read_text("utf-8-sig"))["root"])/"measurements"
    dirs=list(src.glob("results-*-256-8192-7313621-*"))
    out={cls:next(d for d in dirs if (d/f"{cls}-20-all.json").is_file()) for cls in CASES}
    matrix=ROOT/"dpr/resource_matrix"
    digest=fingerprint([*matrix.glob("*.py"),*matrix.glob("*.mjs"),*matrix.joinpath("subclasses").glob("*.py"),
                        ROOT/"dpr/area_routing.py",ROOT/"5etools-src/data/items.json",ROOT/"5etools-src/data/class/class-artificer.json"])
    path=ROOT/"tmp"/("dpr-elements-"+digest);path.mkdir(exist_ok=True)
    return out,path


def verify(prior):
    allrows={}
    specs={s.key:s for s in catalog() if s.cls=="Artificer"}
    for level in range(1,21):
        raw=json.loads((prior/f"Artificer-{level}-all.json").read_bytes())
        for key,data in raw.items():
            for opt,lanes in data.items():
                for lane,r in lanes.items():
                    allrows[key,str(level),CN[lane],label(opt,"Artificer",specs.get(key),level)]=r
    with gzip.open(OUT/"official/profiles.csv.gz","rt",encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if row["身份"].split("/")[0]!="Artificer":continue
            if "〔仿制元素" in row["配置"]:continue
            k=tuple(row[s] for s in ("身份","等级","分项","配置"))
            old=allrows.pop(k)
            for column,prop in (("条件未舍入%","base"),("稀少%","scarce"),("丰富%","rich"),("部署加权有效%","unit"),("无额外部署机会%","noLongPrep")):
                if abs(float(row[column])-old[prop])>1e-10:raise ValueError((k,column))
    if allrows:raise ValueError(("unpublished original profile",next(iter(allrows))))


def import_dice_and_lanes(previous,current,levels):
    """Copy committed SQLite pages, including when the donor still has a reader."""
    for lv in levels:
        for subpath in (Path("dice")/f"Artificer-{lv}.sqlite3",Path(f"Artificer-{lv}-lanes.sqlite3")):
            old=Path(previous)/subpath;new=current/subpath
            if not old.is_file() or new.exists():continue
            with sqlite3.connect(old.resolve().as_uri()+"?mode=ro",uri=True) as src,sqlite3.connect(new) as dst:
                src.backup(dst)

def run(workers,source=None,reuse=None):
    dirs,path=caches(source);prior=dirs["Artificer"];verify(prior)
    dice=path/"dice";dice.mkdir(exist_ok=True)
    for lv in range(1,10):
        dest=path/f"Artificer-{lv}-all.json"
        if not dest.exists():dest.write_bytes((prior/dest.name).read_bytes())
    levels=[lv for lv in reversed(range(10,21)) if not (path/f"Artificer-{lv}-all.json").exists()]
    if reuse:import_dice_and_lanes(reuse,path,levels)
    print("已逐配置配对旧结果。",path,len(levels),flush=True)
    with ProcessPoolExecutor(max_workers=workers) as p:
        jobs={p.submit(compute,("Artificer",lv,256,8192,SEED,path,dice,"all",prior/f"Artificer-{lv}-all.json")):lv for lv in levels}
        for j in as_completed(jobs):print(jobs[j],j.result(),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--workers",type=int,default=8);p.add_argument("--source",type=Path);p.add_argument("--reuse",type=Path)
    args=p.parse_args();run(args.workers,args.source,args.reuse)

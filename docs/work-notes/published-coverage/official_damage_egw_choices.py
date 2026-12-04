"""Let the broader EGW reading actually retain the narrower book's legal prepared actions."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import pickle
import subprocess
import sys
from tempfile import NamedTemporaryFile

from official_damage import CACHE,ROOT,OPTIONAL_RULES_DICE,bounded_dice
from official_damage_atomic import replace
sys.path.insert(0,str(ROOT))
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import LANES,targets
from dpr.resource_matrix.subclasses import measure
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.deployment import preparation


def union(*groups):
    out=[];seen=set()
    for group in groups:
        for row in group:
            key=repr(row)
            if key not in seen:seen.add(key);out.append(row)
    return out


def prepare(who,lv,option,out):
    spec=next(s for s in catalog() if s.key==who)
    start={l:engine.native("Wizard",lv,l) for l in LANES}
    data=measure.make_portfolios("Wizard",lv,spec,option,start)
    with NamedTemporaryFile(dir=out.parent,delete=False) as f:
        pickle.dump(data,f,protocol=5);temporary=Path(f.name)
    replace(temporary,out)


def result(who,lv,option,lane,strict,broad,meta):
    spec=next(s for s in catalog() if s.key==who)
    from dpr.resource_matrix.subclasses.full_dunamancy import table_spells
    if not table_spells(spec.name,False)<=table_spells(spec.name,True):raise ValueError("两套法表没有包含关系")
    folder=CACHE/("egw-choices-"+meta["rules"]+"-"+meta["dice"]);folder.mkdir(exist_ok=True)
    token=hashlib.sha256(repr((who,lv,option)).encode()).hexdigest()[:20]
    record=folder/(token+"-"+lane+".json")
    mark=(strict["base"],broad["base"])
    if record.exists():
        prior=json.loads(record.read_text("utf8"))
        if prior.get("policy")==2 and prior["mark"]==list(mark):return prior["row"]
    menus=[]
    for mode in ("tags","both"):
        p=folder/f"{token}-{mode}.pickle"
        if not p.exists():
            subprocess.run([sys.executable,"-B","-X","utf8",str(Path(__file__).resolve()),"--make",who,str(lv),option,str(p)],
                           check=True,env={**os.environ,"DND5R_EGW_SPELL_SCOPE":mode})
        with p.open("rb") as fp:menus.append(pickle.load(fp))
    merged={l:union(menus[0][l],menus[1][l]) for l in LANES}
    target=targets()[lv,lane];original=engine.extend
    resolved=[original("Wizard",lv,lane,m[lane],target) for m in (*menus,merged)]
    actions=union(*resolved)
    # A published strict sheet may already have recovered a previously chosen
    # legal assisted action that the normal top-two expansion crowded out.
    from dpr.retained_support import REGISTRY,registered,witnesses
    if REGISTRY.is_file():
        wants=registered(REGISTRY.stat().st_mtime_ns).get(("Wizard",lv),{}).get((who,option,lane),set())
        if wants:actions=union(actions,witnesses("Wizard",lv,lane,merged[lane],wants))
    bounded_dice("Wizard")
    samples=measure.JobCache(CACHE/("dice-"+meta["dice"])/f"Wizard-{lv}.sqlite3",
        [CACHE/("dice-"+d)/f"Wizard-{lv}.sqlite3" for d in OPTIONAL_RULES_DICE if d!=meta["dice"]])
    try:
        engine.extend=lambda cls,level,col,base,t:actions if col==lane else original(cls,level,col,base,t)
        _,_,actual=engine.solve_class_level("Wizard",lv,256,8192,engine.SEED,portfolios=merged,
                     lanes=[lane],party=True,deployments=preparation("Wizard",lv,spec,option),simulation=samples)
    finally:engine.extend=original;samples.close()
    joined=actual[lane]
    plans={"保留原准备":strict,"整套较宽菜单":broad,"同时纳入两套候选":joined}
    # A stronger single-target alternative can legitimately reprice an AoE
    # action. Its opportunity always comes from the full merged menu.
    preference=("同时纳入两套候选","整套较宽菜单","保留原准备")
    pick=preference[0] if lane.endswith("aoe") else max(preference,key=lambda label:plans[label]["base"])
    r=[who,lv,option,lane,strict["base"],broad["base"],joined["base"],plans[pick]["base"],pick,
       strict["N"]["route"],broad["N"]["route"],joined["N"]["route"],
       *(v[n]["attributed"] for v in (strict,broad,plans[pick]) for n in ("N","own"))]
    with NamedTemporaryFile(dir=folder,delete=False,mode="w",encoding="utf8") as fp:
        json.dump(dict(policy=2,mark=mark,row=r),fp,ensure_ascii=False,separators=(",",":"));tmp=Path(fp.name)
    replace(tmp,record);return r

if __name__=="__main__":
    cli=argparse.ArgumentParser();cli.add_argument("--make",nargs=4,required=True)
    who,lv,opt,out=cli.parse_args().make;prepare(who,int(lv),opt,Path(out))

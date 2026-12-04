"""Check the independent FLOW installation, then run the resumable scheduler within its actual CPU lease."""
from pathlib import Path
import argparse
import json
import os
import subprocess
import sys
import time
import traceback
from .store import ROOT

def save(path,payload):
    path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix(".writing")
    tmp.write_text(json.dumps(payload,ensure_ascii=False,indent=2),"utf8");os.replace(tmp,path)

def status_output(output):
    return Path(output)/"damage-work/flow-service.json"

def check(output):
    from .cards import all_builds
    from .edition import patch_proof
    from .scope import scope
    from .score import Reader
    from .banners import startup_controls
    from .store import connection
    if os.name!="posix":raise RuntimeError("the entertainment-period compute service is restricted to NERO-FLOW")
    from socket import gethostname
    if gethostname().casefold() not in ("nero-flow", "nero-flow.local"):raise RuntimeError(("unexpected compute host",gethostname()))
    proof=patch_proof()
    from strength.resources import Catalog
    with Catalog(output) as cat:
        assert len(cat.find("Everlasting Banner","item","KibblesWarlordPlayerPack"))==1
    if scope(output,"Bard")!="included":raise RuntimeError("published scope has not been verified on FLOW")
    for who in ("Fighter","base:Warlord/KT-CLL","Fighter/Brawler/XUA2023PlayersHandbookP7"):
        b=next(all_builds(who,3));assert b.ports["close_burst"]
    startup_controls()
    from .reference import make
    from .store import get_meta
    with connection(Path(output)/"damage.sqlite3") as existing:
        have=get_meta(existing,"damage_score_reference")
    if have is None or not have.get("provenance",{}).get("independent_comparison"):make(output,require_comparison=True)
    with Reader(output) as reader:
        values=reader.score_terms("Fighter",1)
        assert len(values)==20 and abs(sum(r["default_weight"] for r in values)-.1)<1e-12
    return proof

def main():
    p=argparse.ArgumentParser();p.add_argument("--output",type=Path,required=True);p.add_argument("--workers",type=int,default=8)
    p.add_argument("--check",action="store_true");s=p.parse_args()
    if s.check:
        print(json.dumps(check(s.output),ensure_ascii=False));return
    if os.name!="posix":raise RuntimeError("FLOW-only controller")
    out=s.output.resolve();state=status_output(out)
    prereq=(ROOT/"strength/flow_cpu.py",ROOT/"strength/damage/variant.py",ROOT/"5etools-src/data/class/class-fighter.json",
            ROOT/"5etools-homebrew/collection",ROOT/"5etools-unearthed-arcana",ROOT/"docs/work-notes/base-class-trial/gear.py",
            out/"public-scope-ready.json",out/"resource-index.sqlite3",out/"damage.sqlite3",out/"damage-actions.sqlite3")
    while True:
        missing=[str(f.relative_to(ROOT)) for f in prereq if not f.exists()]
        if missing:
            save(state,{"state":"waiting-for-input","missing":missing,"host":"NERO-FLOW","at":time.time()})
            time.sleep(25);continue
        prefix=[sys.executable,str(ROOT/"strength/flow_cpu.py"),"--tag","dpr",str(s.workers),"--",sys.executable,"-B","-u"]
        check_command=[*prefix,"-m","strength.damage.flowservice","--output",str(out),"--check"]
        pilot=subprocess.run(check_command,cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        if pilot.returncode:
            save(state,{"state":"waiting-for-verified-input","detail":pilot.stdout[-4000:],"at":time.time()})
            time.sleep(90);continue
        save(state,{"state":"running","source_check":pilot.stdout[-1600:],"workers":s.workers,"host":"NERO-FLOW","at":time.time()})
        dest=out/"damage-work/flow-production.log"
        with dest.open("a",encoding="utf8") as log:
            proc=subprocess.run([*prefix,"-m","strength.damage","queue","--output",str(out),"--workers",str(s.workers),"--group-size","3"],
                                cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,env={**os.environ,"OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1"})
        save(state,{"state":"completed" if not proc.returncode else "signed-partial-needs-retry","code":proc.returncode,
                    "log":str(dest),"at":time.time()})
        return
if __name__=="__main__":main()

"""Wait without claiming a physical core until the independently verified damage edition becomes authoritative."""
import argparse
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
from .core import ROOT
from strength.damage.store import digest


def watch(root):
    from strength.damage import published_edition
    root=Path(root).resolve();expected=digest(("strength-damage/v1","v2.41.4",{"resources":[],"scenes":[]}))
    while True:
        try:
            ok=published_edition(root,'classes')==expected
            checks=root/"function-damage-gates-migration.json"
            edition=root/"function-current-verification.json"
            current=json.loads(edition.read_bytes()) if edition.is_file() else {}
            if ok and current.get("complete") and current.get('steel_program') and len(current.get("printed_programs",{}))==4 and checks.is_file():
                tested=json.loads(checks.read_bytes())
                if tested["old_to_old_errors"]==0 and tested["function_current_sha256"]==current["sha256"]:break
        except (sqlite3.OperationalError,FileNotFoundError):pass
        time.sleep(55)
    command=[sys.executable,str(ROOT/"strength/flow_cpu.py"),"--tag","functional-merge","--wait","43200","1","--",sys.executable,
             "-B","-m","strength.function.damage_gates",str(root)]
    subprocess.run(command,cwd=ROOT,check=True)
    print("joint qualification table ready",root/"function-damage-gates.json",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("stage",type=Path);watch(p.parse_args().stage)

"""Manage only the vector generation's loopback broker, FLOW CPU quota and reversible AC profile."""
from __future__ import annotations

import argparse
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import uuid

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE.parent))
from remote_dice import broker
from remote_dice.flow_host import remote,ROOT,LOCK
from remote_dice.session import config
from remote_dice.stream import request
import flow_power
import manage

AREA=ROOT/"tmp/strength-vectors/flow"
END=AREA/"vector-broker.json"

def write(name,value):
    AREA.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=AREA,delete=False,mode="w",encoding="utf8") as f:
        json.dump(value,f,sort_keys=True,ensure_ascii=False,indent=2);f.write("\n");p=Path(f.name)
    os.replace(p,AREA/name)

def power(operation):
    # Keep the pre-existing executable and trusted host/firmware checks exactly
    # as measured, while giving this reservation a separate receipt and journal.
    flow_power.WORK=AREA;flow_power.HERE=AREA;flow_power.state=write
    flow_power.main(operation)
    receipt=AREA/"remote-power-receipt.json"
    if receipt.is_file():
        v=json.loads(receipt.read_bytes())
        v["本机复原入口"]="py -3.12 -B -X utf8 docs/work-notes/published-coverage/remote_dice/vector_service.py finish"
        v["计算代际"]="strength vectors"
        write(receipt.name,v)

def quota():
    prior=AREA/"quota-before.json"
    read="from pathlib import Path;p=Path.home()/'.cache/dnd5r-compute/cpu-quota.json';print(p.read_text('utf8') if p.exists() else 'null')"
    old=json.loads(remote(["python3","-c",read]).stdout)
    if not prior.exists():write(prior.name,{"previous":old,"applied":16})
    elif old!=json.loads(prior.read_bytes())["previous"] and old!={"total":16}:raise RuntimeError("CPU quota changed externally")
    lease=config()["remote"]+"/cpu_lease.py"
    remote(["python3",lease,"configure","16"])
    assert json.loads(remote(["python3","-c",read]).stdout)=={"total":16}

def status():
    if not END.is_file():return {"running":False}
    dt=json.loads(END.read_bytes());out=request(dt,{"op":"status","request":uuid.uuid4().hex},5)
    return {"running":True,"pid":dt["pid"],"tag":dt["tag"],**{k:v for k,v in out.items() if k not in ("request","ok")}}

def start():
    if END.exists():
        v=status()
        if v["workers"]!=8 or not v["shared"]:raise RuntimeError("unexpected running broker configuration")
        print(v);return
    power("enable")
    restored=json.loads((AREA/"z13-power.json").read_bytes())
    if not restored["active"] or restored["after"]["watts"]!=[75,93,93,93,93] or not restored["after"]["ac"]:
        raise RuntimeError("unconfirmed AC reservation")
    try:
        quota()
        command=[sys.executable,"-B","-X","utf8","-u",str(Path(__file__)),"serve"]
        options={"creationflags":subprocess.CREATE_NO_WINDOW|subprocess.CREATE_NEW_PROCESS_GROUP} if os.name=="nt" else {"start_new_session":True}
        with (AREA/"broker.log").open("ab") as out,(AREA/"broker.err").open("ab") as err:
            proc=subprocess.Popen(command,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=out,stderr=err,**options)
        for _ in range(75):
            if proc.poll() is not None:raise RuntimeError("vector broker exited during startup")
            if END.exists():
                s=status()
                if s["running"] and s["workers"]==8 and s["shared"]:
                    write("vector-start.json",{"utc":datetime.now(timezone.utc).isoformat(),"physical":config()["tag"],"started":s,
                                            "endpoint":str(END),"quota":16,"watts":restored["after"]["watts"]})
                    print("verified vector CPU endpoint",END,"workers",s["workers"],"quota",16);return
            time.sleep(.13)
        raise TimeoutError("could not verify vector broker readiness")
    except BaseException:
        finish();raise

def finish():
    manage.ENDPOINT=END;manage.WORK=AREA;manage.state=write
    manage.stop()
    if (AREA/"z13-power.json").exists():power("restore")
    manage.restore_quota()
    write("vector-finish.json",{"utc":datetime.now(timezone.utc).isoformat(),"stopped":not END.exists()})
    print("vector broker drained; power and CPU quota restored")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("op",choices=("start","status","serve","finish"));args=p.parse_args()
    if args.op=="start":start()
    elif args.op=="serve":
        broker.WORK=AREA;broker.state=write;broker.serve(8,45,END.name,shared=True)
    elif args.op=="status":print(json.dumps(status(),ensure_ascii=False))
    else:finish()

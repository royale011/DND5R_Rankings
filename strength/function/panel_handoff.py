"""Hand completed Windows panel receipts to the FLOW release at their durable boundaries."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import subprocess
import time
from .core import ROOT,sha
from .panel_transfer import pack
from strength.storage import write_json

import os
HOST=os.environ.get("DND5R_WORKER_HOST","dnd5r-worker")
REMOTE=os.environ.get("DND5R_WORKER_ROOT",".cache/dnd5r-strength/workspace")
SSH=["-o","BatchMode=yes","-o","StrictHostKeyChecking=yes","-o","ConnectTimeout=15"]


def command(cmd):
    return subprocess.run(cmd,cwd=ROOT,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)


def run(root):
    root=Path(root);source=root/"function-scc-panels";out=root/"function-scc-transfer";stage=root/"stage"
    while not all((source/"levels"/f"level-{lv}.json.gz").is_file() for lv in range(1,21)):time.sleep(55)
    signed=pack(source,out)
    if len(signed)!=20:raise ValueError(("incomplete actual SCC levels",signed))
    pending=root/"function-scc-handoff.json"
    while True:
        try:
            command(["ssh","-T",*SSH,HOST,f"mkdir -p {REMOTE}/tmp/strength-vectors/function-scc-transfer"])
            for n in signed:
                path=out/n;target=f"{REMOTE}/tmp/strength-vectors/function-scc-transfer/{n}"
                search=subprocess.run(["ssh","-T",*SSH,HOST,f"sha256sum {target}"],capture_output=True,cwd=ROOT)
                if search.returncode or search.stdout.decode().split()[0]!=sha(path):
                    command(["scp","-l","32768","-q",*SSH,str(path),HOST+":"+target+".incoming"])
                    command(["ssh","-T",*SSH,HOST,f"mv {target}.incoming {target}"])
            remote=("cd "+REMOTE+" && python3 strength/flow_cpu.py --tag functional-merge --wait 43200 1 -- bash -c "
                    "'python3 -B -m strength.function.panel_transfer extract tmp/strength-vectors/function-scc-transfer tmp/strength-vectors/function-scc-panels "
                    "&& python3 -B -m strength.function.counterfactual tmp/strength-vectors/stage tmp/strength-vectors/function-scc-panels "
                    "&& python3 -B -m strength.function.seal tmp/strength-vectors/stage'")
            command(["ssh","-T",*SSH,HOST,remote])
            for n in ("function-counterfactual.sqlite3","function-counterfactual.json"):
                command(["scp","-q",*SSH,HOST+":"+REMOTE+"/tmp/strength-vectors/stage/"+n,str(stage/(n+".received"))])
            local=json.loads((stage/"function-counterfactual.json.received").read_bytes());file=stage/"function-counterfactual.sqlite3.received"
            if not local["complete"] or sha(file)!=local["sha256"]:raise ValueError("transferred final SCC functional result failed readback")
            os.replace(file,stage/"function-counterfactual.sqlite3");os.replace(stage/"function-counterfactual.json.received",stage/"function-counterfactual.json")
            write_json(pending,{"complete":True,"archive":local,"inputs":{n:sha(out/n) for n in signed}});return
        except subprocess.CalledProcessError as e:
            msg=e.stderr.decode(errors="replace")[-2000:] if e.stderr else ""
            transport=e.returncode==255 or any(n in msg.lower() for n in ("connection reset","connection timed out","connection closed","network is unreachable","lost connection"))
            write_json(pending,{"complete":False,"transport_retry":transport,"reason":msg})
            if not transport:raise
            time.sleep(55)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);run(p.parse_args().root)

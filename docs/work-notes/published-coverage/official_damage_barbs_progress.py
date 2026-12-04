"""Monitor SCC source receipts. Only a signed full handoff may replace the staged manifest."""
from datetime import datetime,timezone
import argparse
import hashlib,os,sys
import json
import time
from functools import lru_cache
from official_damage_barbs_inputs import SCRATCH,OUT,original,entry,key_digest
from official_damage_barbs_run import stamp
from official_damage_barbs_full import revision
from official_damage_barbs_publish import personal,full
from official_damage_barbs_handoff import handoff

@lru_cache(maxsize=1024)
def valid_reserved(path,mtime,size):
    from official_damage_barbs_publish import load
    from official_damage_barbs_reserved import receipt
    return load(path).get("sourceReaction")==receipt()

def snapshot():
    p,f=stamp(),revision()
    pn={q.name for q in (SCRATCH/("personal-"+p[:16])).glob("*.json.gz")}
    fc={q.name for q in (SCRATCH/("full-"+f[:16])).glob("*.json.gz")}
    cells={};source=original();a=b=0
    for k,lv,lane in source:
        who="EldritchKnight" if k.startswith("Fighter/Eldritch Knight/") else k
        key=who,lv
        if key not in cells:
            from official_damage_barbs_reserved import applicable
            name=key_digest(who)[:18]+f"-{lv}.json.gz";paid=entry(k,lv)[0];ok=name in pn
            if ok and applicable(k,lv):
                file=SCRATCH/("personal-"+p[:16])/name;stats=file.stat()
                ok=valid_reserved(file,stats.st_mtime_ns,stats.st_size)
            cells[key]=((not paid or ok),name in fc)
        personal_ready,full_ready=cells[key];a+=personal_ready;b+=personal_ready and full_ready
    return p,f,int(a),int(b)
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--watch",action="store_true");args=parser.parse_args()
    previous=None;last=(0,0);source=None
    from official_damage_barbs_inputs import HERE
    version=lambda:hashlib.sha256(b'\0'.join((HERE/n).read_bytes() for n in ('official_damage_barbs_progress.py','official_damage_barbs_publish.py','official_damage_barbs_handoff.py','official_dpr_party_policies.py'))).digest()
    initial=version()
    while True:
        if args.watch and initial!=version():os.execv(sys.executable,[sys.executable,*sys.orig_argv[1:]])
        p,v,a,b=snapshot()
        if source and source!=(p,v):raise SystemExit("SCC物理签名变化，等待新版本核查")
        source=p,v
        if previous!=(a,b):
            print(datetime.now(timezone.utc).isoformat(),"SCC个人与全资源",a,b,"/18360",flush=True)
            previous=a,b
            if b-last[1]>=360 or not last[1] and b or b==18360:
                full();handoff();last=(a,b)
            elif a-last[0]>=180 or not last[0] and a:
                personal();handoff();last=(a,last[1])
        if not args.watch or a==b==18360:return
        for _ in range(4):time.sleep(45)
if __name__=="__main__":main()

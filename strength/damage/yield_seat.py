"""Yield a borrowed elastic core only after the just-completed fixed score was committed."""
from pathlib import Path
import json
import os
import time

class ElasticYield(Exception):
    pass

class PCLoanCheckpoint(Exception):
    pass

def pc_due():
    core=os.environ.get("DND5R_PC_LOAN_SLOT");work=os.environ.get("DND5R_PC_LOAN_FOLDER")
    if os.name!="nt" or not work or core not in ("10","12","14"):return False
    deadline=float(os.environ.get("DND5R_PC_LOAN_DEADLINE","inf"))
    return time.monotonic()>=deadline or (Path(work)/("assist"+core+".pause")).is_file()

def due(output):
    if os.name=='posix' and os.environ.get('DND5R_CROSS_ELASTIC_SLOT')=='1':
        from .lease_priority import waiting
        now=time.monotonic();last=getattr(due,'cross_lease_poll',(0.,False))
        if now>=last[0]:last=(now+4.,bool(waiting()));due.cross_lease_poll=last
        if last[1]:return True
    slot=os.environ.get("DND5R_FLOW_SPARE_SLOT","")
    if os.name=="posix" and slot.isdigit():
        from .flow_lending import may_continue
        return not may_continue(output,int(slot))
    if os.name!="posix" or os.environ.get("DND5R_VECTOR_FLOW_LANE")!="elastic":return False
    f=Path(output)/"damage-work/elastic-loan.json"
    if not f.is_file():return False
    try:signal=json.loads(f.read_bytes())
    except (FileNotFoundError,ValueError):return False
    if signal.get("status")!="draining already claimed child; no further submission":return False
    if os.getpid() not in signal.get("children",()):return False
    return any((Path("/proc")/str(pid)).is_dir() for pid in signal.get("waiting",()))

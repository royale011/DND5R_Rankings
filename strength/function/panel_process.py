"""Keep setup caches within one immutable SCC regime; the two regimes never share objects."""
from contextlib import redirect_stdout
import io
import json
import os
import time
import subprocess
import sys
import traceback
from .core import ROOT,packed


def leave_reassigned_worker():
    """A one-use request for this old scheduler is consumed before a new arm begins."""
    if os.name!="nt":return
    pid=os.getppid()
    token=ROOT/"tmp/strength-vectors/function-scc-panels/handover"/f"parent-{pid}.json"
    if not token.is_file():return
    receipt=json.loads(token.read_bytes())
    if receipt.get("parent")!=pid or not 0<=time.time()-receipt["created"]<3600:return
    token.rename(token.with_suffix(".consumed"))
    print("released the previous one-shot scheduler before beginning a new arm",file=sys.stderr)
    raise SystemExit(75)


class Pair:
    def __init__(self):
        self.processes={};self.family=None
    def close(self):
        for p in self.processes.values():
            if p.poll() is None:
                p.stdin.close()
                p.wait()
        self.processes.clear()
    def arm(self,co,key,lv,mode):
        # The official deck installs cached_property on the old Card class;
        # optional published cards retain regular properties on that type.
        family="official" if co==0 else "expanded"
        if self.family!=family:
            self.close();self.family=family
        p=self.processes.get(mode)
        if p is None:
            p=subprocess.Popen([sys.executable,"-B","-X","utf8","-m","strength.function.panel_process",mode],
                               stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=0,cwd=ROOT)
            self.processes[mode]=p
        p.stdin.write((packed([co,key,lv])+"\n").encode())
        p.stdin.flush()
        r=p.stdout.readline()
        if not r:raise RuntimeError(("SCC controlled evaluator exited",co,key,lv,mode,p.poll()))
        obj=json.loads(r)
        if "error" in obj:raise RuntimeError(obj["error"])
        return obj["panel"]


def serve(mode):
    from .control_worker import run
    for line in sys.stdin.buffer:
        co,key,lv=json.loads(line)
        try:
            with redirect_stdout(io.StringIO()):
                panel=run({"cohort":co,"identity":key,"level":lv,"mode":mode,"flags":[]})["panel"]
            answer={"panel":panel}
        except Exception:
            answer={"error":traceback.format_exc()}
        sys.stdout.buffer.write((packed(answer)+"\n").encode());sys.stdout.buffer.flush()


if __name__=="__main__":serve(sys.argv[1])

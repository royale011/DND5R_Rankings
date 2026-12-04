"""A foreground Windows lease for the new vector jobs on NERO-PC."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
ROLES={
    "dpr":(2,4,6,8),
    "function":(10,12),
    # The returned functional seat uses the same core-10.lock under both tags.
    "dpr-loan10":(10,),
    "function12":(12,),
    "dpr-loan12":(12,),
    "orchestration":(14,),
}

def main():
    import msvcrt
    parser=argparse.ArgumentParser()
    parser.add_argument("--tag",choices=tuple(ROLES),required=True)
    parser.add_argument("--slots",type=int,default=1)
    parser.add_argument("--wait",type=float,default=900)
    parser.add_argument("command",nargs=argparse.REMAINDER)
    args=parser.parse_args();command=args.command[1:] if args.command[:1]==["--"] else args.command
    if not command or not 1<=args.slots<=len(ROLES[args.tag]):parser.error("supply one foreground command and a permitted number of physical cores")
    if os.name!="nt" or platform.node().upper()!="NERO-PC" or os.cpu_count()!=16:raise RuntimeError("This topology contract is for the verified 8-core NERO-PC")
    root=ROOT/"tmp/strength-vectors";policy=root/"execution-policy.json"
    directory=root/"windows-cpu-leases";directory.mkdir(exist_ok=True)
    until=time.monotonic()+args.wait
    while True:
        if not json.loads(policy.read_bytes()).get("new_local_cpu_workers"):raise RuntimeError("Windows vector execution is currently paused")
        handles=[];cores=[]
        for cpu in ROLES[args.tag]:
            f=(directory/f"core-{cpu:02}.lock").open("a+b")
            if f.tell()==0:f.write(b"0");f.flush()
            f.seek(0)
            try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            except OSError:f.close();continue
            handles.append(f);cores.append(cpu)
            if len(cores)==args.slots:break
        if len(cores)==args.slots:break
        for f in handles:f.close()
        if time.monotonic()>=until:raise TimeoutError("requested physical seats occupied")
        time.sleep(.2)
    try:
        kernel=ctypes.WinDLL("kernel32",use_last_error=True)
        kernel.GetCurrentProcess.restype=ctypes.c_void_p
        kernel.SetProcessAffinityMask.argtypes=(ctypes.c_void_p,ctypes.c_size_t)
        mask=sum(1<<i for i in cores)
        if not kernel.SetProcessAffinityMask(kernel.GetCurrentProcess(),mask):raise ctypes.WinError(ctypes.get_last_error())
        env=dict(os.environ,DND5R_VECTOR_CPU_MASK=hex(mask),DND5R_VECTOR_WORKER_KIND=args.tag)
        for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):env[k]=str(args.slots)
        with subprocess.Popen(command,env=env) as child:
            print(json.dumps({"host":"NERO-PC","tag":args.tag,"cores":cores,"mask":hex(mask),"pid":child.pid}),file=sys.stderr,flush=True)
            return child.wait()
    finally:
        for f in handles:f.close()

if __name__=="__main__":raise SystemExit(main())

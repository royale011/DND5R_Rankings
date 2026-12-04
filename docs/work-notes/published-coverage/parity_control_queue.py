"""Finish outstanding controlled levels in fresh interpreters to release level-specific caches."""
import argparse
import ctypes
import json
import os
import struct
import subprocess
import sys
import time
from pathlib import Path
from library import HERE,TMP
from run_trial import digest


def available_gib():
    if os.name!="nt":return float("inf")
    buf=ctypes.create_string_buffer(64);struct.pack_into("I",buf,0,64)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(buf)):raise OSError("GlobalMemoryStatusEx")
    return struct.unpack_from("Q",buf,16)[0]/2**30


def finished(root,group,level):
    folder=root/group;name=f"level-{level}.json.gz"
    path=folder/"legacy"/f"level-{level}.receipt.json"
    if not path.is_file():return False
    receipt=json.loads(path.read_text("utf8"))
    return (receipt.get("mode")=="joint" and receipt.get("result")==digest(folder/"legacy"/name)
            and receipt.get("input")==digest(folder/"legacy-in"/name)
            and receipt.get("ward")==digest(root/"ward-engine/ward_rolls.mjs"))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=TMP/"parity-joint-controls")
    parser.add_argument("--reserve-gib",type=float,default=12)
    args=parser.parse_args()
    jobs=[(g,l) for l in range(1,21) for g in ("production","shelves") if not finished(args.root,g,l)]
    print(len(jobs),"outstanding controlled levels",flush=True)
    for i,(group,lv) in enumerate(jobs,1):
        while available_gib()<args.reserve_gib:time.sleep(25)
        subprocess.run([sys.executable,"-X","utf8",str(HERE/"parity_controls.py"),"--root",str(args.root),
                        "--group",group,"--levels",str(lv),"--workers","1"],check=True)
        if not finished(args.root,group,lv):raise ValueError(("unfinished controlled level",group,lv))
        print(i,len(jobs),group,lv,flush=True)

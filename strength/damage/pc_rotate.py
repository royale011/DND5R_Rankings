"""Exchange one old PC consumer only at a completed exported character/level; no active dice child is killed."""
import argparse
import ctypes as c
from ctypes import wintypes as w
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from .assignment import SLOTS
from .store import ROOT

def main():
    p=argparse.ArgumentParser();p.add_argument("--slot",type=int,required=True);p.add_argument("--pid",type=int)
    p.add_argument("--no-start",action="store_true");a=p.parse_args()
    if os.name!="nt":raise ValueError("Windows handover only")
    if sys.version_info[:2]!=(3,12) or "mingw" in sys.executable.lower():raise ValueError("requires the verified native MSVC Python 3.12 process inspector")
    sys.path.insert(0,str(ROOT/"tmp/extension-damage"));from snapshot_processes import snapshot,k
    from pause_legacy_dpr import checked_handles
    directory=ROOT/"tmp/strength-vectors/pc-production"/SLOTS[a.slot][0]
    t=snapshot();target={pid for pid,(par,name,_,cmd) in t.items() if name=="python.exe" and " -m strength.damage.pc_worker " in cmd
                         and " -m strength.windows_cpu " not in cmd and cmd.endswith("--slot "+str(a.slot))}
    if a.pid is not None:target={p for p in target if p==a.pid}
    if len(target)!=1:raise ValueError(("exactly one existing producer must be positively identified",target))
    exports=directory/"exports";exports.mkdir(exist_ok=True,parents=True)
    k.FindFirstChangeNotificationW.argtypes=(w.LPCWSTR,w.BOOL,w.DWORD);k.FindFirstChangeNotificationW.restype=w.HANDLE
    k.FindNextChangeNotification.argtypes=(w.HANDLE,);k.FindCloseChangeNotification.argtypes=(w.HANDLE,)
    k.WaitForSingleObject.argtypes=(w.HANDLE,w.DWORD);k.WaitForSingleObject.restype=w.DWORD
    k.TerminateProcess.argtypes=(w.HANDLE,w.UINT);k.TerminateProcess.restype=w.BOOL
    old=next(iter(target),None);signature=t[old][3] if old else None
    notification=k.FindFirstChangeNotificationW(str(exports),False,1)
    if notification in (None,w.HANDLE(-1).value):raise OSError(c.get_last_error())
    initial={x.name for x in exports.glob("*.json.gz")};signed=None
    try:
        while old:
            z=snapshot()
            if old not in z or z[old][3]!=signature:break
            changed=k.WaitForSingleObject(notification,30000)
            if changed==258:continue
            if changed!=0:raise OSError(c.get_last_error())
            k.FindNextChangeNotification(notification)
            fresh={x.name for x in exports.glob("*.json.gz")}-initial
            if not fresh:continue
            initial.update(fresh)
            z=snapshot()
            if old not in z or z[old][3]!=signature:break
            if any(par==old and name=="node.exe" and "--stream" in cmd for par,name,_,cmd in z.values()):
                continue
            handles=checked_handles(z,{old:"signed vector PC cohort"})
            if old not in handles:continue
            h=handles[old]
            try:
                signed=sorted(fresh)[0]
                if not k.TerminateProcess(h,130):raise c.WinError(c.get_last_error())
                k.WaitForSingleObject(h,3000)
            finally:k.CloseHandle(h)
            break
    finally:k.FindCloseChangeNotification(notification)
    record={"former_pid":old,"complete_export":signed,"time":time.time(),"node_child_absent":True,"slot":a.slot}
    (directory/"handover.json").write_text(json.dumps(record,indent=2),"utf8")
    if a.no_start:return 0
    command=[sys.executable,"-B","-u","-m","strength.windows_cpu","--tag","dpr","--slots","1","--wait","86400","--",
             sys.executable,"-B","-X","utf8","-u","-m","strength.damage.pc_worker","--source","tmp/strength-vectors/stage","--work","tmp/strength-vectors/pc-production","--slot",str(a.slot)]
    return subprocess.run(command,check=False).returncode
if __name__=="__main__":raise SystemExit(main())

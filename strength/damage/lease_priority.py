"""Queue management uses actual FLOW lease waiters, validated by argv and Linux PID handles."""
from pathlib import Path
import os
import subprocess
import sys
import time

TAGS={"functional-merge","function-final-audit","dpr-source-publish"}
UNIT="dnd5r-strength-damage-elastic1-20261203.service"

def waiting():
    result=[]
    for p in Path("/proc").iterdir():
        if not p.name.isdigit() or int(p.name)==os.getpid():continue
        try:args=[s.decode(errors="replace") for s in (p/"cmdline").read_bytes().split(b"\0") if s]
        except (FileNotFoundError,PermissionError,ProcessLookupError):continue
        if len(args)<5 or not any(Path(s).name=="flow_cpu.py" for s in args[1:3]):continue
        tag=args[args.index("--tag")+1] if "--tag" in args and args.index("--tag")+1<len(args) else ""
        if tag in TAGS:result.append(int(p.name))
    return result

def main():
    marker=Path("tmp/strength-vectors/stage/damage-work/functional-priority-complete.json")
    while not marker.exists():
        candidates=waiting()
        if candidates:
            older=subprocess.run(["systemctl","--user","list-units","--type=service","--state=running","--plain","--no-legend",
                                   "dnd5r-strength-elastic-handoff-*"],capture_output=True,text=True).stdout.strip()
            running=subprocess.run(["systemctl","--user","is-active","--quiet",UNIT]).returncode==0
            if not older and running:
                subprocess.run([sys.executable,"-Bu","-m","strength.damage.elastic",*[str(x) for x in candidates]],check=False)
        time.sleep(4.)
if __name__=="__main__":main()

"""Lend the elastic FLOW seat to a real waiting functional job after the assigned child commits."""
from pathlib import Path
import argparse,datetime,json,os,select,signal,subprocess,sys,time

UNIT="dnd5r-strength-damage-elastic1-20261203.service"

def status(key):
    return subprocess.check_output(["systemctl","--user","show",UNIT,"-p",key,"--value"],text=True).strip()

def wait_terminated(pid,seconds=None):
    try:fd=os.pidfd_open(pid)
    except ProcessLookupError:return
    try:
        tracker=select.poll();tracker.register(fd,select.POLLIN);tracker.poll(None if seconds is None else round(seconds*1000))
    finally:os.close(fd)

def main():
    root=Path.cwd();out=root/"tmp/strength-vectors/stage";receipt=out/"damage-work/elastic-loan.json"
    p=argparse.ArgumentParser();p.add_argument("waiting",type=int,nargs="+");a=p.parse_args()
    master=int(status("MainPID"))
    if master<=1:raise ValueError("no verified elastic dispatcher")
    argv=Path(f"/proc/{master}/cmdline").read_bytes().replace(b"\0",b" ")
    live=Path(f"/proc/{master}/environ").read_bytes().split(b"\0")
    if b"-m strength.damage queue" not in argv or b"DND5R_VECTOR_FLOW_LANE=elastic" not in live:raise ValueError("wrong elastic task")
    waiting_fds=[]
    for pid in a.waiting:
        try:waiting_fds.append((pid,os.pidfd_open(pid)))
        except ProcessLookupError:continue
    if not waiting_fds:return
    os.kill(master,signal.SIGSTOP)
    try:
        group=Path("/sys/fs/cgroup")/status("ControlGroup").lstrip("/")
        children=[]
        for pid in map(int,(group/"cgroup.procs").read_text().split()):
            if pid==master:continue
            cmd=Path(f"/proc/{pid}/cmdline")
            if not cmd.is_file():continue
            try:s=cmd.read_bytes().replace(b"\0",b" ")
            except FileNotFoundError:continue
            if b"spawn_main" in s or b"--stream" in s and b"node" in s:children.append(pid)
        note={"status":"draining already claimed child; no further submission","master":master,"children":children,"waiting":a.waiting,"at":time.time()}
        receipt.write_text(json.dumps(note,indent=2),"utf8")
        for pid in children:wait_terminated(pid)
        # The one-shot multiprocessing child has exited. Only the stopped
        # dispatcher and non-computing tracker can remain in this unit.
        subprocess.run(["systemctl","--user","kill","--signal=SIGKILL","--kill-whom=main",UNIT],check=True)
        subprocess.run(["systemctl","--user","stop",UNIT],check=False)
    except Exception:
        try:os.kill(master,signal.SIGCONT)
        except ProcessLookupError:pass
        raise
    note.update(status="seat released to functional job",released=time.time());receipt.write_text(json.dumps(note,indent=2),"utf8")
    for pid,fd in waiting_fds:
        try:
            watcher=select.poll();watcher.register(fd,select.POLLIN);watcher.poll()
        finally:os.close(fd)
    from .lease_priority import waiting as queued_functions
    while True:
        fresh=queued_functions()
        if not fresh:break
        for pid in fresh:wait_terminated(pid)
    cmd=["systemd-run","--user","--collect","--unit="+UNIT.removesuffix(".service"),"--working-directory="+str(root),
       "--property=Nice=6","--setenv=DND5R_VECTOR_FLOW_LANE=elastic",sys.executable,"strength/flow_cpu.py","--tag","dpr","1","--",
       sys.executable,"-Bu","-m","strength.damage","queue","--output",str(out),"--workers","1","--group-size","1",
       "--levels","2","4","6","8","10","12","14","16","18","20"]
    # A transient unit can briefly be in its collected state after a killed, frozen main.
    subprocess.run(["systemctl","--user","reset-failed",UNIT],capture_output=True)
    r=subprocess.run(cmd,capture_output=True,text=True);note.update(status="elastic resubmitted" if not r.returncode else "elastic resubmission failed",
        resumed=time.time(),detail=r.stderr);receipt.write_text(json.dumps(note,indent=2),"utf8")
    if r.returncode:raise RuntimeError(r.stderr)
if __name__=="__main__":main()

"""NERO-FLOW foreground command with a measured physical-core budget and shared SoC mode lock."""
import argparse,fcntl,json,os,sys,time
from pathlib import Path
CONTROL=Path.home()/'.cache/dnd5r-compute'
def close(fds):
 for d in fds:os.close(d)
def pinlist():
 topo=Path('/sys/devices/system/cpu');groups={}
 for i in sorted(os.sched_getaffinity(0)):
  p=topo/f'cpu{i}';l3=(p/'cache/index3/shared_cpu_list').read_text().strip();core=(p/'topology/core_id').read_text().strip()
  groups.setdefault(l3,{}).setdefault(core,i)
 lists=[list(g.values()) for _,g in sorted(groups.items())]
 return [g[j] for j in range(max(map(len,lists))) for g in lists if j<len(g)]
def take(n,wait,tag):
 limit=json.loads((CONTROL/'cpu-quota.json').read_text())['total'];cpus=pinlist()
 if limit!=16 or len(cpus)!=16 or not 1<=n<=16:raise RuntimeError(('unexpected physical/CPU quota',limit,cpus,n))
 until=time.monotonic()+wait
 while True:
  fds=[];chosen=[]
  try:
   fd=os.open(CONTROL/'power-mode.lock',os.O_RDONLY);fds.append(fd);fcntl.flock(fd,fcntl.LOCK_SH|fcntl.LOCK_NB)
   for i,physical in enumerate(cpus):
    fd=os.open(CONTROL/f'cpu-slot-{i:02}.lock',os.O_CREAT|os.O_RDWR,0o600)
    try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:os.close(fd);continue
    fds.append(fd);chosen.append(physical)
    if len(chosen)==n:
     os.sched_setaffinity(0,set(chosen))
     for f in fds:os.set_inheritable(f,True)
     for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
      os.environ[k]=str(min(n,int(os.environ.get(k,n))) if os.environ.get(k,str(n)).isdigit() else n)
     os.environ['DND5R_NO_WINDOWS_FALLBACK']='1';os.environ['DND5R_FLOW_PHYSICAL_CPUS']=','.join(map(str,chosen))
     print(json.dumps({'host':os.uname().nodename,'pid':os.getpid(),'physicalCPUs':chosen,'tag':tag,'gpu':'no'}),file=sys.stderr,flush=True)
     return fds
   close(fds)
  except BlockingIOError:close(fds)
  if time.monotonic()>=until:raise TimeoutError('FLOW physical CPU quota or GPU mode is occupied; wait or defer, no alternate host')
  time.sleep(.2)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--wait',type=float,default=900);p.add_argument('--tag',default='vector');p.add_argument('slots',type=int);p.add_argument('command',nargs=argparse.REMAINDER);a=p.parse_args()
 cmd=a.command[1:] if a.command[:1]==['--'] else a.command
 if not cmd:raise SystemExit('supply one foreground command')
 fds=take(a.slots,a.wait,a.tag);os.nice(7);os.execvp(cmd[0],cmd)

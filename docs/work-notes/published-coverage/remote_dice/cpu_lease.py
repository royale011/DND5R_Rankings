"""One user-owned SoC mode lock and a shared CPU quota for approved local programs."""
import argparse,fcntl,json,os,sys
from pathlib import Path

ROOT=Path.home()/'.cache/dnd5r-compute'
def locked(path,mode):
    fd=os.open(path,os.O_RDWR|os.O_CREAT,0o600)
    try:fcntl.flock(fd,mode|fcntl.LOCK_NB);return fd
    except BaseException:os.close(fd);raise

def configure(total):
    if not 1<=total<=min(32,os.cpu_count() or 1):raise ValueError('unsupported shared CPU quota')
    ROOT.mkdir(exist_ok=True,mode=0o700);fd=locked(ROOT/'power-mode.lock',fcntl.LOCK_EX)
    try:
        p=ROOT/f'cpu-quota.{os.getpid()}.part';p.write_text(json.dumps({'total':total}),encoding='utf8')
        os.replace(p,ROOT/'cpu-quota.json')
    finally:os.close(fd)

def acquire(requested,shared):
    ROOT.mkdir(exist_ok=True,mode=0o700);fds=[]
    if not 1<=requested<=min(32,os.cpu_count() or 1):raise ValueError('unsupported CPU worker count')
    try:
        fds.append(locked(ROOT/'power-mode.lock',fcntl.LOCK_SH if shared else fcntl.LOCK_EX))
        if not shared:return fds,requested
        limit=json.loads((ROOT/'cpu-quota.json').read_text('utf8'))['total']
        if not 1<=limit<=32:raise ValueError('invalid configured quota')
        for i in range(limit):
            try:fds.append(locked(ROOT/f'cpu-slot-{i:02}.lock',fcntl.LOCK_EX))
            except BlockingIOError:continue
            if len(fds)-1>=requested:break
        # In particular a Python process may not get less than it requested
        # and then proceed to create the full number of native worker threads.
        if len(fds)-1!=requested:raise BlockingIOError('shared CPU quota is busy')
        return fds,requested
    except BaseException:
        for fd in fds:os.close(fd)
        raise

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['configure','exec']);p.add_argument('slots',type=int)
    p.add_argument('command',nargs=argparse.REMAINDER);a=p.parse_args()
    if a.action=='configure':configure(a.slots);print('shared CPU quota',a.slots)
    else:
        command=a.command[1:] if a.command[:1]==['--'] else a.command
        if not command:raise ValueError('no foreground program')
        fds,n=acquire(a.slots,True)
        for fd in fds:os.set_inheritable(fd,True)
        os.nice(8);os.execvp(command[0],command)

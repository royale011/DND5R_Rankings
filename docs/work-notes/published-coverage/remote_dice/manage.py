"""Start or drain the single Windows broker; undo this task's AC and CPU-quota changes on finish."""
import argparse,json,os,subprocess,sys,time,uuid
from pathlib import Path
from flow_host import HERE,ROOT,WORK,LOCK,remote,state
from session import config
sys.path.insert(0,str(HERE.parent))
from remote_dice.stream import request
from flow_power import main as power

ENDPOINT=WORK/'production-broker.json'
def status():
    desc=json.loads(ENDPOINT.read_text('utf8'))
    return desc['pid'],request(desc,dict(op='status',request=uuid.uuid4().hex),4)

def start(workers=8):
    if ENDPOINT.exists():
        try:
            pid,z=status()
        except (OSError,ValueError,KeyError):pass
        else:
            if z['workers']!=workers or not z['shared']:raise ValueError('different configuration is already serving')
            return pid
    command=[sys.executable,'-B','-X','utf8','-u',str(HERE/'broker.py'),'serve','--workers',str(workers),
             '--shared','--idle','45','--state',ENDPOINT.name]
    opts={'creationflags':subprocess.CREATE_NO_WINDOW|subprocess.CREATE_NEW_PROCESS_GROUP} if os.name=='nt' else {'start_new_session':True}
    with (WORK/'production-broker.log').open('ab') as out,(WORK/'production-broker.err').open('ab') as err:
        proc=subprocess.Popen(command,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=out,stderr=err,**opts)
    deadline=time.monotonic()+10
    while time.monotonic()<deadline:
        if proc.poll() is not None:raise RuntimeError('broker did not start; see production-broker.err')
        try:pid,z=status();return pid
        except (OSError,ValueError,KeyError):time.sleep(.1)
    raise TimeoutError('local broker handshake')

def stop():
    if not ENDPOINT.exists():return
    desc=json.loads(ENDPOINT.read_text('utf8'));request(desc,dict(op='stop',request=uuid.uuid4().hex),5)
    until=time.monotonic()+200
    while ENDPOINT.exists() and time.monotonic()<until:
        if json.loads(ENDPOINT.read_text('utf8')).get('token')!=desc['token']:raise RuntimeError('another broker was started during shutdown')
        time.sleep(.2)
    if ENDPOINT.exists():raise TimeoutError('original broker has not drained')

def restore_quota():
    p=WORK/'quota-before.json'
    if not p.exists():return
    record=json.loads(p.read_text('utf8'));old=record['previous']
    script="""import json,os,sys
from pathlib import Path
p=Path.home()/'.cache/dnd5r-compute/cpu-quota.json';q=json.loads(sys.stdin.read());old=q['previous'];current=json.loads(p.read_text('utf8')) if p.exists() else None
if current==old: print('original CPU quota already in place')
elif current!={'total':q['applied']}: raise RuntimeError('CPU quota changed externally')
elif old is None: p.unlink();print('task-owned CPU quota removed')
else:
    tmp=p.with_name('quota-restore.'+str(os.getpid())+'.part');tmp.write_text(json.dumps(old),'utf8');os.replace(tmp,p);print('previous CPU quota restored')
"""
    result=remote(['flock','-x','-w','10',LOCK,'python3','-c',script],json.dumps(record).encode())
    state('quota-restored.json',{'original':old,'reply':result.stdout.decode().strip()})

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=('start','stop','status','finish'));a=p.parse_args()
    if a.action=='start':print('production broker PID',start(),ENDPOINT)
    elif a.action=='status':print(status() if ENDPOINT.exists() else 'stopped')
    elif a.action=='stop':stop();print('production broker drained')
    else:
        stop();power('restore');restore_quota();print('task power and quota restoration confirmed')

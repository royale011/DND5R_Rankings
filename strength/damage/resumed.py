"""A new Windows generation leases only never-started FLOW cases. The preceding shard remains frozen."""
from contextlib import closing
from functools import lru_cache
from pathlib import Path
import json,os,subprocess,sys,time
from .store import ROOT,digest,connection

EPOCH='20261204T0025'
NOTE='damage-dual-host-resume.json'

@lru_cache(maxsize=4)
def cached(path,stamp):
    data=json.loads(path.read_bytes())
    if data['epoch']!=EPOCH or digest({k:v for k,v in data.items() if k!='sha256'})!=data['sha256']:
        raise ValueError('invalid resumed host allocation')
    return data,frozenset(data['frozen_supplemental_grants'])

_path=None
_expires=0.
_state=(None,frozenset())
def state(stage):
    global _path,_expires,_state
    f=Path(stage)/NOTE;now=time.monotonic()
    if f!=_path or now>=_expires:
        _path=f;_expires=now+.5;_state=cached(f,f.stat().st_mtime_ns) if f.is_file() else (None,frozenset())
    return _state

def work(stage):
    stage=Path(stage)
    return stage.parent/('pc-production-resumed-'+EPOCH if state(stage)[0] else 'pc-production')

def plan_file(stage):
    stage=Path(stage);new=stage/('damage-resumed-compute-handoffs-'+EPOCH+'.json')
    return new if state(stage)[0] and new.is_file() else stage/'damage-compute-handoffs.json'

def writable_plan(stage):
    stage=Path(stage)
    return stage/('damage-resumed-compute-handoffs-'+EPOCH+'.json') if state(stage)[0] else stage/'damage-compute-handoffs.json'

def pause_file(stage):
    stage=Path(stage);base=stage/'damage-work/cross-host'
    return base/('resumed-'+EPOCH+'.pause' if state(stage)[0] else 'pause')

def new_grant(stage,g):
    doc,old=state(stage)
    return not doc or (g is not None and g['proof'] not in old)

def mount(stage):
    from .assignment import policy
    from .pause_takeover import manifest
    from .handoff import atomic
    stage=Path(stage);previous=json.loads((stage/'damage-compute-handoffs.json').read_bytes())
    cut,_=manifest(stage)
    if not cut or previous['sha256']!=cut['previous_assignment']:raise ValueError('a complete stopped-host checkpoint must precede resumption')
    live=json.loads((ROOT/'tmp/strength-vectors/execution-policy.json').read_bytes())
    if not live['new_local_cpu_workers'] or live.get('mode')!='dual-host':raise ValueError('no active Windows compute authorization')
    record={'epoch':EPOCH,'edition':policy()['edition'],'prior_manifest':previous['sha256'],'checkpoint':cut['sha256'],
            'frozen_supplemental_grants':sorted(g['proof'] for g in previous['grants']),
            'rule':'only signed new FLOW-to-PC releases; every previous checkpoint and unfinished case remains in FLOW custody'}
    record['sha256']=digest(record);path=stage/NOTE
    if path.is_file() and json.loads(path.read_bytes())!=record:raise ValueError('a divergent resume declaration already exists')
    if not path.is_file():atomic(path,json.dumps(record,ensure_ascii=False,indent=2).encode())
    global _expires
    _expires=0.
    if os.name=='nt':
        from .pc_claims import Claims
        local=work(stage);local.mkdir(parents=True,exist_ok=True)
        if local.resolve()==(stage.parent/'pc-production').resolve():raise ValueError('old Windows physical folder')
        with closing(Claims(local,99,policy()['edition'])):pass
        import shutil
        old=stage/'damage-work/peer-dice-controls/pc';target=local/'peer-dice-controls/pc-resumed'
        for bucket in ('captured','admitted','measured'):
            (target/bucket).mkdir(parents=True,exist_ok=True)
            for f in (old/bucket).glob('*.json'):
                output=target/bucket/f.name
                if not output.exists():shutil.copyfile(f,output)
    return {'declaration':record['sha256'],'preceding_grants':len(record['frozen_supplemental_grants']),'new_work':str(work(stage))}

def ensure_monitor(stage):
    from .pc_claims import process
    from .handoff import atomic
    d=work(stage);file=d/'monitor.json';prior=json.loads(file.read_bytes()) if file.is_file() else {}
    if prior.get('pid') and process(prior['pid'])==prior.get('birth'):return
    proc=subprocess.Popen([sys.executable,'-Bu','-m','strength.damage.resumed','monitor',str(stage)],cwd=ROOT,creationflags=subprocess.CREATE_NO_WINDOW)
    atomic(file,json.dumps({'pid':proc.pid,'birth':process(proc.pid),'epoch':EPOCH}).encode())

def monitor(stage):
    from .menu_leases import try_lease
    from .cross_host import sync_returns
    from .handoff import atomic
    d=work(stage);keeper=try_lease(d,digest(('one new Windows output collector',EPOCH)))
    if not keeper:return
    with closing(keeper):
        while not pause_file(stage).exists():
            if not json.loads((ROOT/'tmp/strength-vectors/execution-policy.json').read_bytes())['new_local_cpu_workers']:return
            try:
                returned=sync_returns(stage)
                atomic(d/'returns.json',json.dumps({'at':time.time(),'new_returns':returned},ensure_ascii=False).encode())
            except (OSError,subprocess.SubprocessError) as exc:
                atomic(d/'return-retry.json',json.dumps({'at':time.time(),'error':repr(exc)}).encode())
            time.sleep(25)

if __name__=='__main__':
    stage=Path(sys.argv[2]).resolve()
    if sys.argv[1]=='mount':print(json.dumps(mount(stage)))
    elif sys.argv[1]=='monitor':monitor(stage)
    else:raise ValueError(sys.argv[1])

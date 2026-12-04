"""Rebuild the paused PC's scientific source archive entirely on the receiving FLOW host."""
from __future__ import annotations
from contextlib import closing
from pathlib import Path
import argparse,json,os,sqlite3,subprocess,sys,time
from .assignment import SLOTS
from .handoff import atomic
from .pause_takeover import frozen,approved_file,register,manifest
from .pause_transport import CUT
from .store import ROOT,connection,file_sha,digest


def snapshot_file(stage,group):
    if os.name!='posix':raise RuntimeError('verification and SQLite snapshotting belong on FLOW')
    root=frozen(stage);entries=approved_file(root,group);folder=root/'class-source-objects';folder.mkdir(exist_ok=True)
    mark=root/'source-checks'/(group+'.json')
    if mark.is_file():return json.loads(mark.read_bytes())
    slot=group.split('-',1)[1];items=[]
    for entry in entries:
        name=Path(entry['relative']).name
        if not name.endswith('.sqlite3'):continue
        if group.startswith('graph-') and name!='damage-actions.sqlite3':raise ValueError(name)
        file=root/entry['relative'];target=folder/(name.removesuffix('.sqlite3')+'-pc-'+slot.lower()+'.sqlite3')
        tmp=target.with_suffix('.verifying')
        with closing(connection(file)) as original,closing(sqlite3.connect(tmp)) as new:
            original.backup(new,pages=2048)
            if new.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ValueError(('frozen source or its WAL could not be verified',file))
            new.execute('PRAGMA journal_mode=DELETE')
        os.replace(tmp,target)
        items.append({'file':target.name,'origin':slot,'size':target.stat().st_size,'sha256':file_sha(target)})
    doc={'group':group,'cut':CUT,'files':items,'observed_source_sha256':{r['relative']:file_sha(root/r['relative']) for r in entries}}
    atomic(mark,json.dumps(doc,ensure_ascii=False,indent=2).encode());return doc


def sources(stage):
    from .artifacts import install
    from .peer_dice import archive
    stage=Path(stage);root=frozen(stage);folder=root/'class-source-objects';items=[];evidence=[]
    for slot,_ in SLOTS:
        for prefix in ('sources-','graph-'):
            saved=json.loads((root/'source-checks'/(prefix+slot+'.json')).read_bytes())
            items.extend(saved['files']);evidence.append((saved['group'],saved['observed_source_sha256']))
    approved_file(root,'peer')
    for file in (root/'geometry').glob('*.json'):
        dest=stage/'damage-work/geometry-audits/pc-reports'/file.name;body=file.read_bytes()
        if dest.is_file() and dest.read_bytes()!=body:raise ValueError(('different original geometry proof',file.name))
        if not dest.is_file():atomic(dest,body)
    target=folder/'damage-peer-physics-pc.sqlite3'
    sha=archive(target,[root/slot/'damage-work/costs.sqlite3' for slot,_ in SLOTS],directory=root/'peer/pc')
    items.append({'file':target.name,'origin':'class cache controls','size':target.stat().st_size,'sha256':sha})
    takeover,_=manifest(stage)
    if not takeover:raise ValueError('the numerical checkpoint has not yet been accepted')
    record={'schema':2,'host':'NERO-PC','phase':'classes','assembled_and_verified_on':'NERO-FLOW',
            'cut':CUT,'transfer_inputs':evidence,'signature':digest((takeover['sha256'],evidence,items)),'files':items}
    atomic(folder/'damage-extra-sources.json',json.dumps(record,ensure_ascii=False,indent=2).encode())
    install(stage,folder)
    done=stage/'damage-pc-classes-sources.json'
    return {'source_files':len(items),'signed_manifest':file_sha(done),'retained_named_source':(stage/'damage-pc-named-sources.json').is_file()}


def leased(action,stage,*args):
    result=subprocess.run([sys.executable,'strength/flow_cpu.py','--tag','dpr-source-publish','1','--',sys.executable,'-Bu','-m',
                           'strength.damage.pause_sources',action,str(stage),*args],capture_output=True,text=True)
    if result.returncode:
        detail={'action':action,'args':args,'exit':result.returncode,'stderr':result.stderr[-8000:],'stdout':result.stdout[-4000:],'time':time.time()}
        atomic(frozen(stage)/'errors'/((args[0] if args else action)+'.json'),json.dumps(detail,indent=2).encode())
        raise RuntimeError(detail)
    return result.stdout.strip()


def watch(stage):
    from .menu_leases import try_lease
    stage=Path(stage);root=frozen(stage);root.mkdir(parents=True,exist_ok=True)
    guard=try_lease(root,digest(('single paused host checkpoint coordinator',CUT)))
    if not guard:return
    with closing(guard):
        plan=[('numbers-'+name) for name,_ in SLOTS]
        while not all((root/'ready'/(k+'.json')).is_file() for k in ['meta',*plan]):time.sleep(15)
        print(leased('numbers',stage),flush=True)
        groups=['sources-'+name for name,_ in SLOTS]+['graph-'+name for name,_ in SLOTS]
        while True:
            from .pause_takeover import enqueue
            cut,_=manifest(stage)
            if cut:enqueue(stage,cut)
            outstanding=[g for g in groups if not (root/'source-checks'/(g+'.json')).is_file()]
            if not outstanding:break
            ready=[g for g in outstanding if (root/'ready'/(g+'.json')).is_file()]
            if not ready:time.sleep(40);continue
            for g in ready:print(leased('group',stage,g),flush=True)
        while not (root/'ready/peer.json').is_file():time.sleep(15)
        print(leased('sources',stage),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=('watch','numbers','group','sources'));p.add_argument('stage',type=Path);p.add_argument('group',nargs='?')
    a=p.parse_args();stage=a.stage.resolve()
    if a.action=='watch':watch(stage)
    elif a.action=='numbers':print(json.dumps(register(stage),ensure_ascii=False))
    elif a.action=='group':
        d=snapshot_file(stage,a.group);print(json.dumps({'group':a.group,'verified_files':len(d['files'])}))
    else:print(json.dumps(sources(stage),ensure_ascii=False))

"""Copy frozen, already-written Windows DPR files unchanged. Validate and resume only on FLOW."""
from __future__ import annotations
from contextlib import closing
from pathlib import Path
import argparse
import json
import os
import shlex
import sqlite3
import subprocess
import time
from .artifacts import BASE,SSH
from .assignment import SLOTS
from .store import ROOT

CUT='20261203T150222Z'
REMOTE=BASE+'/tmp/strength-vectors/pc-frozen-'+CUT
WORK=ROOT/'tmp/strength-vectors/pc-production'
RUNTIME=ROOT/'tmp/strength-vectors/runtime'/('flow-only-'+CUT)
STAGE=ROOT/'tmp/strength-vectors/stage'
RATE_KIBPS=16384

def current_rate():
    if RATE_KIBPS<=16384:return RATE_KIBPS
    allowed=json.loads((WORK.parent/'execution-policy.json').read_bytes())
    return RATE_KIBPS if allowed.get('mode')=='dual-host' and allowed.get('new_local_cpu_workers') else 16384


def metadata(path):
    st=path.stat()
    return {'bytes':st.st_size,'mtime_ns':st.st_mtime_ns}


def inventory():
    if os.name!='nt':raise RuntimeError('the original Windows checkpoint is required')
    RUNTIME.mkdir(parents=True,exist_ok=True)
    path=RUNTIME/'inventory.json'
    if path.is_file():return json.loads(path.read_bytes())
    if json.loads((WORK.parent/'execution-policy.json').read_bytes()).get('new_local_cpu_workers') is not False:
        raise RuntimeError('a live numerical dataset cannot be copied without its writer')
    groups={}
    def add(group,p,rel):
        if p.is_file():groups.setdefault(group,[]).append({'source':p.relative_to(ROOT).as_posix(),'relative':rel,**metadata(p)})
    def database(group,src,rel):
        add(group,src,rel)
        log=Path(str(src)+'-wal')
        if log.is_file() and log.stat().st_size:add(group,log,rel+'-wal')
    for p in [STAGE/'damage-hosts.json',STAGE/'damage-compute-handoffs.json',WORK.parent/'execution-policy.json',
              WORK.parent/'runtime/windows-dpr-pause-20261203-2302.json']:
        add('meta',p,'meta/'+p.name)
    database('meta',WORK/'pc-cohorts.sqlite3','meta/pc-cohorts.sqlite3')
    paid=WORK/'transfer.sqlite3'
    sent=set()
    if paid.is_file():
        with closing(sqlite3.connect(paid.resolve().as_uri()+'?mode=ro',uri=True)) as db:
            sent={r[0] for r in db.execute('SELECT k FROM uploaded')}
    for name,_ in SLOTS:
        for p in (WORK/name/'exports').glob('*.json.gz'):
            if p.name[:64] not in sent:add('packets',p,'packets/'+p.name)
    for name,_ in sorted(SLOTS,key=lambda v:(WORK/v[0]/'damage.sqlite3').stat().st_size):
        folder=WORK/name
        database('numbers-'+name,folder/'damage.sqlite3',name+'/damage.sqlite3')
        database('numbers-'+name,folder/'damage-work/costs.sqlite3',name+'/damage-work/costs.sqlite3')
    peer=STAGE/'damage-work/peer-dice-controls/pc'
    for d in ('admitted','measured'):
        for p in (peer/d).glob('*.json'):
            add('peer',p,'peer/pc/'+d+'/'+p.name);add('peer',peer/'captured'/p.name,'peer/pc/captured/'+p.name)
    for p in (WORK/'geometry/complete').glob('*.json'):add('peer',p,'geometry/'+p.name)
    for name,_ in SLOTS:
        for p in sorted((WORK/name).glob('damage*.sqlite3')):
            if p.name in ('damage.sqlite3','damage-actions.sqlite3'):continue
            database('sources-'+name,p,name+'/'+p.name)
    for name,_ in sorted(SLOTS,key=lambda v:(WORK/v[0]/'damage-actions.sqlite3').stat().st_size):
        database('graph-'+name,WORK/name/'damage-actions.sqlite3',name+'/damage-actions.sqlite3')
    index={'version':1,'cut':CUT,'source_machine':'NERO-PC','receiving_machine':'NERO-FLOW','groups':groups,
           'local_work':'directory metadata and existing bytes; no local numeric evaluation, content hashing, SQLite backup or new compression',
           'restricted_kibit_per_second':16384}
    temp=path.with_suffix('.draft');temp.write_text(json.dumps(index,ensure_ascii=False,indent=2),'utf8');os.replace(temp,path)
    return index


def remote_info():
    code="""import json,sys
from pathlib import Path
p=Path(sys.argv[1]);p.mkdir(parents=True,exist_ok=True)
print(json.dumps({f.relative_to(p).as_posix():f.stat().st_size for f in p.rglob('*') if f.is_file()}))"""
    return json.loads(subprocess.check_output([*SSH,'python3 -c '+shlex.quote(code)+' '+shlex.quote(REMOTE)],timeout=40))


def copy_batches(index):
    existing=remote_info();allfiles=[row for items in index['groups'].values() for row in items]
    destinations={str(Path(REMOTE).as_posix())}|{REMOTE+'/'+str(Path(row['relative']).parent).replace('\\','/') for row in allfiles}|{REMOTE+'/ready'}
    subprocess.run([*SSH,'mkdir -p '+' '.join(shlex.quote(x) for x in sorted(destinations))],check=True,timeout=45)
    def batch(commands):
        if commands:subprocess.run(['sftp','-q','-o','Compression=no','-b','-','-l',str(current_rate()),*SSH[1:]],
                                   input=('\n'.join(commands)+'\n').encode(),stdout=subprocess.DEVNULL,check=True)
    if 'inventory.json' not in existing:
        batch([f'put "{(RUNTIME/"inventory.json").resolve().as_posix()}" "{REMOTE}/inventory.partial"',f'rename "{REMOTE}/inventory.partial" "{REMOTE}/inventory.json"'])
    for group,rows in index['groups'].items():
        marker='ready/'+group+'.json'
        if marker in existing:continue
        for row in rows:
            f=ROOT/row['source'];rel=row['relative'];size=row['bytes']
            if metadata(f)!={'bytes':size,'mtime_ns':row['mtime_ns']}:raise RuntimeError(('frozen source file changed',str(f)))
            if existing.get(rel)==size:continue
            if rel in existing:raise ValueError(('different final size on receiving host',rel))
            part=rel+'.partial';op='reput' if 0<existing.get(part,0)<=size else 'put'
            batch([f'{op} "{f.resolve().as_posix()}" "{REMOTE}/{part}"',f'rename "{REMOTE}/{part}" "{REMOTE}/{rel}"'])
            existing[rel]=size
            if metadata(f)!={'bytes':size,'mtime_ns':row['mtime_ns']}:raise RuntimeError(('source changed while transmitting',str(f)))
        receipt=RUNTIME/(group+'.json');receipt.write_text(json.dumps({'cut':CUT,'group':group,'files':len(rows),'bytes':sum(r['bytes'] for r in rows)}),'utf8')
        batch([f'put "{receipt.resolve().as_posix()}" "{REMOTE}/{marker}.partial"',f'rename "{REMOTE}/{marker}.partial" "{REMOTE}/{marker}"'])
        print('frozen bytes delivered',group,sum(r['bytes'] for r in rows),flush=True)


def send():
    index=inventory()
    while True:
        try:copy_batches(index);return
        except (OSError,subprocess.SubprocessError) as error:
            print('awaiting the same FLOW endpoint',repr(error),flush=True);time.sleep(45)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('task',choices=('inventory','send'));p.add_argument('--kibps',type=int,default=16384);a=p.parse_args()
    if not 1024<=a.kibps<=131072:raise ValueError('unapproved frozen-file transfer rate')
    RATE_KIBPS=a.kibps
    if a.task=='send':send()
    else:
        record=inventory();print(json.dumps({g:[len(rows),sum(r['bytes'] for r in rows)] for g,rows in record['groups'].items()}))

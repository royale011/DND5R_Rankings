"""Publish the new Windows shard independently of the stopped host's immutable source files."""
from contextlib import closing
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import argparse,json,os,shlex,sqlite3,subprocess,sys,time
from .assignment import SLOTS
from .artifacts import SSH,BASE
from .cross_host import manifest,request_remote
from .handoff import atomic
from .resumed import EPOCH,new_grant,state,work,pause_file
from .store import ROOT,connection,digest,file_sha

NOTE='damage-resumed-pc-sources.json'
BUCKET='damage-work/resumed-pc-source-transfer'

def grants(stage):
    return [g for g in manifest(stage)['grants'] if new_grant(stage,g)]

def covers(stage):
    stage=Path(stage)
    if not state(stage)[0]:return True
    wanted={g['proof'] for g in grants(stage)}
    if not wanted:return True
    f=stage/NOTE
    if not f.is_file():return False
    doc=json.loads(f.read_bytes())
    return doc['epoch']==EPOCH and wanted<=set(doc['covered'])

def snapshot(stage,output,token):
    from .peer_dice import archive,location
    if os.name!='nt' or not os.environ.get('DND5R_VECTOR_CPU_MASK'):raise ValueError('a leased Windows CPU is required')
    stage=Path(stage);folder=work(stage);output=Path(output);output.mkdir(exist_ok=True,parents=True)
    physical_edition=manifest(stage)['edition'];known=grants(stage);covered={};files=[]
    for g in known:
        h=g['proof'];f=stage/'damage-work/cross-host/both-verified'/(h+'.json')
        if not f.is_file():return None
        r=json.loads(f.read_bytes());assert r['grant']==h
        # The earlier two-host confirmation contains all ten fields. Check the
        # exact six source bindings cheaply again before making the SQLite copy.
        with closing(connection(folder/SLOTS[g['pc_slot']][0]/'damage.sqlite3')) as db:
            native=dict(db.execute('''SELECT c.lane,v.proof FROM current_cell v JOIN cell c ON v.cell=c.id JOIN identity i ON i.id=c.who
                WHERE i.identity=? AND i.shelf=? AND c.level=? AND v.edition=?''',(*g['case'],physical_edition)))
        if native!={k:v['proof'] for k,v in r['values'].items()}:raise ValueError(('resumed physical graph source changed',g['case']))
        covered[h]=r['ordered_result']
    if not covered or digest(covered)!=token:return None
    for slot,_ in SLOTS:
        local=folder/slot
        raw=[*local.glob('damage-recipes-*.sqlite3'),*(local/n for n in ('damage-actions.sqlite3','damage-current-witness.sqlite3','damage-geometry.sqlite3'))]
        for source in raw:
            if not source.is_file():continue
            target=output/(source.stem+'-pc-resumed-'+slot.lower()+'.sqlite3');pending=target.with_suffix('.building')
            with closing(connection(source)) as db,closing(sqlite3.connect(pending)) as other:
                db.backup(other,pages=2048)
                if other.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ValueError(('resumed graph snapshot',source))
                other.execute('PRAGMA journal_mode=DELETE')
            os.replace(pending,target);files.append({'file':target.name,'origin':'resumed '+slot,'size':target.stat().st_size,'sha256':file_sha(target)})
    peer=output/'damage-peer-physics-pc-resumed.sqlite3'
    sha=archive(peer,[folder/name/'damage-work/costs.sqlite3' for name,_ in SLOTS],directory=location())
    files.append({'file':peer.name,'origin':'resumed peer controls','size':peer.stat().st_size,'sha256':sha})
    doc={'schema':1,'epoch':EPOCH,'physical_edition':physical_edition,'covered':covered,'signature':token,'files':files}
    tmp=output/'source.zip.building';archive_file=output/'source.zip'
    with ZipFile(tmp,'w',compression=ZIP_DEFLATED,compresslevel=1,allowZip64=True) as package:
        for file in files:package.write(output/file['file'],file['file'])
        package.writestr('manifest.json',json.dumps(doc,ensure_ascii=False,indent=2))
    os.replace(tmp,archive_file);doc['archive_sha256']=file_sha(archive_file)
    atomic(output/'ready.json',json.dumps(doc,ensure_ascii=False,indent=2).encode());return doc

def merge_extra(stage,merged):
    file=Path(stage)/NOTE
    if not file.is_file():return merged
    fresh=json.loads(file.read_bytes());old=[v for v in merged.get('files',[]) if not v['origin'].startswith('resumed ')]
    if {v['file'] for v in old}&{v['file'] for v in fresh['files']}:raise ValueError('overlapping resumed source filenames')
    return {**merged,'resumed_source_signature':fresh['signature'],'files':old+fresh['files']}

def install(stage,sha):
    if os.name!='posix' or not os.environ.get('DND5R_FLOW_PHYSICAL_CPUS'):raise ValueError('verify the independent source bundle on a FLOW CPU')
    if len(sha)!=64 or any(c not in '0123456789abcdef' for c in sha):raise ValueError(sha)
    stage=Path(stage);bucket=stage/BUCKET;file=bucket/(sha+'.zip')
    if file_sha(file)!=sha:raise ValueError('resumed source archive checksum')
    with ZipFile(file) as package:
        r=json.loads(package.read('manifest.json'));gs={g['proof']:g for g in grants(stage)}
        if r['epoch']!=EPOCH or not set(r['covered'])<=gs.keys() or r['signature']!=digest(r['covered']):raise ValueError('resumed source authority')
        for h,expect in r['covered'].items():
            ret=json.loads((stage/'damage-work/cross-host/both-verified'/(h+'.json')).read_bytes())
            if ret['grant']!=h or ret['case']!=gs[h]['case'] or ret['ordered_result']!=expect or digest(ret['values'])!=expect:
                raise ValueError(('resumed source pack and independently confirmed physical values differ',h))
        if {f['file'] for f in r['files']}|{'manifest.json'}!=set(package.namelist()):raise ValueError('unexpected archive members')
        previous=stage/NOTE
        if previous.is_file() and not set(json.loads(previous.read_bytes())['covered'])<=set(r['covered']):raise ValueError('an older resumed archive cannot replace a later one')
        build=bucket/sha;build.mkdir(exist_ok=True);moves=[]
        import shutil
        for src in r['files']:
            name=src['file']
            if Path(name).name!=name or not name.startswith('damage-') or not name.endswith('.sqlite3') or '-pc-resumed' not in name:raise ValueError(name)
            pending=build/name
            with package.open(name) as inp,pending.open('wb') as out:shutil.copyfileobj(inp,out,1024*1024)
            if pending.stat().st_size!=src['size'] or file_sha(pending)!=src['sha256']:raise ValueError(('resumed source member changed',name))
            with closing(connection(pending)) as db:
                if db.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ValueError(('damaged resumed SQLite',name))
            moves.append((pending,stage/name))
        for a,b in moves:os.replace(a,b)
    r['archive_sha256']=sha;atomic(previous,json.dumps(r,ensure_ascii=False,indent=2).encode())
    from .artifacts import publish_combined
    prior=stage/'damage-extra-sources.json'
    fallback=json.loads(prior.read_bytes()) if prior.is_file() else {'schema':2,'host':'NERO-PC','phase':'resumed','files':[]}
    publish_combined(stage,fallback)
    return {'fully_covered_levels':len(r['covered']),'assets':len(r['files']),'signature':r['signature']}

def deliver(stage,output):
    stage=Path(stage);output=Path(output);r=json.loads((output/'ready.json').read_bytes());sha=r['archive_sha256']
    dst=BASE+'/tmp/strength-vectors/stage/'+BUCKET
    query="from pathlib import Path;p=Path("+repr(dst)+");p.mkdir(parents=True,exist_ok=True);print((p/"+repr(sha+'.zip')+").is_file(), (p/"+repr(sha+'.partial')+").stat().st_size if (p/"+repr(sha+'.partial')+").is_file() else 0,(p.parents[1]/'damage-pc-classes-sources.json').is_file())"
    done,offset,frozen_sources=subprocess.check_output([*SSH,'python3 -c '+shlex.quote(query)],text=True).split()
    f=output/'source.zip'
    if done!='True':
        mode='reput' if 0<int(offset)<=f.stat().st_size else 'put'
        cmds=f'{mode} "{f.resolve().as_posix()}" "{dst}/{sha}.partial"\nrename "{dst}/{sha}.partial" "{dst}/{sha}.zip"\n'
        bandwidth='98304' if frozen_sources=='True' else '32768'
        subprocess.run(['sftp','-q','-o','Compression=no','-b','-','-l',bandwidth,*SSH[1:]],input=cmds.encode(),check=True)
    cmd='cd '+shlex.quote(BASE)+' && python3 strength/flow_cpu.py --tag dpr-source-publish 1 -- python3 -Bu -m strength.damage.resumed_evidence install tmp/strength-vectors/stage '+sha
    subprocess.run([*SSH,cmd],check=True);atomic(output/'installed.json',json.dumps({'signature':r['signature'],'at':time.time()}).encode())

def watch(stage):
    from .menu_leases import try_lease
    stage=Path(stage);w=work(stage);lock=try_lease(w,digest(('resumed source monitor',EPOCH)))
    if not lock:return
    with closing(lock):
        prior=None;since=0.
        while not pause_file(stage).is_file():
            if not json.loads((ROOT/'tmp/strength-vectors/execution-policy.json').read_bytes())['new_local_cpu_workers']:return
            known=grants(stage);ret={}
            for g in known:
                f=stage/'damage-work/cross-host/both-verified'/(g['proof']+'.json')
                if f.is_file():ret[g['proof']]=json.loads(f.read_bytes())['ordered_result']
            signature=digest(ret) if known and len(known)==len(ret) else None
            if signature!=prior:prior=signature;since=time.monotonic()
            if signature and time.monotonic()-since>185:
                folder=w/'published'/signature;marker=folder/'installed.json'
                if not marker.is_file():
                    if not (folder/'ready.json').is_file():
                        subprocess.run([sys.executable,'-Bu','-m','strength.windows_cpu','--tag','orchestration','--slots','1','--wait','300','--',
                           sys.executable,'-Bu','-m','strength.damage.resumed_evidence','snapshot',str(stage),str(folder),signature],check=False)
                    if (folder/'ready.json').is_file():
                        try:deliver(stage,folder)
                        except (OSError,subprocess.SubprocessError) as e:atomic(folder/'retry.json',json.dumps({'error':repr(e),'at':time.time()}).encode())
                if marker.is_file() and request_remote('phase',{})['main_signed']:return
            time.sleep(40)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=('watch','snapshot','install'));p.add_argument('stage',type=Path)
    p.add_argument('argument',nargs='?');p.add_argument('signature',nargs='?');a=p.parse_args()
    if a.action=='watch':watch(a.stage)
    elif a.action=='snapshot':
        value=snapshot(a.stage,Path(a.argument),a.signature);print('published candidates',0 if value is None else len(value['covered']))
    else:print(json.dumps(install(a.stage,a.argument)))

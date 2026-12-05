"""A process-isolated clean build and a separate comparison to signed numerical observations."""
from __future__ import annotations
import argparse,gzip,hashlib,json,os,sqlite3,subprocess,sys,time
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from .core import ROOT,REF,FIXED,packed,sha,tier
from strength.storage import atomic_bytes,write_json

def worker(work,identity,lv,mode,kinds,env,*,publisher=False):
    folder=Path(work).resolve();folder.mkdir(parents=True,exist_ok=True)
    if list(folder.iterdir()):raise ValueError(('cold run requires a genuinely empty worker directory',folder))
    captures=set();forbidden=[];stage=ROOT/'data/strength';temp=ROOT/'tmp';active=True
    avoid=('official-totals','official-nova-policy-choices','barbs-published-resolved','barbs-official-resolved','parity-previous-probes','reference-fixtures','fixed-references','parity-parent-shelves')
    def watch(event,args):
        if not active or event not in ('open','sqlite3.connect') or not isinstance(args[0],(str,bytes,os.PathLike)):return
        name=os.fsdecode(args[0])
        if name.startswith('<') or name==':memory:':return
        if name.startswith('file:'):
            import urllib.parse,urllib.request
            name=urllib.request.url2pathname(urllib.parse.urlsplit(name).path)
        p=Path(os.path.abspath(name))
        if p.is_relative_to(folder) or not p.is_relative_to(ROOT):return
        if p.is_relative_to(temp) and p.name=='execution-policy.json':return  # scheduling permission, not a model input
        if p.is_relative_to(temp) or p.is_relative_to(ROOT/'homebrews') or p==stage/'current.json' or any(p.is_relative_to(stage/q) for q in ('local','releases','objects','score-tables')) or any(x in p.name for x in avoid):
            forbidden.append(p.relative_to(ROOT).as_posix());raise RuntimeError(('past observation or other workspace cannot feed a fresh calculation',p))
        if p.suffix not in ('.pyc','.pyd') and p.is_file():captures.add(p.relative_to(ROOT).as_posix())
    sys.addaudithook(watch)
    try:
        if kinds=='controls':
            from .cold_control import measure
            data=measure(folder,identity,lv,scc=mode,publisher_seat=publisher)
        else:
            from .cold import measure,coordinates
            q=list(coordinates(lv))
            if kinds!='all':
                criteria=[s.split('.') for s in kinds.split('+')]
                q=[r for r in q if any(r[0]==s[0] and int(s[1])==r[1] and (len(s)<3 or int(s[2])==r[2]) for s in criteria)]
            from .cold_context import Cold
            with Cold(folder,publisher=publisher) as context:
                data=measure(folder,identity,lv,environment=env,changes={} if mode=='on' else {'disabled':['Silvery Barbs']},selection=q,context=context)
    finally:active=False
    if forbidden:raise ValueError(('forbidden cache read',forbidden))
    out=folder/'observed.json.gz';atomic_bytes(out,gzip.compress(packed(data).encode(),mtime=0))
    # The list records the exact author/code or original print fields accessed;
    # clipped search is not presented as a hash of an entire publisher corpus.
    inputs={n:sha(ROOT/n) for n in sorted(captures)}
    note={'complete':True,'identity':identity,'level':lv,'environment':env,'mode':mode,'selection':kinds,'publisher_seat':publisher,'forbidden_reads':forbidden,'sample_file':out.name,
          'observations_sha256':sha(out),'opened_inputs':inputs,'clock':'exclusive clean worker, no access to the sealed observer','source_count':len(inputs)}
    write_json(folder/'reads.json',note)
    return note

def compare(old,work,*,overlay=None):
    from .store import FunctionStore,connection
    from .harvest_patch import HARVEST
    from .core import SEATS
    work=Path(work);rec=json.loads((work/'reads.json').read_bytes());p=work/rec['sample_file'];data=json.loads(gzip.decompress(p.read_bytes()))
    if sha(p)!=rec['observations_sha256'] or rec['forbidden_reads']:raise ValueError('uncertified independent outputs')
    key=rec['identity'];lv=rec['level'];mode=2 if rec['mode']=='on' else 1;diff=[];samples=0;maximum=0.
    def check(a,b,at):
        nonlocal samples,maximum
        if isinstance(a,list):
            if len(a)!=len(b):raise ValueError(('structural mismatch',at))
            for i,(x,y) in enumerate(zip(a,b,strict=True)):check(x,y,(*at,i))
        else:
            err=abs(a-b);samples+=1;maximum=max(err,maximum)
            if err>2e-9:diff.append([at,a,b])
    with FunctionStore(old) as f:
        if overlay:
            f.current.close();f.current=connection(Path(overlay)/'function-current.sqlite3');f.harvest_current=True
            f.paid_grants_current=bool(f.current.execute("SELECT 1 FROM sqlite_master WHERE name='grant_revision'").fetchone())
        co=1 if rec.get('publisher_seat') else f._cohort(key,lv);area=rec['environment']
        paired=None
        if 'observations' in data and mode==1 and f.shared_current_budget(key,lv):
            from .variant import joint
            from .replay import envelope,options
            paired=joint(f,key,lv,options(envelope({'disabled':['Silvery Barbs']})),area)
        # The independent expanded panel uses the published Bard comparison.
        # At the 17 field posts the actual fixed seat in either cohort is Bard@fixed.
        for k in (key,REF,'Bard' if co and 'outcomes' in data else FIXED):
            if 'outcomes' in data:
                who=k
                expected=f._data(co,k,lv,'standard',mode)[2]
                if mode==1 and k==key and f.harvest_current and k==HARVEST:
                    import zlib
                    expected=json.loads(zlib.decompress(f.current.execute('SELECT observations FROM harvest_off WHERE lv=?',(lv,)).fetchone()[0]))[k]
                actual=data['outcomes'].get(who)
                if actual is None:raise ValueError(('missing compared actor',who))
                for n in ('panel','alarm','ward','joint','civil'):check(expected[n],actual[n],(k,n))
            else:
                name=('candidate' if k==key else 'reference' if k==REF else 'bard')
                ds,fs,_=f._data(co,k,lv,area,mode)
                if paired:
                    (cs,cf,_),peers,dr,_=paired
                    if name=='candidate':ds,fs=cs,cf
                    else:ds,fs=dr,peers[name]
                for v in data['observations']:
                    if name not in v['seats']:continue
                    kind,d,br,lock,sh,i=v['coordinate'];x=v['seats'][name]['mean']
                    if kind=='day':
                        r=ds[d,SEATS[sh],i];check([r[n] for n in ('success','combat','civil','primary_rate','secondary_rate','both_rate')],x[:6],(name,*v['coordinate']))
                    else:check(fs[d,br,int(lock)][('a','b')[i]],x[0],(name,*v['coordinate']))
    result={'complete':not diff,'source_snapshot':str(Path(old).name),'source_changes':str(Path(overlay).name) if overlay else None,'identity':key,
            'level':lv,'environment':area,'mode':rec['mode'],'selection':rec['selection'],'independent_values':samples,'max_abs_diff':maximum,'mismatches':diff,
            'input_receipt_sha256':sha(work/'reads.json'),'observations_sha256':sha(p),'forbidden_reads':[]}
    write_json(work/'verified.json',result);return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='op',required=True)
    w=s.add_parser('measure');w.add_argument('work',type=Path);w.add_argument('identity');w.add_argument('level',type=int);w.add_argument('selection');w.add_argument('--mode',choices=('on','off'),default='on');w.add_argument('--environment',default='standard')
    v=s.add_parser('compare');v.add_argument('expected',type=Path);v.add_argument('work',type=Path);v.add_argument('--overlay',type=Path)
    w.add_argument('--publisher-seat',action='store_true')
    a=p.parse_args()
    if a.op=='measure':
        r=worker(a.work,a.identity,a.level,a.mode,a.selection,a.environment,publisher=a.publisher_seat);print(json.dumps({k:v for k,v in r.items() if k!='opened_inputs'},ensure_ascii=False))
    else:
        r=compare(a.expected,a.work,overlay=a.overlay);print(json.dumps({k:v for k,v in r.items() if k!='mismatches'},ensure_ascii=False))
        if not r['complete']:raise SystemExit(1)

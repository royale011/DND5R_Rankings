"""Read the exact same full numerical job from another class on this host."""
from contextlib import closing
from functools import lru_cache
from pathlib import Path
import hashlib
import json
import os
import sqlite3
import statistics
import time

from .store import ROOT,digest

CLASSES=("Wizard","Sorcerer","Bard","Druid","Cleric","Warlock")
BASE=ROOT/"tmp/strength-vectors"


def location():
    if os.name=='nt':
        from .resumed import state,work
        if state(BASE/'stage')[0]:return work(BASE/'stage')/'peer-dice-controls/pc-resumed'
    return BASE/"stage/damage-work/peer-dice-controls"/("pc" if os.name=="nt" else "flow")


def paths(cls,lv,physics):
    if cls not in CLASSES or lv<17:return []
    src=[BASE/"stage/damage-work"]
    if os.name=="nt":
        from .assignment import SLOTS
        src+=[BASE/"pc-production"/name/"damage-work" for name,_ in SLOTS]
    options=[]
    for other in CLASSES:
        if other==cls:continue
        filename=physics[:18]+"-"+digest((other,lv))[:12]+".sqlite3"
        for root in src:
            p=root/filename
            if p.is_file() and p.stat().st_size>=8192:options.append(p)
    return sorted(options,key=lambda p:-p.stat().st_size)[:5]


def readers(store):
    if not hasattr(store,"peer_files"):
        store.peer_files=paths(store.cls,store.lv,store.physics);store.peer_readers=[]
        for p in store.peer_files:
            db=sqlite3.connect(p.resolve().as_uri()+"?mode=ro",uri=True,timeout=.3)
            try:valid=db.execute("SELECT 1 FROM sqlite_master WHERE name='dice' AND type='table'").fetchone()
            except sqlite3.OperationalError as err:
                db.close()
                if "locked" in str(err) or "busy" in str(err):continue
                raise
            if not valid:
                db.close();continue
            store.owned.callback(db.close);store.peer_readers.append(db)
    return store.peer_readers


def lookup(sources,ids):
    needed=set(ids);found={}
    for db in sources:
        pending=list(needed)
        for i in range(0,len(pending),400):
            group=pending[i:i+400];marks=','.join('?' for _ in group)
            try:rows=db.execute("SELECT h,v FROM dice WHERE h IN ("+marks+")",group).fetchall()
            except sqlite3.OperationalError as exc:
                if "locked" in str(exc) or "busy" in str(exc):break
                raise
            for key,raw in rows:
                found[key]=json.loads(raw);needed.remove(key)
        if not needed:break
    return found


def uid(physics,cls,lv,n):return f"{physics[:18]}-{cls}-{lv}-{n}"


def admission(physics,cls,lv,n):
    out=location()/"admitted"/(uid(physics,cls,lv,n)+".json")
    if not out.is_file():return None
    st=out.stat();proof=_admitted(out,st.st_mtime_ns,st.st_size,implementation())
    return proof if proof and (proof['physics'],proof['class'],proof['level'],proof['trials'])==(physics,cls,lv,n) else None


@lru_cache(maxsize=1)
def implementation():
    import inspect
    return digest([inspect.getsource(f) for f in (paths,lookup,apply,benchmark)])


@lru_cache(maxsize=80)
def _admitted(file,mtime,size,code):
    r=json.loads(file.read_bytes())
    if (r.get("implementation")!=code or not r.get("same_ordered_results") or not r.get("eligible")
            or not r.get("positive_raw_hits_verified") or not r.get("identical_results_sha256")):return None
    return r


def apply(store,todo,n,seed):
    if not todo or store.cls not in CLASSES or not 17<=store.lv<=20 or n not in (256,2048,8192):return None
    conf=admission(store.physics,store.cls,store.lv,n)
    if conf and len(todo)>=conf["minimum_batch"]:
        hits=lookup(readers(store),todo)
        store.values.update(hits);store.reused+=len(hits);store.peer_hits=getattr(store,"peer_hits",0)+len(hits)
        for k in hits:todo.pop(k)
        return None
    folder=location()/"captured";base=uid(store.physics,store.cls,store.lv,n)
    if conf or not store.context_label or len(todo)<8 or not (location().parent/"capture.request").is_file():return None
    if (folder/(base+".json")).is_file():return None
    # Probe occasionally on a new original miss. This makes a cold, unique
    # ability cheap when earlier batches of the same career had no overlap.
    prev=getattr(store,"peer_probe_after",{});now=time.monotonic()
    if prev.get(n,0)>now:return None
    prev[n]=now+35;store.peer_probe_after=prev
    count=min(len(todo),96);entries=[(k,j) for k,j in list(todo.items())[:count] if "sourceStateSha256" not in j]
    if len(entries)<8:return None
    found=lookup(readers(store),[k for k,j in entries])
    if len(found)<max(4,len(entries)//12):return None
    # Capture the old normalizer's already-warm keys before this particular
    # call can insert them, so the unaccelerated benchmark gets equal funding.
    from official_damage_barbs_alias import normalize
    prefix=f'{n}/{seed}/'.encode();aliases=set()
    if store.alias_stream:
        for k,j in entries:
            if any('scc' in e or 'sccBurn' in e for tr in j['turns'] for e in tr):
                alias=normalize(j);aliases.add(hashlib.blake2b(prefix+json.dumps(alias,sort_keys=True,separators=(',',':')).encode(),digest_size=16).digest())
    warm={k:store.values[k] for k in aliases if k in store.values};warm.update(lookup(store.priors,aliases-warm.keys()))
    return (folder/(base+".json"),{"physics":store.physics,"class":store.cls,"level":store.lv,"trials":n,"seed":seed,
            "source":store.kind,"context":store.context_label,"original_misses":len(todo),"same_dice":bool(store.alias_stream),
            "donors":[p.relative_to(ROOT).as_posix() for p in store.peer_files],"jobs":[j for k,j in entries],
            "keys":[k.hex() for k,j in entries],"peer_values":{k.hex():v for k,v in found.items()},"warm_aliases":{k.hex():v for k,v in warm.items()}})


def finish(probe,values):
    if probe is None:return
    path,r=probe;r["original_results"]=[values[bytes.fromhex(k)] for k in r["keys"]]
    if any(digest(r["peer_values"][k])!=digest(v) for k,v in zip(r["keys"],r["original_results"],strict=True) if k in r["peer_values"]):
        raise ValueError(("identical raw key in another current class has a different complete physical answer",r["context"]))
    path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix("."+str(os.getpid())+".part")
    tmp.write_bytes(json.dumps(r,ensure_ascii=False,separators=(",",":")).encode())
    try:os.link(tmp,path)
    except FileExistsError:pass
    finally:tmp.unlink(missing_ok=True)
    if os.name=="posix" and not (location()/"admitted"/path.name).is_file() and not (location()/"measured"/path.name).is_file():
        from .handoff import atomic
        q=BASE/"stage/damage-work/priority";name="001-peer-"+path.name
        if not any((q/f/name).exists() for f in ("pending","claimed","complete","failed")):
            atomic(q/"pending"/name,json.dumps({"operation":"peer-dice-benchmark","capture":path.name}).encode())


def benchmark(file):
    from contextlib import ExitStack
    from types import SimpleNamespace
    from .store import legacy_imports,file_sha
    from .handoff import atomic
    from .portable import program,selected_flow
    legacy_imports()
    from official_damage_barbs_kernel import Stream
    from official_damage_barbs_kernel_fast import selected
    from official_damage_barbs_alias import SameDice
    r=json.loads(file.read_bytes());actual=r["original_results"];keys=[bytes.fromhex(k) for k in r["keys"]];jobs=r["jobs"];n=r["trials"];seed=r["seed"]
    kind="official" if r["source"]=="official" else "expanded";script,physics,_=program(kind)
    if physics!=r["physics"]:raise ValueError("unmatched current physical kernel")
    prefix=f'{n}/{seed}/'.encode()
    if any(hashlib.blake2b(prefix+json.dumps(j,sort_keys=True,separators=(',',':')).encode(),digest_size=16).digest()!=k for j,k in zip(jobs,keys,strict=True)):
        raise ValueError("captured peer-cache job cannot reconstruct the exact seed/trial/event key")
    with ExitStack() as close:
        paths_now={p.relative_to(ROOT).as_posix():p for p in paths(r["class"],r["level"],physics)}
        dbs=[close.enter_context(closing(sqlite3.connect(paths_now[p].resolve().as_uri()+"?mode=ro",uri=True))) for p in r["donors"] if p in paths_now]
        stream=Stream(selected(script,physics) if os.name=="nt" else selected_flow(kind))
        if os.name=="nt":
            from local_dice import wrap
            stream=wrap(stream,physics)
        close.callback(stream.close)
        # Ignore Node process startup, equally for the two paths.
        stream([jobs[0]],1,seed)
        history=[]
        for mode in (False,True,True,False,False,True):
            with closing(sqlite3.connect(":memory:")) as scratch:
                scratch.execute("CREATE TABLE dice(h BLOB PRIMARY KEY,v BLOB NOT NULL) WITHOUT ROWID")
                scratch.executemany("INSERT INTO dice VALUES(?,?)",[(bytes.fromhex(k),json.dumps(v)) for k,v in r["warm_aliases"].items()]);scratch.commit()
                store=SimpleNamespace(values={},db=scratch,priors=[scratch]);rolled=[]
                def run(batch,samples,salt):
                    rolled.append(len(batch));return stream(batch,samples,salt)
                solver=SameDice(store,run) if r["same_dice"] else run
                begin=time.perf_counter();found=lookup(dbs,keys) if mode else {};needed=[j for k,j in zip(keys,jobs,strict=True) if k not in found]
                response=iter(solver(needed,n,seed) if needed else ())
                got=[found[k] if k in found else next(response) for k in keys];elapsed=time.perf_counter()-begin
                if got!=actual or digest(got)!=digest(actual) or len(got)!=len(keys):raise ValueError(("complete peer/original ordered physical response differs",file,mode))
                history.append({"with_peers":mode,"seconds":elapsed,"rolls":sum(rolled),"raw_hits":len(found)})
    old=statistics.median(x["seconds"] for x in history if not x["with_peers"]);new=statistics.median(x["seconds"] for x in history if x["with_peers"])
    original_rolls=max(x["rolls"] for x in history if not x["with_peers"]);left=min(x["rolls"] for x in history if x["with_peers"])
    approved=old>=.015 and new<.88*old and left<original_rolls
    out={"implementation":implementation(),"physics":physics,"host":"PC" if os.name=="nt" else "FLOW","class":r["class"],"level":r["level"],"trials":n,
         "minimum_batch":len(jobs),"eligible":approved,"original_calls":original_rolls,"with_peers_calls":left,"same_ordered_results":True,
         "positive_raw_hits_verified":len(r["peer_values"]),"input_file_sha256":file_sha(file),"identical_results_sha256":digest(actual),
         "old_seconds":old,"new_seconds":new,"comparisons":history,"source":r["context"]}
    dest=location()/("admitted" if approved else "measured")/file.name
    atomic(dest,json.dumps(out,ensure_ascii=False,indent=2).encode());return out


def pending():
    folder=location()
    return [f for f in sorted((folder/"captured").glob("*.json")) if not any((folder/k/f.name).exists() for k in ("admitted","measured"))]


def archive(target,ledgers,*,directory=None):
    """Keep actual sampled jobs, both results and timings after the temporary run is removed."""
    from .store import file_sha,packed,connection
    directory=Path(directory) if directory is not None else location();target=Path(target);draft=target.with_suffix('.building');host=directory.name
    with closing(sqlite3.connect(draft)) as db,db:
        db.execute('CREATE TABLE IF NOT EXISTS control(name TEXT PRIMARY KEY,outcome TEXT,source_sha TEXT,trial_sha TEXT,capture BLOB,measurement BLOB) WITHOUT ROWID')
        db.execute('CREATE TABLE IF NOT EXISTS usage(host TEXT PRIMARY KEY,confirmed_exact_raw_jobs INTEGER) WITHOUT ROWID')
        db.execute('DELETE FROM control');use=0
        for kind in ('admitted','measured'):
            for f in sorted((directory/kind).glob('*.json')):
                actual=json.loads(f.read_bytes());src=directory/'captured'/f.name
                if not src.is_file() or file_sha(src)!=actual['input_file_sha256']:raise ValueError(('peer control inputs changed',f))
                fixture=json.loads(src.read_bytes())
                if digest(fixture['original_results'])!=actual['identical_results_sha256']:raise ValueError(('reference observations changed',f))
                db.execute('INSERT INTO control VALUES(?,?,?,?,?,?)',(f.name,kind,file_sha(src),file_sha(f),packed(fixture),packed(actual)))
        for f in map(Path,ledgers):
            if not f.is_file():continue
            with closing(connection(f)) as src:use+=src.execute("SELECT coalesce(sum(json_extract(stats,'$.cross_class_exact_raw_keys')),0) FROM cost").fetchone()[0]
        db.execute('INSERT OR REPLACE INTO usage VALUES(?,?)',(host,use));db.commit()
        if db.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ValueError('peer control archive integrity')
    os.replace(draft,target);return file_sha(target)


def report(folder):
    from .store import connection,unpack,file_sha
    from .handoff import atomic
    folder=Path(folder);here=folder/'damage-peer-physics-flow.sqlite3';other=folder/'damage-peer-physics-pc.sqlite3'
    archive(here,[folder/'damage-work/costs.sqlite3']);result={}
    more=folder/'damage-peer-physics-pc-resumed.sqlite3'
    for dbfile in (here,other,*([more] if more.is_file() else [])):
        if not dbfile.is_file():raise ValueError(('host peer-cache evidence missing',dbfile))
        with closing(connection(dbfile)) as db:
            host,uses=db.execute('SELECT * FROM usage').fetchone();data=[]
            for r in db.execute('SELECT name,outcome,measurement FROM control ORDER BY name'):
                q=unpack(r['measurement']);data.append({k:q[k] for k in ('class','level','trials','physics','minimum_batch','eligible','old_seconds','new_seconds','original_calls','with_peers_calls','identical_results_sha256')})
        result[host]={'archive':dbfile.name,'sha256':file_sha(dbfile),'production_exact_raw_hits':uses,'controls':data}
    dest=folder/'damage-peer-dice.json';atomic(dest,json.dumps(result,ensure_ascii=False,indent=2).encode());return result

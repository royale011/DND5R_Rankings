"""Independent qualification of named manuscripts using the thirteen certified ordinary peers."""
from contextlib import closing
from functools import lru_cache
import argparse,hashlib,json,os,sqlite3,tempfile,zlib
from pathlib import Path

from .core import CORE,FIXED,REF,packed,sha
from .store import connection,ReplayRequired,FunctionStore
from . import base_gate_inputs
from strength.storage import write_json

FILE='function-build-gates.sqlite3'
NOTE='function-build-gates.json'


def base_inputs(root):
    from strength.damage.store import digest
    root=Path(root)
    if not (root/base_gate_inputs.RECEIPT).is_file():raise ReplayRequired({'missing':'the signed normal-damage and fixed choices for all thirteen current parent classes'})
    edition=digest(('strength-damage/v1','v2.41.4',{'resources':[],'scenes':[]}))
    return base_gate_inputs.read(root,edition)


def reference_tasks(root):
    """A logical cross-host signature is independent of whether the same tasks are split by level or tier."""
    h=hashlib.sha256();n=0
    with FunctionStore(root) as store:
        for lv in range(1,21):
            for co,actors in ((0,(*CORE,REF,FIXED)),(1,(REF,FIXED,'Bard'))):
                for who in actors:
                    days,field,ctl=store._data(co,who,lv,'standard',0)
                    ds=[[*k,*[days[k].get(name) for name in ('success','combat','civil','primary_rate','secondary_rate','both_rate','margin')]] for k in sorted(days)]
                    fs=[[*k,field[k]['a'],field[k]['b']] for k in sorted(field)]
                    controls=[ctl.get(k) for k in ('panel','panel_ref','panel_bard','ward','alarm','civil','joint')]
                    h.update(packed([co,who,lv,ds,fs,controls]).encode());n+=1
    return {'matched_role_levels':n,'ordered_task_values':h.hexdigest()}


@lru_cache(maxsize=6)
def checked(root,stamps):
    r=json.loads((root/NOTE).read_bytes())
    if (not r['complete'] or r['functions_sha256']!=sha(root/'function-builds.sqlite3') or r['gate_db_sha256']!=sha(root/FILE) or
            r['tier_environments']!=128 or r['physical_levels']!=320 or r['named_damage']['accepted']!=1920):
        raise ValueError('Named qualification or its funded functional characters have changed')
    if (root/base_gate_inputs.RECEIPT).is_file() and r['peers']['base_input_receipt_sha256']!=sha(root/base_gate_inputs.RECEIPT):
        raise ValueError('The ordinary thirteen-class input has changed since the manuscript qualification')
    if (root/'function-13-base-gates.json').is_file():
        ref=json.loads((root/'function-13-base-gates.json').read_bytes())
        if ref['gate_db_sha256']!=r['functional_peers']['base_qualification_sha256']:
            raise ValueError('The staged ordinary peer qualifications have changed')
    physical=root/'damage-build-results.sqlite3';transfer=root/'damage-pc-named-sources.json'
    if transfer.is_file() and json.loads(transfer.read_bytes()).get('signature')!=r['named_damage']['ordered_sha256']:
        raise ValueError('The named damage input has been replaced since qualification')
    if physical.is_file() and sha(physical)!=r['named_damage_container_sha256']:
        from strength.damage.seal import check_named
        check=check_named(root)
        if not check.get('complete') or check['ordered_sha256']!=r['named_damage']['ordered_sha256']:
            raise ValueError('The named physical lanes differ from the qualified characters')
    return r


def stored(root,identity,variant,t,environment):
    root=Path(root).resolve();note=root/NOTE
    if not note.is_file():return None
    files=[note,root/FILE,root/'function-builds.sqlite3',root/base_gate_inputs.RECEIPT,root/'damage-build-results.sqlite3',
           root/'damage-pc-named-sources.json',root/'function-13-base-gates.json']
    stamp=tuple((q.st_size,q.st_mtime_ns,q.st_ino) if q else None for q in (p.stat() if p.is_file() else None for p in files))
    r=checked(root,stamp)
    with closing(connection(root/FILE)) as db:
        x=db.execute('SELECT record FROM gate_tier WHERE identity=? AND variant=? AND tier=? AND environment=?',(identity,variant,t,environment)).fetchone()
    if not x:raise KeyError((identity,variant,t,environment))
    result=json.loads(zlib.decompress(x[0]));result['qualified_peer_inputs']=r['peers'];result['named_source_sha256']=r['named_damage']['ordered_sha256']
    return result


def build(root,build_dir):
    from .named_results import NAME,calculate_gate
    from strength.damage.seal import check_named
    from strength.damage.named_engine import RESULTS
    root=Path(root).resolve();physical=Path(build_dir or root).resolve()
    native=check_named(physical)
    if not native.get('complete') or native.get('unresolved_action_menus')!=0 or (native.get('works'),native.get('careers'),native.get('eligible_levels'),native.get('accepted'))!=(15,16,320,1920):
        raise ReplayRequired({'missing':'the complete named physics and their linked action evaluations','source':native})
    normal,peers=base_inputs(root);ledger=json.loads((root/'function-builds-verification.json').read_bytes());fun=sha(root/NAME)
    if not ledger['complete'] or ledger['physical_characters']!=320 or ledger['sha256']!=fun:raise ValueError('Named functional inputs have not been confirmed')
    peer_scope=json.loads((root/'function-13-base-gates.json').read_bytes())
    if not peer_scope['complete'] or peer_scope['base_input_receipt_sha256']!=peers['base_input_receipt_sha256']:
        raise ValueError('The 13 base qualification references do not match their signed individual cells')
    functional_peers=reference_tasks(root)
    functional_peers['base_qualification_sha256']=peer_scope['gate_db_sha256']
    with closing(connection(root/NAME)) as db:
        routes=[(r[0],r[1]) for r in db.execute('SELECT DISTINCT identity,variant FROM build ORDER BY identity,variant')]
    if len(routes)!=16:raise ValueError('Incomplete named career list')
    raw_results=sha(physical/RESULTS);named={};record_count=0;caps={}
    with tempfile.NamedTemporaryFile(dir=root,delete=False) as f:temp=Path(f.name)
    try:
        with closing(sqlite3.connect(temp)) as db:
            db.executescript('CREATE TABLE gate_tier(identity TEXT,variant TEXT,tier INTEGER,environment TEXT,cap_start_score REAL,record BLOB,PRIMARY KEY(identity,variant,tier,environment)) WITHOUT ROWID;')
            for key,variant in routes:
                for t in range(1,5):
                    q=calculate_gate(root,key,variant,t,'standard',normal,build_dir=physical)
                    if not q['level_physics'] or len(q['evidence'])!=q['actual_levels']:raise ValueError(('Missing actual manuscript qualification',key,t))
                    named[key,variant,t]=q['cap_start_score']
                    for env in ('standard','setting'):
                        v={**q,'environment':env,'environment_basis':'No campaign-exclusive setting is identified in this manuscript; both entries use the same physical encounter series.'}
                        db.execute('INSERT INTO gate_tier VALUES (?,?,?,?,?,?)',(key,variant,t,env,v['cap_start_score'],zlib.compress(packed(v).encode(),6)));record_count+=1
            db.commit()
            if db.execute('PRAGMA quick_check').fetchone()!=('ok',) or record_count!=128:raise ValueError('Incomplete manuscript qualification database')
            caps={str(n):sum(v==n for v in named.values()) for n in sorted(set(named.values()))}
        if sha(physical/RESULTS)!=raw_results or sha(root/NAME)!=fun or sha(root/base_gate_inputs.RECEIPT)!=peers['base_input_receipt_sha256']:
            raise ValueError('One of the funded named inputs changed before publication')
        output=root/FILE;os.replace(temp,output)
        receipt={'complete':True,'typed_estimation':'independent manuscript career','works':15,'careers':len(routes),'physical_levels':320,'stages':64,'tier_environments':record_count,
                 'threshold_counts_by_stage':caps,'functions_sha256':fun,'functional_measurement_receipt_sha256':sha(root/'function-builds-verification.json'),
                 'named_damage':native,'named_damage_container_sha256':raw_results,'peers':peers,'functional_peers':functional_peers,'gate_db_sha256':sha(output),'source_conditions':'13 ordinary current classes, ordinary replacement and fixed Bard; no other subclass or manuscript is an opponent'}
        write_json(root/NOTE,receipt)
        for key,variant in routes:
            for t in range(1,5):
                for env in ('standard','setting'):
                    if stored(root,key,variant,t,env)['cap_start_score']!=named[key,variant,t]:raise ValueError((key,t,env,'stored gate differs'))
        return receipt
    finally:temp.unlink(missing_ok=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',type=Path);p.add_argument('--build-dir',type=Path);a=p.parse_args()
    result=build(a.stage,a.build_dir);print('named stages',result['stages'],result['threshold_counts_by_stage'],result['gate_db_sha256'])

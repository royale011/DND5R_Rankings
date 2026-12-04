"""Concurrency, alternative work, full-result identity and owner-specific opportunity controls."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys
from .store import ROOT,digest,legacy_imports


def run(out):
    from .actions import create_catalog
    from .cards import all_builds
    from .execute import calculate
    from .handoff import atomic
    from .menu_leases import take,InFlight,other_work_first
    from .sampler import Sampler
    legacy_imports();out=Path(out);out.mkdir(exist_ok=True,parents=True)
    original=next(all_builds('Fighter',1));name='Fighter/Echo Knight/EGW'
    second=next(all_builds(name,1,only=original.label));scenario='real simultaneous equivalent before subclass acquisition'
    with TemporaryDirectory(dir=out) as td:
        base=Path(td);parent=base/'original';during=base/'concurrent'
        with Sampler(parent,original.source,original.cls,1,local_only=True) as s:
            menu,source,value=calculate(parent,'Fighter','same',original,'close_burst',sampler=s,scenario=scenario)
        with closing(take(during,menu)):
            check="from strength.damage.menu_leases import try_lease;import sys;assert try_lease(sys.argv[1],sys.argv[2]) is None"
            subprocess.run([sys.executable,'-B','-c',check,str(during),menu],check=True,cwd=ROOT)
            with Sampler(during,second.source,second.cls,1,local_only=True) as observer,other_work_first():
                try:calculate(during,name,'same',second,'close_burst',sampler=observer,scenario=scenario)
                except InFlight as wait:assert wait.menu==menu
                else:raise ValueError('second producer started a duplicate physical menu')
                assert observer.issued==0 and observer.reused==0
                other_key,other_source,_=calculate(during,name,'same',second,'ranged_burst',sampler=observer,scenario=scenario)
                assert other_key!=menu
        with Sampler(during,original.source,original.cls,1,local_only=True) as s:
            fresh,new_source,new=calculate(during,'Fighter','same',original,'close_burst',sampler=s,scenario=scenario)
            assert (fresh,new_source,digest(new))==(menu,source,digest(value));before=(s.issued,s.reused)
            used,checked,same=calculate(during,name,'same',second,'close_burst',sampler=s,scenario=scenario)
            assert (used,checked,digest(same))==(menu,source,digest(value)) and (s.issued,s.reused)==before
        with closing(create_catalog(during)) as db:
            assert db.execute('SELECT count(*) FROM evaluation WHERE menu=?',(menu,)).fetchone()[0]==1
            assert db.execute('SELECT count(*) FROM geometry_use WHERE menu=?',(menu,)).fetchone()[0]==2
        result={'cross_process_exclusion':True,'first':original.label,'second':name,'physical_menu':menu,
                'equivalent_full_output':digest(value),'physical_observations':1,'independent_funding_receipts':2,
                'rolls_of_waiting_consumer':0,'alternative_completed_while_first_was_owned':other_source}
    atomic(out/'damage-concurrent-menu-controls.json',json.dumps(result,ensure_ascii=False,indent=2).encode());return result


def join(stage,pc,flow,geometry):
    from .handoff import atomic
    from .store import file_sha
    pc,flow,geometry=map(Path,(pc,flow,geometry));a,b,c=(json.loads(f.read_bytes()) for f in (pc,flow,geometry))
    if a!=b or not a['cross_process_exclusion'] or a['physical_observations']!=1 or a['independent_funding_receipts']!=2 or a['rolls_of_waiting_consumer']:
        raise ValueError('the independent host controls did not establish one reusable numerical observation')
    if not c['same_declared_native_arrays'] or not c['two_opposite_evaluation_orders'] or len({x['scope_receipt'] for x in c['subjects'].values()})!=3:
        raise ValueError('a different funded opportunity would have been reused')
    data={'same_full_case':a,'different_funded_cases':c,'host_control_sha256':{'PC':file_sha(pc),'FLOW':file_sha(flow)},
          'different_funding_sha256':file_sha(geometry),'criterion':'identical complete candidate function plus target, costs, resource states and realized source-conditioned preparation'}
    target=Path(stage)/'damage-menu-sharing.json';atomic(target,json.dumps(data,ensure_ascii=False,indent=2).encode());return file_sha(target)

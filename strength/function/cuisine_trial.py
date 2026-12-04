"""Compare paid secondary spell grants before and after all JS actors independently re-read SCC payments."""
from __future__ import annotations
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from pathlib import Path
import argparse,gzip,hashlib,json,subprocess,time
from .cold import coordinates
from .core import PUB,ROOT,SEATS,REF,FIXED,packed,sha,tier
from .heliana import CUISINE as KEY
from .harvest_patch import PARENT,sparse_compare
from .store import FunctionStore
from .replay import packet,execute,envelope,options
from .kernel import materialize
from strength.storage import atomic_bytes,write_json
DEST=ROOT/'data/strength/corrections/cuisine-20261204'
fields=('success','combat','civil','primary_rate','secondary_rate','both_rate')

def digest(x):return hashlib.sha256(packed(x).encode()).hexdigest()
def save(f,v):atomic_bytes(f,gzip.compress(packed(v).encode(),compresslevel=6,mtime=0))
def one(args):
    root,dest,level=args;dest.mkdir(parents=True,exist_ok=True);path=dest/f'L{level:02}.json.gz'
    observed={}
    with FunctionStore(root) as f:
        if f.paid_grants_current:raise ValueError('compare to the immutable preceding edition')
        original_days,original_fields,_=f._data(1,KEY,level,'standard',2)
        if f._region(KEY,level)[1]>0:raise ValueError('a nonzero campaign environment must be replayed separately')
        source_labels={};rows=list(coordinates(level));point=5*(tier(level)-1)
        jobs=[]
        for kind,index,branch,locked,team,rep in rows:
            jd={'kind':kind,'task':index,'branch':branch,'locked':locked,'team':team,'seats':['candidate','reference'] if kind=='day' else ['candidate','reference','bard'],
                'policies':[0,1,2,3] if kind=='day' else [2,0,1] if index<3 else [0],
                'seed':((870251,431887) if kind=='day' else (1512201,8804107))[rep],'train':(290117,913991)[rep] if kind=='day' else 492713}
            if kind=='day':jd['days']=[index]
            jobs.append(jd)
        for regime in ('on','off'):
            opt=options(envelope({} if regime=='on' else {'disabled':['Silvery Barbs']}))
            for arm in ('before','after'):
                config={**opt,'paid_grants_current':arm=='after'}
                engine,q=packet(f,KEY,level,'standard','mixed',config,task=f'day.{point}',trace_samples=0);rt=materialize(f,engine)
                q['jobs']=jobs
                audit=subprocess.run(['node',str(Path(__file__).with_name('cuisine_entry.mjs')),str(rt)],input=packed(q).encode(),capture_output=True,check=True)
                effective=json.loads(audit.stdout);reference={k:effective[k] for k in ('reference','bard')}
                if any(c['eligible']!=0 for rs in reference.values() for c in rs):raise ValueError('class-only spells on comparator')
                for cell in effective['candidate']:
                    if abs(cell['branch']-1/3)>1e-9 or abs(cell['eligible']-1/3)>1e-9 or arm=='after' and abs(cell['retained']-1/3)>1e-9:
                        raise ValueError(('printed sixth-level identity lost its grant',regime,arm,level,cell))
                values=execute(f,(engine,q))
                observed[arm,regime]=values
                source_labels[arm+'/'+regime]={'source_program':rt.name,'request':digest(q),'observations':digest(values),'effective_actors':effective}
        confirms={};change={}
        for regime in ('on','off'):
            ds=[];fs=[];changed=[0,0,0];before=observed['before',regime];after=observed['after',regime]
            for coord,u,v in zip(rows,before,after,strict=True):
                for helper in set(u['seats'])-{'candidate'}:
                    if u['seats'][helper]!=v['seats'][helper]:raise ValueError(('unrelated seat differs',level,regime,coord,helper))
                x,y=u['seats']['candidate'],v['seats']['candidate'];old,new=x['mean'],y['mean'];k,idx,b,l,team,rep=coord
                if k=='day':
                    ref=original_days[idx,SEATS[team],rep]
                    if regime=='on' and not sparse_compare(old[:6],[ref[n] for n in fields]):raise ValueError(('old day did not reproduce',level,coord))
                    changed[0]+=not sparse_compare(old,new);changed[2]+=not sparse_compare(old[0],new[0])
                    ds.append([idx,SEATS[team],rep,x['policy'],y['policy'],old,new,ref['source']])
                else:
                    ref=original_fields[idx,b,int(l)]
                    if regime=='on' and not sparse_compare(old[0],ref[('a','b')[rep]]):raise ValueError(('old field did not reproduce',level,coord))
                    changed[1]+=not sparse_compare(old[0],new[0])
                    fs.append([idx,b,int(l),rep,x['policy'],y['policy'],old[0],new[0],ref['source']])
            confirms[regime]={'days':ds,'fields':fs};change[regime]=changed
        result={'identity':KEY,'level':level,'samples':512,'screen':48,'field_screen':48,'seat_validation':'all physical comparator rows in both SCC regimes matched before/after',**confirms['on'],
                'off':confirms['off'],'actual_entry':source_labels,'changed':change,'mismatches':[],'before_after_inputs':{k:source_labels[k+'/on']['request'] for k in ('before','after')}}
        save(path,result);return level,change

def run(root,output=DEST,levels=range(6,21),workers=2):
    root=Path(root);output=Path(output);rows=[]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for r in pool.map(one,((root,output,int(lv)) for lv in levels)):rows.append(r);print(r,flush=True)
    if sorted(l for l,_ in rows)!=list(range(6,21)):return rows
    result={'complete':True,'identity':KEY,'levels':sorted(l for l,_ in rows),'parent':PARENT,'parent_functions':sha(root/'function-current.sqlite3'),
        'files':{f'L{lv:02}.json.gz':sha(output/f'L{lv:02}.json.gz') for lv,_ in rows},'program':{n:sha(Path(__file__).with_name(n)) for n in ('cuisine_trial.py','cuisine_entry.mjs','heliana.py','replay.py')},
        'changed':{regime:{k:sum(v[regime][i] for _,v in rows) for i,k in enumerate(('day','field','day_success'))} for regime in ('on','off')},
        'paid_controls':'The independent Python cards test specialization at its acquisition level with culinary_spells; the shared spell selection and all independent routes are unchanged. Only repeated SCC normalization at JS actor entry is changed.',
        'controls_and_sources':'heli ana control, printed six-level careers, paired field/day rerun, 2*512 independent draws'.replace('heli ana','heliana')}
    write_json(output/'cuisine-current-ready.json',result);return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('parent',type=Path);p.add_argument('--output',type=Path,default=DEST);p.add_argument('--workers',type=int,default=2);p.add_argument('--levels',nargs='+',type=int,default=list(range(6,21)));x=p.parse_args();run(x.parent,x.output,x.levels,x.workers)

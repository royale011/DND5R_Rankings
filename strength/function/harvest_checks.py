"""Cross-check the sparse central revision and its actual party-wide SCC counterfactual."""
import argparse,json,math
from pathlib import Path
from .harvest_patch import HARVEST as K,PARENT,RAW,read,unpack,sparse_compare
from .store import FunctionStore,connection
from .replay import options,envelope
from .variant import joint
from .core import REF,sha,tier
from strength.storage import PUBLIC,write_json

def verify(patch,level=5):
    from strength.release import hydrate
    from .harvest_patch import CORE_FILES,READ_FILES
    patch=Path(patch);base=hydrate(PUBLIC,(*CORE_FILES,*READ_FILES),version=PARENT)
    with FunctionStore(base) as f:
        f.current.close();f.current=connection(patch/'function-current.sqlite3');f.harvest_current=True
        d,h,c=f._data(1,K,level,'standard',2)
        current=f.current.execute('SELECT sig FROM harvest_profile LIMIT 1').fetchone()[0]
        x=f.profile_inputs(current)
        if 'Summer Winds' not in x['chosen']['choices'][0] or x['initial_state']['actions']['reaction']!=1:raise ValueError('causal budget')
        records={};off=unpack(RAW/'scc-off'/f'level-{level}.json.gz')
        for mode in ('on','off'):
            opts=options(envelope({} if mode=='on' else {'disabled':['Silvery Barbs']}))
            (ds,fs,ct),rf,rd,e=joint(f,K,level,opts)
            if mode=='on':
                if not (all(sparse_compare(ds[k][n],r[n]) for k,r in d.items() for n in ('success','combat','civil','primary_rate','secondary_rate','both_rate')) and
                        all(sparse_compare(fs[k][n],r[n]) for k,r in h.items() for n in ('a','b'))):raise ValueError('independent central replay differs')
            else:
                if not all(sparse_compare(off[K][n],ct[n]) for n in ('panel','ward','joint','civil','alarm')) or not all(sparse_compare(off[k]['panel'],ct[field]) for k,field in ((REF,'panel_ref'),('Bard','panel_bard'))):raise ValueError('off-regime independent tests')
            records[mode]={'outcomes_sha256':e,'day':len(ds),'field':2*len(fs),'references':sorted(rf),'training':'4 daily strategies; locked/unlocked field actions','samples_per_confirmation':512}
    result={'complete':True,'identity':K,'level':level,'controls':records,'function_current_sha256':sha(patch/'function-current.sqlite3'),'independent_off_receipt':sha(RAW/'scc-off/off-ready.json')}
    write_json(patch/f'function-harvest-joint-L{level:02}.json',result);return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('patch',type=Path);p.add_argument('--level',default=5,type=int);x=p.parse_args();print(json.dumps(verify(x.patch,x.level),ensure_ascii=False))

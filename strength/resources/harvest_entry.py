from pathlib import Path
import json,subprocess
from ..function.replay import envelope,options,packet
from ..function.kernel import materialize
from ..function.core import packed,tier
def validate_both(f,view,lv,on):
    from .harvest_trial import KEY,WIND,hash_block,sha
    script=Path(__file__).with_name('harvest_entry.mjs')
    engine=materialize(f,'standard')
    _,off=packet(view,KEY,lv,'standard','mixed',options(envelope({'disabled':['Silvery Barbs']})),task=f'day.{5*(tier(lv)-1)}',variant='after',samples=512,screen=48,trace_samples=0)
    off['world']['publishedTables'][KEY]['named']=list(dict.fromkeys([*off['world']['publishedTables'][KEY]['named'],WIND]))
    proof={'node_entry':sha(script),'engine':engine.name}
    for mode,q in [('on',on),('off',off)]:
        if q['mode']!=mode:raise ValueError(('wrong SCC world',mode,q['mode']))
        result=subprocess.run(['node',str(script),str(engine)],input=packed(q).encode(),capture_output=True,check=True)
        v=json.loads(result.stdout)
        assert len(v)==16
        if not all(abs(row[n]-1/6)<1e-10 for row in v for n in ('known','releasable','cold_prepared','can_pay_slot')):
            raise ValueError(('paid Growing spell lost before acting',lv,mode,v))
        if not all(abs(row['has_book']-1/3)<1e-10 for row in v) or mode=='off' and any(row['scc'] for row in v):raise ValueError(('a comparison spell was not really removed',lv,mode,v))
        proof[mode]=v
    return proof

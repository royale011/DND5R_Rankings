"""Prioritize both original seeds for the official comparison seats in the corrected workshop."""
import argparse,json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from barbs_inputs import WORK,packed,save
from barbs_named_jobs import LROOT,execute,jdump
from barbs_named_engine import BASIC,build,sha
from barbs_guard_engine import guarded
from barbs_base_priority import packet,absolute
from library import CORE,write

def run(lv):
    original=build(BASIC);engine=guarded(original);p=packet(lv,'base');group='guard-bases';keys=set(p['subjects'])
    physical={}
    for j in (0,1):
        for code,v in p['days'][j].items():
            k,ds,s=code.rsplit('|',2)
            if int(ds)==18:physical[j,k,18,int(s)]=(v[1],True,'strict-workshop')
    output=[]
    for mode in ('on',): # No ordinary attack or other reaction callback is run for non-SCC official actors in this manual workshop.
        for j in (0,1):
            execute('official','standard',lv,group,engine,j,mode,physical,input_root=WORK/'inputs-annotated/official')
            path=LROOT/group/engine.name/'official/standard'/f'L{lv}'/f'{mode}-{j}';meta=json.loads((path/'complete.json').read_text('utf8'))
            measured={}
            for name,h in meta['files'].items():
                f=path/name/f'level-{lv}.json.gz';assert sha(f)==h;source=packed(f)
                selected={f"{v['key']}|{v['day']}|{v['shell']}" for v in meta['index'] if v['nova']==name}
                for row in source['rows']:
                    k,di,s=row['key'],row['day'],row['shell']
                    if f'{k}|{di}|{s}' in selected:measured[k,s]=row
            old,_=absolute(lv,mode)
            for k in (*CORE,'Ref','Bard@fixed'):
                for s in (0,1):
                    ref='Bard' if k=='Bard@fixed' else k;raw=measured[ref,s];value=raw['means'][:6];w=p['weights'].get(k,0)
                    if w:value=[(1-w)*a+w*b for a,b in zip(value,measured[k+'@paid-drops',s]['means'][:6])]
                    previous=old[j][k,18,s]
                    output.append([lv,k,18,s,j,previous['policy'],raw['policy'],*previous['means'],*value,100*(value[0]-previous['means'][0]),max(abs(a-b) for a,b in zip(value,previous['means'])),sum(raw['observedSCC'][:2])])
    save(WORK/'strict-official-bases'/f'workshop-{lv}.json.gz',{'engine':engine.name,'rows':output})
    return output
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--workers',type=int,default=2);a=p.parse_args()
    with ThreadPoolExecutor(a.workers) as pool:out=[row for seq in pool.map(run,(17,20,18,19)) for row in seq]
    write('barbs-official-workshop-endpoints.csv',['等级','身份','冒险日','队伍','确认','原策略','现策略',*['原'+q for q in ('总达成','战斗','民事','主岗','副岗','双岗')],*['现'+q for q in ('总达成','战斗','民事','主岗','副岗','双岗')],'总达成变化pp','六项最大绝对差','本原始构筑实际银光次数'],out)
    print(len(out),sum(r[-2]>2e-10 for r in out),flush=True)

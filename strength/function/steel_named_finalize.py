"""Verify the incoming named-suite correction against all 320 sealed career levels."""
import argparse,gzip,json,shutil
from contextlib import closing
from pathlib import Path

from .core import sha
from .named_publish import publish
from .named_results import NAME
from .steel import MANUSCRIPT
from .store import connection
from strength.storage import write_json


def run(stage):
    stage=Path(stage);path=stage/NAME;original='6a7c999a9f4f1cde60ae55c7760a18580361971515824f2be727a5f3279bffbc'
    old=stage.parent/'function-builds-before-efa'/NAME
    old.parent.mkdir(parents=True,exist_ok=True)
    if not old.is_file():
        if sha(path)!=original:raise ValueError('The prior signed complete manuscript measurements are missing')
        shutil.copyfile(path,old)
    if sha(old)!=original:raise ValueError('Unexpected prior manuscript measurements')
    publish(stage)
    changes=[];baseline=0;target=0
    with closing(connection(old)) as a,closing(connection(path)) as b:
        sql='SELECT identity,variant,level,scene,controlled,source_card FROM build ORDER BY identity,variant,level'
        for x,y in zip(a.execute(sql),b.execute(sql),strict=True):
            if tuple(x[:3])!=tuple(y[:3]) or x['source_card']!=y['source_card']:raise ValueError(('source career changed',x[:3]))
            if x['identity']!=MANUSCRIPT or x['level']<3:
                if tuple(x)!=tuple(y):raise ValueError(('change outside EFA manuscript and legal acquisition',x[:3]))
                baseline+=1;continue
            target+=1
            s,t=(json.loads(gzip.decompress(row['scene']))['absolute'] for row in (x,y))
            if any(i[:-1]!=j[:-1] for i,j in zip(s,t,strict=True)):raise ValueError(('different task coordinates',x[:3]))
            delta={d:sum(i[-1]['candidate']['mean']!=j[-1]['candidate']['mean'] for i,j in zip(s,t,strict=True) if i[0]==d) for d in ('day','field')}
            u,v=(json.loads(gzip.decompress(row['controlled'])) for row in (x,y))
            delta.update(panel=sum(abs(m-n)>1e-10 for h,k in zip(u['panel'],v['panel'],strict=True) for m,n in zip(h,k,strict=True)),
                         joint=sum(any(abs(m-n)>1e-10 for m,n in zip(h,k,strict=True)) for h,k in zip(u['joint'],v['joint'],strict=True)))
            if any(u[k]!=v[k] for k in ('alarm','ward','civil')):raise ValueError(('unaffected manuscript tasks changed',x[:3]))
            changes.append({'level':x['level'],'source_card':x['source_card'],**delta})
    if (baseline,target)!=(302,18):raise ValueError(('manuscript boundaries',baseline,target))
    report={'complete':True,'before':original,'after':sha(path),'authorised_identity':MANUSCRIPT,'full_careers':16,'levels_checked':320,
            'unchanged_scope_levels':baseline,'specialist_levels':changes,'same_fixed_references':'No ordinary or fixed Bard fixture has the Battle Smith subclass.'}
    write_json(stage/'function-builds-steel-verification.json',report)
    print('manuscript EFA confirmed',target,baseline,report['after'])


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',type=Path);run(p.parse_args().stage)

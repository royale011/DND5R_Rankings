"""Inventory the 18 new book-316 endpoints, including the unchanged reference seats."""
from pathlib import Path
from collections import defaultdict
import argparse,hashlib,time,json
from barbs_source_layer import signature,participants
from barbs_specialist_fields import eligible
from barbs_named_engine import sha
from barbs_named_jobs import LROOT,jdump
from barbs_inputs import WORK,packed
from library import TMP,write

def run(source=None,base=None):
    base=Path(base or TMP/'warlord-pack-316-current').resolve()
    if source and sha(base/'engine.json')!=source:raise ValueError('军阀最终引擎指纹不符')
    rows=[];out=[];hashes={};previous=set()
    for lv in range(1,21):
        f=base/f'level-{lv}.json.gz'
        while not f.is_file():time.sleep(30)
        d=packed(f);original=packed(TMP/'parity/production'/f.name)
        keys={k for k in d['families'] if 'Warlord/' in k and '/KT-CLL' in k}
        assert len(keys)==18 and (not previous or keys==previous);previous=keys
        assert all(signature(d,other)==signature(original,other) for other in ('Ref','Bard'))
        hashes[str(lv)]=sha(f)
        for k in sorted(keys):
            ids=participants(d,k);selected=sum(eligible(d['profiles'][i]) for i in ids)
            out.append((k,lv,len(ids),selected,hashes[str(lv)]))
        for team in ('final-production','final-shelves'):
            for q in (WORK/'policies'/team).iterdir():
                loc=q/f'level-{lv}.json.gz'
                if not loc.is_file():continue
                known=set(packed(loc)['subjects'])&keys
                rows.extend([team,q.name,lv,k,'both'] for k in sorted(known))
    write('barbs-source316-access.csv',['身份','实际等级','正权重人物卡','实际持有银光锐语的卡','人物集合SHA256'],out)
    if source:
        jdump(LROOT/'source-layers/pack316-input.json',dict(source=source,engine=str(base/'engine'),inputs={g:str(base) for g in ('final-production','final-shelves')},rows=rows))
    return rows

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source');p.add_argument('--base',type=Path);a=p.parse_args();print(len(run(a.source,a.base)))

"""Join level-up-legal sheets and the named five-round healing replay onto immutable complete measured cohorts."""
import argparse
import json
from pathlib import Path
from library import CORE,HERE,TMP,read,stable,write,write_bytes
from prepare import readzip,writezip
from run_trial import digest
from merge_companions import grouped,observed,scope_same,receipt_for
from valda_selective import KEY,FULL,WORK as VALDA
from progression_retest import WORK
ARCANE='Magus/Arcane Order/Magus2024'
SURGE=TMP/'arcane-order-surge'

def attach(data,new,keys):
    if not keys:return
    index={stable(p):i for i,p in enumerate(data['profiles'])};latched={}
    def relocate(i):
        if i not in latched:
            p=new['profiles'][i];key=stable(p);ix=index.get(key)
            if ix is None:ix=len(data['profiles']);data['profiles'].append(p);index[key]=ix
            latched[i]=ix
        return latched[i]
    for k in keys:
        if k not in data['families'] or k not in new['families']:raise ValueError(('missing changed character',k))
        data['families'][k]=[[[[[relocate(i) for i in ids],p] for ids,p in draw] for draw in win] for win in new['families'][k]]

def copy_checked(src,dest):
    dest.parent.mkdir(exist_ok=True,parents=True);write_bytes(dest,src.read_bytes())

def event_patch(base,candidate,keys,location,controls):
    scope_same(base,candidate,location)
    name=next(k for k in ('rows','all','data') if k in base)
    before,after=grouped(base[name]),grouped(candidate[name])
    for k in controls:
        if k not in after or k not in before or observed(before[k])!=observed(after[k]):
            raise ValueError(('paired control changed',location,k))
    if not keys<=before.keys() or not keys<=after.keys():raise ValueError(('missing subject replay',location,keys))
    for k in keys:before[k]=after[k]
    base[name]=[row for k in sorted(before) for row in before[k]]

def merge(group):
    root=TMP/group;dest=TMP/('final-'+group);dest.mkdir(exist_ok=True)
    source=root/'batches/complete';target=dest/'batches/complete'
    selection=json.loads((WORK/(group+'.json')).read_text('utf8'))
    ward=readzip(HERE/'valda-reconstruction-ward.json.gz')
    parent={r['场景批次']:r['最终SHA256'] for r in read(HERE/f'companion-batches-{group}.csv')}
    overrides=[];events=[];raw_levels=[]
    for f in ('world.json.gz','targets.json'):copy_checked(root/f,dest/f)
    for lv in range(1,21):
        name=f'level-{lv}.json.gz';changed=set(selection[str(lv)])
        cards=readzip(root/name);regular=set(cards['families']);guns={KEY,FULL}&regular
        arc={ARCANE} if ARCANE in regular and lv>=7 else set()
        if changed:attach(cards,readzip(WORK/name),changed)
        if guns:attach(cards,readzip(VALDA/name),guns)
        if arc and (SURGE/name).is_file():attach(cards,readzip(SURGE/name),arc)
        if changed or guns or arc:writezip(dest/name,cards)
        else:copy_checked(root/name,dest/name)
        raw=readzip(root/'legacy'/name)
        if changed:
            revised=readzip(WORK/'legacy'/name)
            for k in changed:raw[k]=revised[k]
        for k,v in ward.get(str(lv),{}).items():
            if k not in raw or k in guns:continue
            if k in changed:raise ValueError(('recheck same paid heal on changed spell list',group,k,lv))
            if len(v)!=16:raise ValueError(('missing ward scene',k,lv))
            raw[k]['ward']=v
        if guns:
            fixed=readzip(VALDA/'joined/legacy'/name)
            for k in guns:raw[k]=fixed[k]
        if arc:
            fixed=readzip(SURGE/'joined/legacy'/name)
            raw[ARCANE]=fixed[ARCANE]
        writezip(dest/'legacy'/name,raw)
        overrides.extend((group,lv,k,'升级已知法术') for k in sorted(changed))
        overrides.extend((group,lv,k,'秘法枪手固定成长及守闸') for k in sorted(guns))
        overrides.extend((group,lv,k,'奥术序会最高环共用一次法术涌动') for k in arc)
        overrides.extend((group,lv,k,'同一准备放入守闸的触及治疗') for k in sorted(set(ward.get(str(lv),{}))&regular-guns))
        raw_levels.append((lv,digest(root/name),digest(dest/name),digest(root/'legacy'/name),digest(dest/'legacy'/name),len(changed),len(guns),len(arc)))
        for p in source.glob('*/*/'+name):
            rel=p.relative_to(source);original=digest(p)
            if parent[rel.as_posix()]!=original:raise ValueError(('initial complete event checksum',rel))
            base=readzip(p);field=next(k for k in ('rows','all','data') if k in base)
            measured=set(grouped(base[field]));needed=changed&measured;gs=guns&measured
            q=WORK/'batches/growth'/rel;special=VALDA/'joined/batches/full'/rel
            nh=vh=ah=''
            if needed:
                receipt=receipt_for(q)
                if receipt['job']['input']!=digest(WORK/name):raise ValueError(('wrong spell progression population',rel))
                nh=receipt['result'];event_patch(base,readzip(q),needed,rel,{'Ref',*CORE})
            if gs:
                if rel.parts[0]!='standard':raise ValueError(('unexpected setting specific Gunslinger',lv,rel))
                snapshot=readzip(special);vh=digest(special)
                event_patch(base,snapshot,gs,rel,{'Ref',*CORE})
            affected_arc=arc&measured
            if affected_arc:
                if rel.parts[0]!='standard':raise ValueError(('unexpected setting-specific Magus',lv,rel))
                extra=SURGE/'joined/batches/full'/rel
                ah=digest(extra);event_patch(base,readzip(extra),affected_arc,rel,{'Ref',*CORE})
            f=target/rel
            if needed or gs or affected_arc:writezip(f,base)
            else:copy_checked(p,f)
            events.append((rel.as_posix(),original,nh,vh,ah,len(needed),len(gs),len(affected_arc),digest(f)))
    if len(events)!=len(parent):raise ValueError(('incomplete final phase',group,len(events),len(parent)))
    write(f'spell-growth-final-inputs-{group}.csv',['等级','原人物表SHA','终人物表SHA','原受控题SHA','终受控题SHA','进度修正身份数','专门枪手数','法术涌动身份数'],raw_levels)
    write(f'spell-growth-final-events-{group}.csv',['批次','原已核SHA','成长补测SHA','枪手补测SHA','涌动补测SHA','成长补测数','枪手补测数','涌动补测数','最终SHA'],sorted(events))
    write(f'spell-growth-final-affected-{group}.csv',['组','等级','身份','归并原因'],overrides)
    print(group,len(events),'complete event groups;',len(overrides),'distinct level/reason entries',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('group',choices=('production','shelves'));merge(p.parse_args().group)

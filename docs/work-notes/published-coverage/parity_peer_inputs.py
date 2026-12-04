"""Actual independent duties of the thirteen official main-class opponents.

load(level, environment) exports legacy, field, day and harm for qualification.
The normal replacement and the actual fixed Bard remain separate keys.
"""
from functools import cache,lru_cache
from itertools import product
from collections import defaultdict
from statistics import mean
from pathlib import Path
import json,gzip,hashlib,zipfile
from library import HERE,TMP,CORE,read
from prepare import readzip,writezip,FIELD
from run_trial import digest
from dpr.resource_matrix.model import LANES,CN

WORK=TMP/'parity-peers'
ARCHIVE=HERE/'parity-peer-endpoints.zip'
MANIFEST=HERE/'parity-peer-run.json'
WHO=('Ref',*CORE,'Bard@fixed')
JOBS=('三人先攻','三人豁免','关键一人豁免')
CIVIC=('普通验签','严格验签','明亮走廊','昏暗走廊','远地无树','远地配树')
FIELD_JOBS=tuple((i,c,int(i<=5)) for i in (*range(6),7,8,*range(12,17)) for c in (0,1))
@cache
def allowed_days():
    from prepare import TRIAL
    raw=json.loads((TRIAL.parent/'cards.json').read_text('utf8'))['cards']
    return {i for i,c in enumerate(raw) if '双岗' in c.get('tags',())}

@cache
def add_stats():
    from official_paid_apply import ready,share
    root=ready()
    return root,{k:share(k,root) for k in CORE}

def controls():
    from panels import AXES
    from official_paid_control_values import modify_tables,civil_rows,load as paid
    from official_func_summary import HISTORY
    root,weights=add_stats()
    source=TMP/'parity/results/official-parity-probe-cells.csv.gz'
    if not source.exists():source=HERE/'official-parity-probe-cells.csv.gz'
    axes={label:i for i,label in enumerate(AXES)}
    out={lv:{name:{'panel':[[None]*4 for i in range(11)],'ward':[],'alarm':[],'civil':[],'joint':[]} for name in WHO} for lv in range(1,21)}
    for r in read(source):
        if r['身份'] not in CORE:continue
        lv=int(r['等级']);i=axes[r['分项']];j='ABCD'.index(r['题目'])
        for who,role in ((r['身份'],'受评'),('Ref','替补'),('Bard@fixed','固定诗人')):
            value=float(r['本次联合实测'+role]);stem=out[lv][who]['panel'][i];assert stem[j] is None or abs(stem[j]-value)<1e-10
            stem[j]=value
    ward={(r['身份'],int(r['等级']),int(r['保留主动作和专注']),r['危险'],r['站位'],r['火力']):
          (float(r['综合任务达成']),float(r['独立护持交付'])) for r in read(HERE/'official-ward.csv.gz') if r['身份'] in WHO}
    alarm={(r['身份'],int(r['等级']),r['任务'],r['站位'],int(r['保留主动作和专注'])):
         float(r['指定目标全部达成']) for r in read(HERE/'official-alarms.csv.gz') if r['身份'] in WHO}
    modify_tables(ward,alarm,range(1,5),root)
    c0,c1=civil_rows(HISTORY,root)
    j0={(r['身份'],int(r['等级']),r['距离'],r['站位'],r['协同目标']):
        tuple(float(r[v]) for v in ('只计本人击破','只计无动作支援','两项同时完成')) for r in read(HISTORY/'joint-levels.csv.gz') if r['身份'] in WHO}
    extra=paid(root)[2]
    provenance={str(p.relative_to(HERE.parents[2])):digest(p) for p in
        (source,HERE/'official-ward.csv.gz',HERE/'official-alarms.csv.gz',HISTORY/'civil-levels.csv.gz',HISTORY/'joint-levels.csv.gz',
         root/'controls/ward-levels.csv.gz',root/'controls/alarm-levels.csv.gz',HERE/'official-paid-civil.csv.gz',HERE/'official-paid-joint.csv.gz')}
    for lv,sheets in out.items():
        for k,row in sheets.items():
            old='Bard' if k=='Bard@fixed' else k
            row['ward']=[list(ward[k,lv,locked,damage,posture,focus]) for damage,posture,focus,locked in
                product(('箭阵','光耀'),('集中','分散'),('齐射','集火'),(0,1))]
            row['alarm']=[alarm[k,lv,job,shape,locked] for job,shape,locked in product(('先攻','豁免','指定一人豁免'),('集中','分散'),range(4))]
            row['civil']=[(c0 if k=='Bard@fixed' else c1)[old,lv,n] for n in CIVIC]
            for dist,shape,job in product(('近位','远位'),('集中','分散'),JOBS):
                ix=(old,lv,dist,shape,job);before=j0[ix];inc=extra.get(ix,(0,0,0)) if k!='Bard@fixed' else (0,0,0)
                row['joint'].append([x+weights.get(k,0)*y for x,y in zip(before,inc)])
            assert all(x is not None and -1e-8<=x<=1+1e-8 for ys in row['panel'] for x in ys)
            assert all(-1e-8<=x<=1+1e-8 for x in row['civil']+row['alarm'])
        f=WORK/'controlled'/f'level-{lv}.json.gz';writezip(f,sheets)
        f.with_name(f'level-{lv}.receipt.json').write_text(json.dumps(dict(result=digest(f),sources=provenance,shares=weights),sort_keys=True),"utf8")
    for fn in (legacy,load,standard):
        if hasattr(fn,'cache_clear'):fn.cache_clear()
    return out

@lru_cache(1)
def public():
    if not MANIFEST.is_file() or not ARCHIVE.is_file():return None
    index=json.loads(MANIFEST.read_text('utf8'))
    with ARCHIVE.open('rb') as fp:observed=hashlib.file_digest(fp,'sha256').hexdigest()
    if observed!=index['sha256']:raise ValueError('official qualification archive hash')
    return index

def packet(relative):
    f=WORK/relative
    if f.exists():return readzip(f)
    index=public()
    if index:
        name=Path(relative).as_posix()
        with zipfile.ZipFile(ARCHIVE) as bag:raw=bag.read(name)
        if hashlib.sha256(raw).hexdigest()!=index['files'][name]:raise ValueError(('official comparison member',name))
        return json.loads(gzip.decompress(raw))
    raise FileNotFoundError(f)

def frozen_packet(relative):
    index=public()
    if not index:raise FileNotFoundError(ARCHIVE)
    name=Path(relative).as_posix()
    with zipfile.ZipFile(ARCHIVE) as archive:data=archive.read(name)
    if hashlib.sha256(data).hexdigest()!=index['files'][name]:raise ValueError(('official peer source mismatch',name))
    return json.loads(gzip.decompress(data))

def from_archive(lv,scene='standard'):
    """Reconstruct exactly the sealed release, including its original physical DPR,
    even after removal of all ignored temp simulations."""
    f=f'level-{lv}.json.gz';p=frozen_packet((Path('standard') if scene=='standard' else Path('local')/scene)/f)
    return dict(legacy=frozen_packet(Path('controlled')/f),field={(k,i,c,b):tuple(v) for k,i,c,b,v in p['field']},
                day={(k,di,s):v for k,di,s,v in p['day']},harm={(k,l):v for k,l,v in frozen_packet(Path('damage')/f)})

@lru_cache(24)
def legacy(lv):
    try:return packet(Path('controlled')/f'level-{lv}.json.gz')
    except FileNotFoundError:
        controls();return packet(Path('controlled')/f'level-{lv}.json.gz')

@cache
def damage():
    from official_func_damage_inputs import load as current,staged
    import sys
    if str(FIELD) not in sys.path:sys.path.insert(0,str(FIELD))
    upcoming=staged(TMP/'parity/results')
    if upcoming:raw,_=upcoming
    else:
        try:raw,_=current(with_partial=True)
        except FileNotFoundError:
            if not public():raise
            return {lv:{(n,l):v for n,l,v in packet(Path('damage')/f'level-{lv}.json.gz')} for lv in range(1,21)}
        if public() and not all((k,lv,CN[l]) in raw for lv in range(1,21) for k in CORE for l in LANES):
            return {lv:{(n,l):v for n,l,v in frozen_packet(Path('damage')/f'level-{lv}.json.gz')} for lv in range(1,21)}
    from missions import ref_damage
    data={}
    for lv in range(1,21):
        v={(k,l):raw[k,lv,CN[l]][0] for k in CORE for l in LANES}
        for l in LANES:v['Ref',l]=ref_damage(lv,l);v['Bard@fixed',l]=v['Bard',l]
        data[lv]=v
    return data

@lru_cache(4)
def standard(lv):
    if (WORK/'standard'/f'level-{lv}.json.gz').exists() or public():
        raw=packet(Path('standard')/f'level-{lv}.json.gz')
        return ({(n,di,sh):v for n,di,sh,v in raw['day']},{(n,i,c,lock):tuple(v) for n,i,c,lock,v in raw['field']})
    return standard_live(lv)

def standard_live(lv):
    from barbs_results import absolute
    try:
        from barbs_base_priority import absolute as just_official
        day,field=just_official(lv,'on')
    except FileNotFoundError:day,field=absolute('official','standard',lv,'on')
    yields={(key,di,sh):100*mean(batch[key,di,sh]['gain'] for batch in day)
        for key,di,sh in day[0] if key in WHO and di in allowed_days()}
    tests={k:tuple(v) for k,v in field.items() if k[0] in WHO and k[1:] in FIELD_JOBS}
    return yields,tests

@lru_cache(8)
def load(lv,scene='standard'):
    if scene=='standard':days,fields=standard(lv)
    else:
        raw=packet(Path('local')/scene/f'level-{lv}.json.gz')
        days={(n,di,sh):v for n,di,sh,v in raw['day']}
        fields={(n,i,c,lock):tuple(v) for n,i,c,lock,v in raw['field']}
    return dict(legacy=legacy(lv),field=fields,day=days,harm=damage()[lv])

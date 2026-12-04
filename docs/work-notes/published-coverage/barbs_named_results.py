"""Read the narrow, source-scoped final joint corrections before paid-card mixing."""
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile
import gzip,hashlib,json
from library import HERE,TMP
WORK=TMP/"barbs"

ROOT=WORK/'named-resolved'
LROOT=WORK/'named-runs'
@lru_cache(1)
def guard_version():
    return hashlib.sha256(b'|'.join((HERE/n).read_bytes() for n in ('barbs_roll_subject.mjs','barbs_strict_runtime.mjs','barbs_guard_engine.py'))).hexdigest()

def stage_versions(group,region,lv):
    if group=='official':return {'official':'f756531312ea179d91','strict':guard_version()}
    expected=LROOT/'source-layers/expected.json'
    if not expected.is_file():return None
    sources={'common':'f756531312ea179d91','strict':guard_version()}
    if lv in (1,2):
        early=WORK/'early-inheritance/mapping.json'
        if not early.is_file():return None
        reg=json.loads(early.read_text('utf8'));sources['initial-inheritance']=reg['source']
    for label in json.loads(expected.read_text('utf8'))['sources']:
        f=LROOT/'source-layers'/label/'registration.json'
        if not f.is_file():return None
        meta=json.loads(f.read_text('utf8'))
        if [group,region,lv] in meta['jobs']:sources[label]=[meta['source'],meta['pair']]
    return sources

def destination(group):return 'official' if group=='official' else 'published'

@lru_cache(2)
def _archive(tag):
    manifest=HERE/f'barbs-{tag}-resolved-run.json'
    sig=json.loads(manifest.read_text('utf8'));f=HERE/sig['archive']
    with f.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
    if digest!=sig['sha256']:raise ValueError(('联合补片公开签名不符',f))
    return f

def patches(group,region,lv,public=False):
    if public:
        version=(HERE/f'barbs-{destination(group)}-resolved-run.json').stat().st_mtime_ns
    else:
        version=((ROOT/f'{group}/{region}/L{lv}.json.gz').stat().st_mtime_ns,json.dumps(stage_versions(group,region,lv),sort_keys=True))
    return _patches(group,region,lv,public,version)

@lru_cache(8)
def _patches(group,region,lv,public,version):
    tag=destination(group);where=f'{group}/{region}/L{lv}.json.gz'
    f=ROOT/where
    if public:
        with ZipFile(_archive(tag)) as z:raw=z.read(where)
    else:raw=f.read_bytes()
    result=json.loads(gzip.decompress(raw))
    if not public and (not result.get('dependencies') or result.get('dependencies')!=stage_versions(group,region,lv)):raise FileNotFoundError(f'等级联合层须匹配当前出版物版本：{f}')
    return result

def apply(group,region,lv,mode,days,fields,public=False):
    if mode=='archive':return
    source=patches(group,region,lv,public)
    for j,part in enumerate(source['days']):
        for code,record in part.items():
            if mode not in record:continue
            who,di,sh=code.rsplit('|',2);k=(who,int(di),int(sh))
            if k not in days[j] and who=='Bard@fixed':days[j][k]=dict(days[j]['Bard',int(di),int(sh)])
            if k not in days[j]:raise ValueError(('联合日程坐标无母值',k,lv))
            r=record[mode]
            days[j][k]={**days[j][k],'means':r['means'][:6],'policy':r['policy'],'spellPlan':r.get('nova','original')}
    for code,v in source['fields'].items():
        who,i,c,h=code.rsplit('|',3);k=(who,int(i),int(c),int(h))
        if k not in fields and who=='Bard@fixed':fields[k]=tuple(fields['Bard',int(i),int(c),int(h)])
        if k not in fields:raise ValueError(('联合岗位坐标无母值',k,lv))
        if mode in v:fields[k]=tuple(v[mode][1:3])

def add_observations(group,region,lv,base,*,public=False):
    source=patches(group,region,lv,public)
    out=dict(base);days=[];fields=[]
    indexed={(v[0],v[1],v[2],v[3]):v for v in base['days']}
    for (key,di,sh,j),row in list(indexed.items()):
        if key=='Bard' and f'Bard@fixed|{di}|{sh}' in source['days'][j]:
            q=list(row);q[0]='Bard@fixed';indexed['Bard@fixed',di,sh,j]=q
    for (key,di,sh,j),row in indexed.items():
        v=source['days'][j].get(f'{key}|{di}|{sh}',{}).get('on',{})
        if 'observedSCC' in v:
            row=list(row);row[9]=v['observedSCC']
            if 'exposed' in v:row[4]=v['exposed']
        days.append(row)
    indexed={(v[0],v[1],v[2],v[3],v[4]):v for v in base['fields']}
    for (key,i,c,h,j),row in list(indexed.items()):
        if key=='Bard' and f'Bard@fixed|{i}|{c}|{h}' in source['fields']:
            q=list(row);q[0]='Bard@fixed';indexed['Bard@fixed',i,c,h,j]=q
    for (key,i,c,h,j),row in indexed.items():
        v=source['fields'].get(f'{key}|{i}|{c}|{h}',{})
        if 'observedSCC' in v:
            row=list(row);row[10]=v['observedSCC'][j]
            if 'exposed' in v:row[5]=v['exposed'][j]
        elif v and v.get('kind') in ('joint-specialist','joint-ambuscade'):
            row=list(row);row[5]=0;row[10]=[0]*12
        fields.append(row)
    out['days']=days;out['fields']=fields
    return out

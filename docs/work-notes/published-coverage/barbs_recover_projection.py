"""Reuse the completed 372 old-scope report streams and replace their partial selective tail with the verified current roster."""
from collections import defaultdict
from pathlib import Path
import csv,gzip,hashlib,json,os,tempfile
from statistics import mean
import barbs_projection as report
from barbs_results import WORK,_load,absolute,FIXED
from barbs_named_engine import sha
from official_damage_atomic import replace
from library import HERE,write
from barbs_named_jobs import jdump

FILES={'level-modules':'模块','gates':'门槛','days':'冒险日','fields':'岗位','uses':'类型'}
def locate():
    out={}
    for f in HERE.glob('.barbs-*'):
        if not f.is_file():continue
        with gzip.open(f,'rt',encoding='utf-8-sig') as fp:h=next(csv.reader(fp))
        if h[:4]!=['输入组','环境','身份','等级']:continue
        k=next((name for name,col in FILES.items() if h[4]==col),None)
        if not k:continue
        if k in out:raise ValueError(('待复用前缀不唯一',k))
        out[k]=f
    if set(out)!=set(FILES):raise ValueError(('不能确认五份历史前缀',out))
    return out

def coverage(jobs):
    expected=defaultdict(int);audit=[]
    for g,region,lv,n in jobs:
        plan,raw=_load(g,region,lv,'published-confirmation')
        roster=set(plan['subjects']);actors=roster-{'Ref',FIXED};actors={k for k in actors if not k.endswith('@paid-drops')}
        slots=sum(k.startswith('Bard|') for k in plan['fields'])
        assert len(raw['days'])==20*len(roster) and len(plan['fields'])==slots*len(roster)
        tier=1+(lv>=5)+(lv>=11)+(lv>=17)
        field_count=len(plan['fields'])+slots
        expected['days']+=4*(len(raw['days'])+20)
        expected['fields']+=4*field_count
        expected['uses']+=len(raw['days'])+20+2*field_count
        d,f=absolute(g,region,lv,'on');one=next(iter(actors));parts,gates=report.fields_and_gates(one,lv,d,f,False)
        expected['level-modules']+=2*len(parts)*len(actors);expected['gates']+=4*len(gates)*len(actors)
        audit.append([g,region,lv,len(actors),n,raw.get('screen',0),raw.get('fieldScreen',0),raw['simulated'],raw['skipped'],json.loads((WORK/'published-confirmation-plan.json').read_text('utf8'))['revision']])
    return expected,audit

def append_suffix(prior,tail,dest,needed):
    cnt=0;suffix_count=0
    with gzip.open(prior,'rb') as old,gzip.open(tail,'rb') as new,dest.open('wb') as physical:
        with gzip.GzipFile(filename='',fileobj=physical,mode='wb',compresslevel=4,mtime=0) as out:
            header=old.readline()
            if new.readline()!=header:raise ValueError(('表格口径不同',prior,tail))
            out.write(header)
            for line in old:
                if line.startswith(b'final-selective,'):break
                if not line.startswith((b'final-production,',b'final-shelves,')):raise ValueError(('来源组不匹配',line[:100]))
                out.write(line);cnt+=1
            if cnt!=needed:raise ValueError(('已完成资料不完整',prior.name,cnt,needed))
            for line in new:
                if not line.startswith(b'final-selective,'):raise ValueError(('补写混入其他来源',line[:100]))
                out.write(line);suffix_count+=1
    return cnt,suffix_count

def run():
    historic=locate();target=WORK/'projection-repair';target.mkdir(parents=True,exist_ok=True)
    tail=Path(tempfile.mkdtemp(dir=target,prefix='suffix-'));final=Path(tempfile.mkdtemp(dir=target,prefix='ready-'))
    # Generate all four modes for the 20 real third-route levels in isolation.
    old_here,old_write=report.HERE,report.write
    try:
        report.HERE=tail;report.write=lambda name,columns,rows:old_write(tail/Path(name).name,columns,rows)
        report.run('selective-confirmation','published',False)
    finally:report.HERE=old_here;report.write=old_write
    spec=json.loads((WORK/'published-confirmation-plan.json').read_text('utf8'));expected,aud=coverage(spec['jobs'])
    counts={};hashes={}
    for name,old in historic.items():
        filename='barbs-published-'+name+'.csv.gz';counts[name]=append_suffix(old,tail/filename,final/filename,expected[name]);hashes[name]=sha(old)
    measures=defaultdict(list)
    with gzip.open(final/'barbs-published-level-modules.csv.gz','rt',encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            metric=r['模块']
            if metric not in ('五日','十七岗位'):continue
            lv=int(r['等级']);t=1+(lv>=5)+(lv>=11)+(lv>=17);k=r['输入组'],r['环境'],r['身份'],t,metric,int(r['队伍'])
            measures[k].append(tuple(float(r[col]) for col in ('原档pp','新引擎旧法pp','启用pp','关闭pp')))
    tiers=[]
    for k,arr in sorted(measures.items()):
        a,l,y,o=map(mean,zip(*arr));tiers.append([*k,len(arr),a,l,y,o,y-o,y-l,l-a])
    n='barbs-published-tiers.csv'
    write(final/n,['输入组','环境','身份','Tier','模块','队伍','实际等级数','原档pp','新引擎旧法pp','启用pp','关闭pp','启用减关闭pp','银光规则校正pp','其他共同规则pp'],tiers)
    q='barbs-published-coverage.csv';suffix=list(csv.reader((tail/q).open(encoding='utf-8-sig')))
    write(final/q,suffix[0],[*aud,*suffix[1:]]);assert len(aud)+len(suffix)-1==392
    output={f.name:sha(f) for f in final.iterdir()}
    for n,h in output.items():
        replace(final/n,HERE/n)
        if sha(HERE/n)!=h:raise ValueError(n)
    public_run=HERE/'barbs-published-resolved-run.json'
    jdump(WORK/'published-projection-verified.json',{'study':'published-confirmation','scopes':392,'completed_prefix_scopes':372,'matched_selective_scopes':20,
        'plan':sha(WORK/'published-confirmation-plan.json'),'selective_plan':sha(WORK/'selective-confirmation-plan.json'),'final_endpoints':sha(public_run),
        'old_report_streams':hashes,'record_counts':counts,'files':output})
    saved=target/'retained-complete-streams';saved.mkdir(exist_ok=True)
    for k,p in historic.items():
        dest=(saved/(k+'.csv.gz')).resolve()
        if p.resolve().parent!=HERE.resolve() or not dest.is_relative_to(target.resolve()):raise ValueError(p)
        if dest.exists():
            if sha(dest)!=hashes[k]:raise ValueError(dest)
        else:os.replace(p,dest)
    print('Complete report rows',counts,'tier contributions',len(tiers),'scopes',392,flush=True)

if __name__=='__main__':run()
